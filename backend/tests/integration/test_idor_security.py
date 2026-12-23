from datetime import date

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.seed import seed_global_exercises


async def _register(client: AsyncClient, email: str) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongSecurity!2026",
            "display_name": email.split("@")[0],
        },
    )
    assert resp.status_code == 201
    token = resp.json()["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def test_strict_user_isolation_prevents_idor_across_all_resources(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_global_exercises(db_session)
    headers_a = await _register(client, "user_a@irontrack.io")
    headers_b = await _register(client, "user_b@irontrack.io")

    # Fetch a global exercise
    global_list = await client.get("/api/v1/exercises", headers=headers_a)
    global_exercise_id = global_list.json()[0]["id"]

    # Global exercises must be protected from edit/delete (403)
    patch_global = await client.patch(
        f"/api/v1/exercises/{global_exercise_id}",
        json={"name": "Hacked Global"},
        headers=headers_b,
    )
    assert patch_global.status_code == 403
    delete_global = await client.delete(
        f"/api/v1/exercises/{global_exercise_id}",
        headers=headers_b,
    )
    assert delete_global.status_code == 403

    # User A creates private custom exercise, routine, workout, set, and bodyweight entry
    ex_a = await client.post(
        "/api/v1/exercises",
        json={
            "name": "User A Secret Lift",
            "equipment": "barbell",
            "is_compound": True,
            "primary_muscle": "chest",
        },
        headers=headers_a,
    )
    assert ex_a.status_code == 201
    ex_a_id = ex_a.json()["id"]

    routine_a = await client.post(
        "/api/v1/routines",
        json={
            "name": "User A Split",
            "days": [
                {
                    "name": "Day 1",
                    "day_order": 1,
                    "exercises": [
                        {
                            "exercise_id": ex_a_id,
                            "sort_order": 1,
                            "target_sets": 3,
                            "target_rep_min": 6,
                            "target_rep_max": 10,
                        }
                    ],
                }
            ],
        },
        headers=headers_a,
    )
    assert routine_a.status_code == 201
    routine_a_id = routine_a.json()["id"]
    routine_day_a_id = routine_a.json()["days"][0]["id"]

    workout_a = await client.post(
        "/api/v1/workouts",
        json={"routine_day_id": routine_day_a_id},
        headers=headers_a,
    )
    assert workout_a.status_code == 201
    workout_a_id = workout_a.json()["id"]

    set_a = await client.post(
        f"/api/v1/workouts/{workout_a_id}/sets",
        json={
            "exercise_id": ex_a_id,
            "weight_kg": "100.00",
            "reps": 5,
            "rpe": "8.0",
        },
        headers=headers_a,
    )
    assert set_a.status_code == 201
    set_a_id = set_a.json()["id"]

    bw_a = await client.post(
        "/api/v1/bodyweight",
        json={"logged_date": date.today().isoformat(), "weight_kg": "80.00"},
        headers=headers_a,
    )
    assert bw_a.status_code == 200
    bw_a_id = bw_a.json()["id"]

    # --- User B attempts cross-tenant IDOR access on EVERY resource of User A ---
    assert (await client.get(f"/api/v1/exercises/{ex_a_id}", headers=headers_b)).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/exercises/{ex_a_id}",
            json={"name": "Hijacked"},
            headers=headers_b,
        )
    ).status_code == 404
    assert (
        await client.delete(f"/api/v1/exercises/{ex_a_id}", headers=headers_b)
    ).status_code == 404

    assert (
        await client.get(f"/api/v1/routines/{routine_a_id}", headers=headers_b)
    ).status_code == 404
    assert (
        await client.put(
            f"/api/v1/routines/{routine_a_id}",
            json={"name": "Hijacked", "days": [{"name": "X", "day_order": 1, "exercises": []}]},
            headers=headers_b,
        )
    ).status_code == 404
    assert (
        await client.delete(f"/api/v1/routines/{routine_a_id}", headers=headers_b)
    ).status_code == 404

    # User B cannot start a workout from User A's routine day
    assert (
        await client.post(
            "/api/v1/workouts",
            json={"routine_day_id": routine_day_a_id},
            headers=headers_b,
        )
    ).status_code == 404

    # User B cannot read, complete, delete, or manipulate sets in User A's workout
    assert (
        await client.get(f"/api/v1/workouts/{workout_a_id}", headers=headers_b)
    ).status_code == 404
    assert (
        await client.post(
            f"/api/v1/workouts/{workout_a_id}/complete",
            json={},
            headers=headers_b,
        )
    ).status_code == 404
    assert (
        await client.delete(f"/api/v1/workouts/{workout_a_id}", headers=headers_b)
    ).status_code == 404
    assert (
        await client.post(
            f"/api/v1/workouts/{workout_a_id}/sets",
            json={"exercise_id": global_exercise_id, "weight_kg": "50.00", "reps": 10},
            headers=headers_b,
        )
    ).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/workouts/{workout_a_id}/sets/{set_a_id}",
            json={"reps": 99},
            headers=headers_b,
        )
    ).status_code == 404
    assert (
        await client.delete(
            f"/api/v1/workouts/{workout_a_id}/sets/{set_a_id}",
            headers=headers_b,
        )
    ).status_code == 404

    # User B cannot log a set in their own session referencing User A's custom exercise
    workout_b = await client.post(
        "/api/v1/workouts",
        json={"title": "B Workout"},
        headers=headers_b,
    )
    workout_b_id = workout_b.json()["id"]
    assert (
        await client.post(
            f"/api/v1/workouts/{workout_b_id}/sets",
            json={"exercise_id": ex_a_id, "weight_kg": "50.00", "reps": 8},
            headers=headers_b,
        )
    ).status_code == 404

    # User B cannot delete User A's bodyweight or read analytics for User A's exercise
    assert (
        await client.delete(f"/api/v1/bodyweight/{bw_a_id}", headers=headers_b)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/analytics/e1rm/{ex_a_id}", headers=headers_b)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/analytics/progression/{ex_a_id}", headers=headers_b)
    ).status_code == 404

    # Verify zero cross-tenant listing leakage
    assert (await client.get("/api/v1/routines", headers=headers_b)).json() == []
    assert (await client.get("/api/v1/bodyweight", headers=headers_b)).json() == []
    b_exercises = (await client.get("/api/v1/exercises", headers=headers_b)).json()
    assert all(item["id"] != ex_a_id for item in b_exercises)
