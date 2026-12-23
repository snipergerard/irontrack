from httpx import AsyncClient


async def test_register_login_me_refresh_and_logout_lifecycle(client: AsyncClient) -> None:
    # 1. Register
    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "Lifter@IronTrack.io",
            "password": "HeavySquat!2026",
            "display_name": "Gerardo",
            "unit_preference": "kg",
        },
    )
    assert reg_resp.status_code == 201
    reg_data = reg_resp.json()
    assert reg_data["user"]["email"] == "lifter@irontrack.io"
    assert reg_data["user"]["display_name"] == "Gerardo"
    assert reg_data["tokens"]["token_type"] == "bearer"

    access_token = reg_data["tokens"]["access_token"]
    refresh_token = reg_data["tokens"]["refresh_token"]

    # 2. Access protected /me endpoint
    me_resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "lifter@irontrack.io"

    # 3. Rotate refresh token
    refresh_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_resp.status_code == 200
    rotated_tokens = refresh_resp.json()
    assert rotated_tokens["refresh_token"] != refresh_token
    assert rotated_tokens["access_token"] != access_token

    # 4. New access token works on /me
    me_after_refresh = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {rotated_tokens['access_token']}"},
    )
    assert me_after_refresh.status_code == 200

    # 5. Logout revokes active refresh token
    logout_resp = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": rotated_tokens["refresh_token"]},
    )
    assert logout_resp.status_code == 204

    # 6. Login still succeeds with valid credentials
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "lifter@irontrack.io",
            "password": "HeavySquat!2026",
        },
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["user"]["email"] == "lifter@irontrack.io"


async def test_duplicate_email_registration_returns_409(client: AsyncClient) -> None:
    payload = {
        "email": "duplicate@irontrack.io",
        "password": "HeavyBench!2026",
        "display_name": "Lifter One",
    }
    first = await client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    second = await client.post(
        "/api/v1/auth/register",
        json={**payload, "email": "DUPLICATE@irontrack.io"},
    )
    assert second.status_code == 409
    assert second.json()["error_code"] == "user_already_exists"


async def test_invalid_credentials_and_protected_route_guards(client: AsyncClient) -> None:
    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "guard@irontrack.io",
            "password": "CorrectPassword!1",
            "display_name": "Guard Test",
        },
    )
    assert reg_resp.status_code == 201
    refresh_token = reg_resp.json()["tokens"]["refresh_token"]

    # Wrong password
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "guard@irontrack.io", "password": "WrongPassword!1"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["error_code"] == "invalid_credentials"

    # Missing Bearer header
    no_auth = await client.get("/api/v1/auth/me")
    assert no_auth.status_code == 401

    # Passing a refresh token as an access token must fail
    wrong_type = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {refresh_token}"},
    )
    assert wrong_type.status_code == 401
    assert wrong_type.json()["error_code"] == "invalid_token"


async def test_refresh_token_reuse_detection_revokes_all_user_sessions(client: AsyncClient) -> None:
    # Register (Session A -> refresh_a1)
    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "reuse@irontrack.io",
            "password": "ReuseTest!2026",
            "display_name": "Reuse Lifter",
        },
    )
    assert reg_resp.status_code == 201
    refresh_a1 = reg_resp.json()["tokens"]["refresh_token"]

    # Second concurrent login on another device (Session B -> refresh_b1)
    login_b = await client.post(
        "/api/v1/auth/login",
        json={"email": "reuse@irontrack.io", "password": "ReuseTest!2026"},
    )
    assert login_b.status_code == 200
    refresh_b1 = login_b.json()["tokens"]["refresh_token"]

    # Legitimate rotation on Session A (refresh_a1 -> refresh_a2)
    rotate_a = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_a1},
    )
    assert rotate_a.status_code == 200
    refresh_a2 = rotate_a.json()["refresh_token"]

    # Attacker replays already-rotated refresh_a1 -> triggers reuse detection!
    replay_a1 = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_a1},
    )
    assert replay_a1.status_code == 401
    assert replay_a1.json()["error_code"] == "token_reuse_detected"

    # Both legitimate descendant refresh_a2 AND concurrent device refresh_b1 must now be revoked!
    use_a2 = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_a2},
    )
    assert use_a2.status_code == 401
    assert use_a2.json()["error_code"] == "token_reuse_detected"

    use_b1 = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_b1},
    )
    assert use_b1.status_code == 401
    assert use_b1.json()["error_code"] == "token_reuse_detected"
