from fastapi.testclient import TestClient
from tests.conftest import login_as


def test_health_and_default_admin_login(app_client: TestClient):
    res = app_client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    # Unauthenticated /me returns 401
    assert app_client.get("/api/auth/me").status_code == 401

    # Login with seeded admin
    login_res = login_as(app_client, "admin", "admin123")
    assert login_res.status_code == 200
    assert "mdhub_session" in login_res.cookies
    body = login_res.json()
    assert body["username"] == "admin"
    assert body["role"] == "admin"
    assert body["home_workspace_id"] is not None

    me_res = app_client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.json()["username"] == "admin"

    # Logout clears session
    logout_res = app_client.post("/api/auth/logout")
    assert logout_res.status_code == 200
    assert app_client.get("/api/auth/me").status_code == 401


def test_admin_creates_user_and_role_restrictions(app_client: TestClient):
    assert login_as(app_client, "admin", "admin123").status_code == 200

    # Create regular user
    create_res = app_client.post(
        "/api/users",
        json={
            "username": "maria",
            "display_name": "Maria Silva",
            "password": "secret-password",
            "role": "user",
        },
    )
    assert create_res.status_code == 201
    maria = create_res.json()
    assert maria["username"] == "maria"
    assert maria["role"] == "user"
    assert "password_hash" not in maria

    # Duplicate username rejected
    dup_res = app_client.post(
        "/api/users",
        json={
            "username": "maria",
            "display_name": "Outro",
            "password": "secret-password",
            "role": "user",
        },
    )
    assert dup_res.status_code == 409

    # Login as maria
    app_client.post("/api/auth/logout")
    assert login_as(app_client, "maria", "wrong").status_code == 401
    maria_login = login_as(app_client, "maria", "secret-password")
    assert maria_login.status_code == 200
    assert maria_login.json()["home_workspace_id"] is not None

    # Regular user cannot access admin endpoints
    assert app_client.get("/api/users").status_code == 403
    assert app_client.post(
        "/api/users",
        json={"username": "joao", "display_name": "Joao", "password": "pw", "role": "user"},
    ).status_code == 403

    # Regular user CAN access directory of active users (without sensitive fields)
    dir_res = app_client.get("/api/users/directory")
    assert dir_res.status_code == 200
    usernames = {u["username"] for u in dir_res.json()}
    assert {"admin", "maria"}.issubset(usernames)
    for item in dir_res.json():
        assert set(item.keys()) == {"id", "username", "display_name"}

    # Change own password
    cp_res = app_client.post(
        "/api/auth/change-password",
        json={"current_password": "secret-password", "new_password": "new-password-123"},
    )
    assert cp_res.status_code == 200

    app_client.post("/api/auth/logout")
    assert login_as(app_client, "maria", "secret-password").status_code == 401
    assert login_as(app_client, "maria", "new-password-123").status_code == 200

    # Admin deactivates maria -> maria cannot log in
    app_client.post("/api/auth/logout")
    assert login_as(app_client, "admin", "admin123").status_code == 200
    patch_res = app_client.patch(
        f"/api/users/{maria['id']}",
        json={"is_active": False},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["is_active"] is False

    app_client.post("/api/auth/logout")
    assert login_as(app_client, "maria", "new-password-123").status_code == 403
