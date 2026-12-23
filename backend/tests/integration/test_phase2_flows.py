from datetime import UTC, date, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.seed import GLOBAL_EXERCISE_CATALOG, seed_global_exercises


async def _register_and_headers(client: AsyncClient, email: str) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Phase2Password!2026",
            "display_name": "Iron Athlete",
        },
    )
    assert resp.status_code == 201
    token = resp.json()["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def test_seed_global_exercises_is_strictly_idempotent(db_session: AsyncSession) -> None:
    first = await seed_global_exercises(db_session)
    assert first.created == len(GLOBAL_EXERCISE_CATALOG)
    assert first.skipped == 0
    assert first.total_catalog >= 25

    second = await seed_global_exercises(db_session)
    assert second.created == 0
    assert second.skipped == len(GLOBAL_EXERCISE_CATALOG)
    assert second.total_catalog == first.total_catalog


async def test_full_phase2_workout_progression_stagnation_and_analytics_flow(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_global_exercises(db_session)
    headers = await _register_and_headers(client, "flow@irontrack.io")

    # 1. Search seeded exercises & filter by muscle group
    bench_search = await client.get(
        "/api/v1/exercises",
        params={"muscle_group": "chest", "search": "bench"},
        headers=headers,
    )
    assert bench_search.status_code == 200
    bench_list = bench_search.json()
    assert len(bench_list) == 1
    bench_id = bench_list[0]["id"]
    assert bench_list[0]["is_global"] is True
    assert bench_list[0]["is_compound"] is True

    squat_search = await client.get(
        "/api/v1/exercises",
        params={"search": "Barbell Back Squat"},
        headers=headers,
    )
    squat_id = squat_search.json()[0]["id"]

    # 2. Create, update, and verify custom user exercise
    custom_resp = await client.post(
        "/api/v1/exercises",
        json={
            "name": "Paused Bench Press",
            "equipment": "barbell",
            "is_compound": True,
            "default_increment_kg": "2.50",
            "primary_muscle": "chest",
            "secondary_muscles": ["triceps"],
        },
        headers=headers,
    )
    assert custom_resp.status_code == 201
    custom_id = custom_resp.json()["id"]
    assert custom_resp.json()["is_global"] is False

    patch_custom = await client.patch(
        f"/api/v1/exercises/{custom_id}",
        json={"name": "Competition Paused Bench Press"},
        headers=headers,
    )
    assert patch_custom.status_code == 200
    assert patch_custom.json()["name"] == "Competition Paused Bench Press"

    # 3. Create Upper/Lower Routine with target sets, rep range, and RPE
    routine_resp = await client.post(
        "/api/v1/routines",
        json={
            "name": "Upper / Lower Strength",
            "description": "4-day hypertrophy & strength split",
            "is_active": True,
            "days": [
                {
                    "name": "Upper A",
                    "day_order": 1,
                    "exercises": [
                        {
                            "exercise_id": bench_id,
                            "sort_order": 1,
                            "target_sets": 3,
                            "target_rep_min": 6,
                            "target_rep_max": 8,
                            "target_rpe": "8.0",
                            "rest_seconds": 180,
                        }
                    ],
                },
                {
                    "name": "Lower A",
                    "day_order": 2,
                    "exercises": [
                        {
                            "exercise_id": squat_id,
                            "sort_order": 1,
                            "target_sets": 3,
                            "target_rep_min": 5,
                            "target_rep_max": 8,
                            "target_rpe": "8.0",
                            "rest_seconds": 180,
                        }
                    ],
                },
            ],
        },
        headers=headers,
    )
    assert routine_resp.status_code == 201
    routine = routine_resp.json()
    upper_day_id = routine["days"][0]["id"]
    lower_day_id = routine["days"][1]["id"]

    # 4. Cold start progression before any completed workouts
    cold_prog = await client.get(f"/api/v1/analytics/progression/{bench_id}", headers=headers)
    assert cold_prog.status_code == 200
    assert cold_prog.json()["action"] == "insufficient_data"

    # 5. Log 3 completed sessions across 3 consecutive weeks:
    #    - Bench Press hits top of range (8 reps @ RPE 7.5 / RIR 2.5) -> increase_weight +2.5 kg
    #    - Back Squat plateaus across 3 weeks (120x5 -> 120x5 -> 117.5x5) -> plateau_detected!
    now = datetime.now(UTC)
    session_specs = [
        (now - timedelta(days=14), "80.00", 6, "120.00", 5),
        (now - timedelta(days=7), "80.00", 7, "120.00", 5),
        (now - timedelta(days=1), "80.00", 8, "117.50", 5),
    ]

    for started_at, bench_w, bench_reps, squat_w, squat_reps in session_specs:
        # Upper session (from routine_day_id)
        s_resp = await client.post(
            "/api/v1/workouts",
            json={"routine_day_id": upper_day_id, "started_at": started_at.isoformat()},
            headers=headers,
        )
        assert s_resp.status_code == 201
        s_id = s_resp.json()["id"]

        # Warmup set (excluded from e1RM and volume)
        warmup_resp = await client.post(
            f"/api/v1/workouts/{s_id}/sets",
            json={
                "exercise_id": bench_id,
                "set_type": "warmup",
                "weight_kg": "40.00",
                "reps": 10,
            },
            headers=headers,
        )
        assert warmup_resp.status_code == 201
        assert warmup_resp.json()["estimated_1rm"] == "0.00"

        # Two working sets using RIR=2.5 (canonical RPE=7.5)
        for _ in range(2):
            w_resp = await client.post(
                f"/api/v1/workouts/{s_id}/sets",
                json={
                    "exercise_id": bench_id,
                    "set_type": "working",
                    "weight_kg": bench_w,
                    "reps": bench_reps,
                    "rir": "2.5",
                },
                headers=headers,
            )
            assert w_resp.status_code == 201
            assert w_resp.json()["rpe"] == "7.5"
            assert w_resp.json()["rir"] == "2.5"

        comp = await client.post(
            f"/api/v1/workouts/{s_id}/complete",
            json={"completed_at": (started_at + timedelta(minutes=50)).isoformat()},
            headers=headers,
        )
        assert comp.status_code == 200
        assert comp.json()["completed_at"] is not None

        # Lower session (Squat plateauing across 3 consecutive weeks)
        sq_resp = await client.post(
            "/api/v1/workouts",
            json={"routine_day_id": lower_day_id, "started_at": started_at.isoformat()},
            headers=headers,
        )
        assert sq_resp.status_code == 201
        sq_id = sq_resp.json()["id"]

        sq_set = await client.post(
            f"/api/v1/workouts/{sq_id}/sets",
            json={
                "exercise_id": squat_id,
                "set_type": "working",
                "weight_kg": squat_w,
                "reps": squat_reps,
                "rpe": "9.0",
            },
            headers=headers,
        )
        assert sq_set.status_code == 201

        await client.post(
            f"/api/v1/workouts/{sq_id}/complete",
            json={"completed_at": (started_at + timedelta(minutes=55)).isoformat()},
            headers=headers,
        )

    # 6. Verify paginated workout history
    history = await client.get(
        "/api/v1/workouts",
        params={"limit": 3, "offset": 0},
        headers=headers,
    )
    assert history.status_code == 200
    assert history.json()["total"] == 6
    assert len(history.json()["items"]) == 3

    # 7. Verify Bodyweight same-day idempotent upsert + 7-day calendar rolling average analytics
    today = date.today()
    bw_day1 = today - timedelta(days=10)
    bw_day2 = today - timedelta(days=2)

    bw1 = await client.post(
        "/api/v1/bodyweight",
        json={"logged_date": bw_day1.isoformat(), "weight_kg": "82.00"},
        headers=headers,
    )
    assert bw1.status_code == 200
    # Upsert same date -> updates weight without creating duplicate row
    bw1_update = await client.post(
        "/api/v1/bodyweight",
        json={"logged_date": bw_day1.isoformat(), "weight_kg": "81.50", "notes": "Corrected"},
        headers=headers,
    )
    assert bw1_update.status_code == 200
    assert bw1_update.json()["id"] == bw1.json()["id"]
    assert bw1_update.json()["weight_kg"] == "81.50"

    await client.post(
        "/api/v1/bodyweight",
        json={"logged_date": bw_day2.isoformat(), "weight_kg": "80.50"},
        headers=headers,
    )
    await client.post(
        "/api/v1/bodyweight",
        json={"logged_date": today.isoformat(), "weight_kg": "79.50"},
        headers=headers,
    )

    bw_analytics = await client.get("/api/v1/analytics/bodyweight", headers=headers)
    assert bw_analytics.status_code == 200
    bw_data = bw_analytics.json()
    assert len(bw_data["points"]) == 3
    assert bw_data["latest_rolling_avg_7d"] == "80.00"
    assert bw_data["net_weekly_change_kg"] == "-1.50"

    # 8. Verify Analytics: e1RM, Weekly Volume (with/without secondary), and Recommendations
    e1rm_resp = await client.get(f"/api/v1/analytics/e1rm/{bench_id}", headers=headers)
    assert e1rm_resp.status_code == 200
    assert len(e1rm_resp.json()["points"]) == 3

    vol_with_sec = await client.get(
        "/api/v1/analytics/volume",
        params={"include_secondary": "true", "weeks": 4},
        headers=headers,
    )
    assert vol_with_sec.status_code == 200
    assert vol_with_sec.json()["include_secondary"] is True
    assert any("triceps" in week["muscle_sets"] for week in vol_with_sec.json()["weeks"])

    vol_primary_only = await client.get(
        "/api/v1/analytics/volume",
        params={"include_secondary": "false", "weeks": 4},
        headers=headers,
    )
    assert vol_primary_only.status_code == 200
    assert all("triceps" not in week["muscle_sets"] for week in vol_primary_only.json()["weeks"])

    recs_resp = await client.get("/api/v1/analytics/recommendations", headers=headers)
    assert recs_resp.status_code == 200
    recs = recs_resp.json()

    bench_rec = next(p for p in recs["progressions"] if p["exercise_id"] == bench_id)
    assert bench_rec["action"] == "increase_weight"
    assert bench_rec["recommended_weight_kg"] == "82.50"
    assert bench_rec["recommended_rep_target"] == 6

    squat_alert = next(
        (a for a in recs["stagnation_alerts"] if a["exercise_id"] == squat_id),
        None,
    )
    assert squat_alert is not None
    assert squat_alert["plateau_detected"] is True
    assert squat_alert["consecutive_stagnant_weeks"] >= 3


async def test_openapi_schema_generates_cleanly_with_all_phase2_routes(client: AsyncClient) -> None:
    resp = await client.get("/openapi.json")
    assert resp.status_code == 200
    paths = resp.json()["paths"]
    for expected in (
        "/health",
        "/api/v1/auth/register",
        "/api/v1/exercises",
        "/api/v1/routines",
        "/api/v1/workouts",
        "/api/v1/bodyweight",
        "/api/v1/analytics/e1rm/{exercise_id}",
        "/api/v1/analytics/volume",
        "/api/v1/analytics/bodyweight",
        "/api/v1/analytics/recommendations",
    ):
        assert expected in paths
