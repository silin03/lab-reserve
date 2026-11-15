"""认证接口测试。"""
from tests.conftest import ADMIN_PASSWORD, login


def test_register_success_and_me(client):
    response = client.post(
        "/api/auth/register",
        json={"name": "新同学", "email": "New@Lab.Local", "password": "Passw0rd!"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["email"] == "new@lab.local"
    assert body["role"] == "student"

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["id"] == body["id"]


def test_register_duplicate_email(client, seeded):
    response = client.post(
        "/api/auth/register",
        json={
            "name": "重复用户",
            "email": seeded["student"].email,
            "password": "Passw0rd!",
        },
    )
    assert response.status_code == 409
    assert "已注册" in response.json()["detail"]


def test_register_rejects_weak_and_invalid_input(client):
    weak = client.post(
        "/api/auth/register",
        json={"name": "弱密码", "email": "weak@lab.local", "password": "12345678"},
    )
    assert weak.status_code == 422

    bad_email = client.post(
        "/api/auth/register",
        json={"name": "坏邮箱", "email": "not-an-email", "password": "Passw0rd!"},
    )
    assert bad_email.status_code == 422


def test_login_wrong_password_and_unknown_email(client, seeded):
    wrong = client.post(
        "/api/auth/login",
        json={"email": seeded["student"].email, "password": "WrongPass1"},
    )
    assert wrong.status_code == 401

    unknown = client.post(
        "/api/auth/login",
        json={"email": "nobody@lab.local", "password": "Passw0rd!"},
    )
    assert unknown.status_code == 401


def test_login_and_logout_flow(client, seeded):
    login(client, seeded["admin"].email, ADMIN_PASSWORD)
    assert client.get("/api/auth/me").json()["role"] == "admin"

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_me_requires_login(client):
    assert client.get("/api/auth/me").status_code == 401


def test_tampered_session_cookie_is_rejected(client, seeded):
    login(client, seeded["student"].email, "Student123!")
    client.cookies.set("lab_session", "tampered.token")
    assert client.get("/api/auth/me").status_code == 401
