from uuid import uuid4
from fastapi.testclient import TestClient
from main import app
from auth.security import hash_password
from database.database import SessionLocal
from models.user import UserDB


def new_account(role="viewer"):
    name = f"user_{uuid4().hex[:10]}"
    with SessionLocal() as db:
        user = UserDB(username=name, email=f"{name}@example.com", password_hash=hash_password("TestPassword123"), role=role, is_active=True)
        db.add(user)
        db.commit()
        return {"id": user.id, "username": name, "email": user.email}


def login(client, identifier, password="TestPassword123"):
    return client.post("/auth/login", data={"username": identifier, "password": password})


def headers(response):
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_login_username_email_and_errors():
    account = new_account()
    with TestClient(app) as client:
        assert login(client, f" {account['username']} ").status_code == 200
        assert login(client, account["email"].upper()).status_code == 200
        assert login(client, account["username"], "incorrect").status_code == 401
        assert client.post("/auth/register", json={"username": "", "email": "valid@example.com", "password": "password123"}).status_code == 422
        assert client.post("/auth/register", json={"username": "long_password", "email": "valid@example.com", "password":"x"*73}).status_code == 400


def test_admin_dashboard_denied_to_viewer_and_agent():
    viewer = new_account()
    agent = new_account("support_agent")
    with TestClient(app) as client:
        assert client.get("/admin/overview").status_code == 401
        for account in (viewer, agent):
            token = headers(login(client, account["username"]))
            assert client.get("/admin/overview", headers=token).status_code == 403
            assert client.get("/admin/users", headers=token).status_code == 403
            assert client.post("/admin/users", headers=token, json={"username": "no", "email":"no@example.com","password":"TestPassword123","role":"admin"}).status_code == 403
            assert client.patch(f"/admin/users/{account['id']}", headers=token, json={"role":"admin"}).status_code == 403


def test_admin_create_change_role_disable_audit_and_sessions():
    admin = new_account("admin")
    name = f"new_{uuid4().hex[:10]}"
    with TestClient(app) as client:
        h = headers(login(client, admin["username"]))
        overview = client.get("/admin/overview", headers=h)
        assert overview.status_code == 200, overview.text
        assert overview.json()["current_user"]["id"] == admin["id"]
        assert overview.json()["users"]["by_role"]["admin"] >= 1
        response = client.post("/admin/users", headers=h, json={"username": name, "email":f"{name}@example.com","password":"TestPassword123","role":"viewer"})
        assert response.status_code == 201, response.text
        account = response.json()
        assert "password_hash" not in account and "password" not in account
        user_h = headers(login(client, name))
        assert client.get("/incidents", headers=user_h).status_code == 403
        updated = client.patch(f"/admin/users/{account['id']}", headers=h, json={"role":"support_agent"})
        assert updated.json()["role"] == "support_agent"
        assert client.get("/incidents", headers=user_h).status_code == 200
        assert client.patch(f"/admin/users/{admin['id']}", headers=h, json={"role":"viewer"}).status_code == 409
        assert client.patch(f"/admin/users/{admin['id']}", headers=h, json={"is_active":False}).status_code == 409
        assert client.patch(f"/admin/users/{account['id']}", headers=h, json={"is_active":False}).status_code == 200
        assert client.get("/incidents", headers=user_h).status_code == 401
        assert login(client, name).status_code == 403
        user_list = client.get("/admin/users", headers=h, params={"q":name}).json()
        assert user_list["total"] == 1
        assert user_list["users"][0]["is_active"] is False
        audit = client.get("/admin/audit", headers=h).json()
        assert any(event["target"] == name and event["action"] == "user_created" for event in audit)
        assert any(event["target"] == name and event["changes"].get("is_active",{}).get("to") is False for event in audit)
        assert "TestPassword123" not in str(audit) and "password_hash" not in str(audit)
        assert client.patch(f"/admin/users/{account['id']}", headers=h, json={"is_active":True}).status_code == 200
        assert login(client, name).status_code == 200


def test_password_reset_invalidates_old_token():
    account = new_account()
    with TestClient(app) as client:
        old = headers(login(client, account["username"]))
        with SessionLocal() as db:
            user = db.get(UserDB, account["id"])
            user.password_hash = hash_password("newTestPassword123")
            db.commit()
        assert client.get("/auth/me", headers=old).status_code == 401
        assert login(client, account["username"]).status_code == 401
        assert login(client, account["username"], "newTestPassword123").status_code == 200
