"""Admin settings: profile, platform information, preference and access."""
import pytest

from app.extensions import db
from app.models import PlatformSettings, Role, User

API = "/api/v1"
ADMIN = f"{API}/admin"
PASSWORD = "a-long-test-password"
EMPTY = {"platform_name": "EduKid", "description": None, "contact_email": None,
         "contact_phone": None}
ROUTES = ["/profile", "/settings/platform", "/settings/appearance"]


def account(client, role, name, **identity):
    user = User(full_name=name, role=role, **identity)
    user.set_password(PASSWORD)
    db.session.add(user)
    db.session.commit()
    response = client.post(f"{API}/auth/login", json={**identity, "password": PASSWORD})
    return {"Authorization": f"Bearer {response.json['access_token']}"}


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def admin(client):
    return account(client, Role.ADMIN, "Admin", email="admin@example.test")


def test_profile_read_and_name_update(client, admin):
    before = client.get(f"{ADMIN}/profile", headers=admin)
    assert set(before.json) == {"id", "full_name", "email", "username", "role", "is_active",
                                "created_at"}
    updated = client.put(f"{ADMIN}/profile", json={"full_name": "  Nadia  "}, headers=admin)
    assert updated.status_code == 200 and updated.json["full_name"] == "Nadia"
    assert client.get(f"{API}/auth/me", headers=admin).json["full_name"] == "Nadia"
    assert updated.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("body", [
    {}, {"full_name": " "}, {"full_name": "a" * 151}, {"full_name": "A", "role": "CHILD"},
    {"full_name": "A", "is_active": False}, {"full_name": "A", "email": "x@y.test"},
    {"full_name": "A", "password": "another-password"}])
def test_profile_refuses_other_changes(client, admin, body):
    assert client.put(f"{ADMIN}/profile", json=body, headers=admin).status_code == 400
    me = client.get(f"{API}/auth/me", headers=admin).json
    assert (me["full_name"], me["role"], me["email"]) == ("Admin", "ADMIN", "admin@example.test")


def test_platform_settings_persist_in_one_row(client, admin):
    url = f"{ADMIN}/settings/platform"
    assert client.get(url, headers=admin).json == EMPTY
    assert db.session.query(PlatformSettings).count() == 0
    body = {"platform_name": "EduKid DZ", "description": "École à l’hôpital",
            "contact_email": "Contact@Example.test", "contact_phone": "+213 21 00 00 00"}
    assert client.put(url, json=body, headers=admin).status_code == 200
    expected = {**body, "contact_email": "contact@example.test"}
    db.session.remove()
    assert client.get(url, headers=admin).json == expected
    cleared = client.put(url, json={"platform_name": "EduKid"}, headers=admin)
    assert cleared.json == EMPTY and db.session.query(PlatformSettings).count() == 1


@pytest.mark.parametrize("change", [
    {"platform_name": ""}, {"platform_name": "a" * 101}, {"description": "a" * 501},
    {"contact_email": "nope"}, {"contact_phone": "abc"}, {"contact_phone": "12"},
    {"id": 2}])
def test_invalid_platform_settings_are_refused(client, admin, change):
    response = client.put(f"{ADMIN}/settings/platform", headers=admin,
                          json={"platform_name": "EduKid", **change})
    assert (response.status_code, response.json["error"]) == (400, "invalid_request")
    assert db.session.query(PlatformSettings).count() == 0


def test_preference_is_stored_per_administrator(client, admin):
    url = f"{ADMIN}/settings/appearance"
    other = account(client, Role.ADMIN, "Other", email="other@example.test")
    assert client.get(url, headers=admin).json == {"reduce_motion": False}
    assert client.put(url, json={"reduce_motion": True}, headers=admin).status_code == 200
    assert client.get(url, headers=admin).json == {"reduce_motion": True}
    assert client.get(url, headers=other).json == {"reduce_motion": False}
    assert client.put(url, json={"reduce_motion": "yes"}, headers=admin).status_code == 400


@pytest.mark.parametrize("role", [Role.HOSPITAL, Role.TEACHER, Role.CHILD])
def test_only_admin_has_access(client, role):
    identity = {"username": "kid"} if role is Role.CHILD else {"email": "x@example.test"}
    headers = account(client, role, "Other", **identity)
    for route in ROUTES:
        for method in (client.get, client.put):
            assert method(f"{ADMIN}{route}", json={}, headers=headers).status_code == 403
            assert method(f"{ADMIN}{route}", json={}).status_code == 401
