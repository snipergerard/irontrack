from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.seed import GLOBAL_EXERCISE_CATALOG, seed_global_exercises
from app.models.exercise import Exercise


async def _register(client: AsyncClient, email: str) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "RecommenderPass!2026",
            "display_name": email.split("@")[0],
        },
    )
    assert resp.status_code == 201
    token = resp.json()["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def test_seed_updates_existing_rows_in_place_and_remains_idempotent(
    db_session: AsyncSession,
) -> None:
    first = await seed_global_exercises(db_session)
    assert first.created == len(GLOBAL_EXERCISE_CATALOG)
    assert first.updated == 0

    # Simulate legacy rows migrated with empty form_cues and default_rest_seconds=90
    rows = (
        await db_session.execute(select(Exercise).where(Exercise.user_id.is_(None)))
    ).scalars().all()
    for row in rows:
        row.form_cues = []
        row.default_rest_seconds = 90
    await db_session.commit()

    # Running seed updates all 30 global exercises in-place without duplicating
    repaired = await seed_global_exercises(db_session)
    assert repaired.created == 0
    assert repaired.updated == len(GLOBAL_EXERCISE_CATALOG)
    assert repaired.total_catalog == len(GLOBAL_EXERCISE_CATALOG)

    # Running seed a second time is a pure no-op
    idempotent = await seed_global_exercises(db_session)
    assert idempotent.created == 0
    assert idempotent.updated == 0
    assert idempotent.skipped == len(GLOBAL_EXERCISE_CATALOG)

    verified_rows = (
        await db_session.execute(select(Exercise).where(Exercise.user_id.is_(None)))
    ).scalars().all()
    assert len(verified_rows) == len(GLOBAL_EXERCISE_CATALOG)
    assert all(len(row.form_cues) >= 3 for row in verified_rows)
    assert all(30 <= row.default_rest_seconds <= 300 for row in verified_rows)


async def test_exercises_api_exposes_and_persists_guidance_fields(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_global_exercises(db_session)
    headers = await _register(client, "cues@irontrack.io")

    # Global seeded exercises return form_cues and default_rest_seconds
    bench_resp = await client.get(
        "/api/v1/exercises",
        params={"search": "Barbell Bench Press"},
        headers=headers,
    )
    assert bench_resp.status_code == 200
    bench = bench_resp.json()[0]
    assert bench["default_rest_seconds"] == 180
    assert len(bench["form_cues"]) >= 3

    # Custom exercise allows custom form_cues and default_rest_seconds
    create_resp = await client.post(
        "/api/v1/exercises",
        json={
            "name": "Meadows Row",
            "equipment": "barbell",
            "is_compound": True,
            "default_rest_seconds": 120,
            "form_cues": ["Hinge solidly.", "Drive elbow high and back."],
            "primary_muscle": "back",
            "secondary_muscles": ["biceps"],
        },
        headers=headers,
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["default_rest_seconds"] == 120
    assert created["form_cues"] == ["Hinge solidly.", "Drive elbow high and back."]


async def test_session_recommendation_endpoint_flows_validation_and_idor(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_global_exercises(db_session)
    headers_a = await _register(client, "rec_a@irontrack.io")
    headers_b = await _register(client, "rec_b@irontrack.io")

    # 1. Invalid query params rejected with 422
    bad_minutes = await client.get(
        "/api/v1/recommendations/session",
        params={"available_minutes": 5},
        headers=headers_a,
    )
    assert bad_minutes.status_code == 422

    bad_target = await client.get(
        "/api/v1/recommendations/session",
        params={"weekly_set_target": 2.0},
        headers=headers_a,
    )
    assert bad_target.status_code == 422

    # 2. Cold start for User A (45 min)
    cold = await client.get(
        "/api/v1/recommendations/session",
        params={"available_minutes": 45},
        headers=headers_a,
    )
    assert cold.status_code == 200
    cold_body = cold.json()
    assert cold_body["is_cold_start"] is True
    assert cold_body["estimated_duration_minutes"] <= 45
    assert len(cold_body["exercises"]) >= 2
    assert all(len(ex["form_cues"]) >= 3 for ex in cold_body["exercises"])

    # 3. User A logs a recent Chest session (10h ago) and creates a private custom exercise
    custom_a = await client.post(
        "/api/v1/exercises",
        json={
            "name": "User A Secret Chest Press",
            "equipment": "machine",
            "is_compound": True,
            "default_rest_seconds": 120,
            "form_cues": ["Secret cue 1", "Secret cue 2"],
            "primary_muscle": "chest",
        },
        headers=headers_a,
    )
    assert custom_a.status_code == 201
    custom_a_id = custom_a.json()["id"]

    bench_id = (
        await client.get(
            "/api/v1/exercises",
            params={"search": "Barbell Bench Press"},
            headers=headers_a,
        )
    ).json()[0]["id"]

    started = datetime.now(UTC) - timedelta(hours=10)
    w_resp = await client.post(
        "/api/v1/workouts",
        json={"title": "Recent Chest", "started_at": started.isoformat()},
        headers=headers_a,
    )
    w_id = w_resp.json()["id"]
    for _ in range(3):
        await client.post(
            f"/api/v1/workouts/{w_id}/sets",
            json={
                "exercise_id": bench_id,
                "set_type": "working",
                "weight_kg": "80.00",
                "reps": 8,
                "rpe": "7.5",
            },
            headers=headers_a,
        )
    await client.post(
        f"/api/v1/workouts/{w_id}/complete",
        json={"completed_at": (started + timedelta(minutes=45)).isoformat()},
        headers=headers_a,
    )

    # Forcing focus_muscles=chest triggers recovery_warning (< 48h) and avoids repeating Bench Press
    focused = await client.get(
        "/api/v1/recommendations/session",
        params={"available_minutes": 40, "focus_muscles": ["chest"]},
        headers=headers_a,
    )
    assert focused.status_code == 200
    focused_body = focused.json()
    assert focused_body["recovery_warning"] is not None
    assert focused_body["estimated_duration_minutes"] <= 40
    assert focused_body["exercises"][0]["exercise_id"] != bench_id

    # 4. Anti-IDOR: User B remains cold_start and NEVER receives User A's custom exercise
    rec_b = await client.get(
        "/api/v1/recommendations/session",
        params={"available_minutes": 75, "focus_muscles": ["chest"]},
        headers=headers_b,
    )
    assert rec_b.status_code == 200
    rec_b_body = rec_b.json()
    assert rec_b_body["is_cold_start"] is True
    assert rec_b_body["recovery_warning"] is None
    assert all(ex["exercise_id"] != custom_a_id for ex in rec_b_body["exercises"])

    # 5. OpenAPI includes /api/v1/recommendations/session
    openapi = await client.get("/openapi.json")
    assert openapi.status_code == 200
    assert "/api/v1/recommendations/session" in openapi.json()["paths"]
