def register_user(client, email="learner@mohan.com", role="user", headers=None):
    return client.post(
        "/auth/register",
        json={
            "email": email,
            "password": "StrongPass123!",
            "role": role,
        },
        headers=headers,
    )


def get_token(client, email="learner@mohan.com", password="StrongPass123!"):
    response = client.post(
        "/auth/token",
        data={"username": email, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def test_register_and_get_current_user(client):
    response = register_user(client)

    assert response.status_code == 201
    assert response.json()["role"] == "user"
    assert "hashed_password" not in response.json()
    assert "password" not in response.json()

    token = get_token(client)
    current_user = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert current_user.status_code == 200
    assert current_user.json()["email"] == "learner@mohan.com"


def test_login_rejects_wrong_password(client):
    register_user(client)

    response = client.post(
        "/auth/token",
        data={"username": "learner@mohan.com", "password": "WrongPassword!"},
    )

    assert response.status_code == 401


def test_admin_registration_requires_invite_key(client):
    denied = register_user(
        client,
        email="admin@mohan.com",
        role="admin",
    )
    assert denied.status_code == 403

    accepted = register_user(
        client,
        email="admin@mohan.com",
        role="admin",
        headers={"X-Admin-Invite-Key": "test-admin-invite-key"},
    )

    assert accepted.status_code == 201
    assert accepted.json()["role"] == "admin"


def test_employee_routes_require_authentication_and_admin_role(client):
    no_token = client.get("/employees")
    assert no_token.status_code == 401

    register_user(client)
    user_token = get_token(client)
    user_delete = client.delete(
        "/employees/-1",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert user_delete.status_code == 403

    admin_registration = register_user(
        client,
        email="admin@mohan.com",
        role="admin",
        headers={"X-Admin-Invite-Key": "test-admin-invite-key"},
    )
    assert admin_registration.status_code == 201

    admin_token = get_token(client, email="admin@mohan.com")
    admin_delete = client.delete(
        "/employees/-1",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    # 404 shows the admin check passed; employee -1 does not exist.
    assert admin_delete.status_code == 404
