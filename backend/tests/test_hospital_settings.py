"""A hospital reads and edits its own settings; protected fields cannot be changed."""
import pytest

from app.extensions import db
from app.models import Hospital, Role, User

API = "/api/v1"
URL = f"{API}/hospital/settings"
PASSWORD = "a-long-test-password"
VALID = {"institution_name": "CHU Nord", "full_name": "Dr Nord",
         "address": "Alger", "phone": "+213 21 00 00 00"}


def account(client, role, institution=None, **identity):
    user = User(full_name=f"Dr {role.value}", role=role, **identity)
    user.set_password(PASSWORD)
    db.session.add(Hospital(user=user, institution_name=institution) if institution else user)
    db.session.commit()
    response = client.post(f"{API}/auth/login", json={**identity, "password": PASSWORD})
    return {"Authorization": f"Bearer {response.json['access_token']}"}


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def north(client):
    return account(client, Role.HOSPITAL, "CHU Nord", email="n@example.test")


def snapshot():
    """Every stored column of every account and hospital."""
    db.session.remove()
    return [[tuple(getattr(row, c.name) for c in model.__table__.columns)
             for row in db.session.query(model).order_by(model.id)]
            for model in (User, Hospital)]


def test_read_own_settings(client, north):
    response = client.get(URL, headers=north)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert set(response.json) == {"id", "institution_name", "address", "phone", "full_name",
                                  "email", "role", "is_active", "created_at"}
    assert response.json["email"] == "n@example.test"
    assert (response.json["role"], response.json["is_active"]) == ("HOSPITAL", True)
    assert response.json["address"] is None and len(response.json["created_at"]) == 10


def test_update_persists_and_is_normalised(client, north):
    body = {"institution_name": "  EHS d'Oran ", "full_name": " Nadia ",
            "address": "  Oran  ", "phone": " 041 00 00 00 "}
    updated = client.put(URL, json=body, headers=north)
    assert updated.status_code == 200, updated.json
    expected = {name: value.strip() for name, value in body.items()}
    db.session.remove()
    stored = client.get(URL, headers=north).json
    assert stored == updated.json and {n: stored[n] for n in expected} == expected
    assert stored["email"] == "n@example.test"
    assert client.get(f"{API}/hospital/profile", headers=north).json["institution_name"] == "EHS d'Oran"
    assert client.get(f"{API}/auth/me", headers=north).json["full_name"] == "Nadia"


@pytest.mark.parametrize("empty", [None, "   "])
def test_optional_fields_can_be_cleared(client, north, empty):
    client.put(URL, json=VALID, headers=north)
    cleared = client.put(URL, json={**VALID, "address": empty, "phone": empty}, headers=north)
    assert cleared.status_code == 200
    assert cleared.json["address"] is None and cleared.json["phone"] is None


@pytest.mark.parametrize("change", [
    {"role": "ADMIN"}, {"is_active": False}, {"id": 99}, {"hospital_id": 99}, {"user_id": 99},
    {"email": "new@example.test"}, {"username": "boss"}, {"password": "another-password"},
    {"temporary_password": "another-password"}, {"password_hash": "x"},
    {"created_at": "2000-01-01"}, {"permissions": ["manage_users"]}, {"surprise": 1}])
def test_protected_and_unknown_fields_are_refused(client, north, change):
    before = snapshot()
    response = client.put(URL, json={**VALID, **change}, headers=north)
    assert (response.status_code, response.json["error"]) == (400, "invalid_request")
    assert snapshot() == before  # nothing is applied, not even the valid fields


@pytest.mark.parametrize("change", [
    {"institution_name": ""}, {"institution_name": None}, {"institution_name": 5},
    {"institution_name": "a" * 201}, {"institution_name": "a\x00b"},
    {"full_name": "  "}, {"full_name": "a" * 151}, {"address": "a" * 301}, {"address": []},
    {"phone": "abc"}, {"phone": "12"}, {"phone": "1" * 31}, {"phone": 21000000}])
def test_invalid_values_are_refused(client, north, change):
    before = snapshot()
    response = client.put(URL, json={**VALID, **change}, headers=north)
    assert (response.status_code, response.json["error"]) == (400, "invalid_request")
    assert snapshot() == before


@pytest.mark.parametrize("body", [None, [], "text", {}])
def test_bad_bodies_are_refused(client, north, body):
    assert client.put(URL, json=body, headers=north).status_code == 400


def test_an_unchanged_earlier_phone_does_not_block_other_edits(client, north):
    hospital = db.session.query(Hospital).one()
    hospital.phone = "poste 12"
    db.session.commit()
    kept = client.put(URL, json={**VALID, "phone": "poste 12"}, headers=north)
    assert kept.status_code == 200 and kept.json["phone"] == "poste 12"
    assert client.put(URL, json={**VALID, "phone": "poste 13"}, headers=north).status_code == 400


def test_hospitals_are_isolated(client, north):
    south = account(client, Role.HOSPITAL, "CHU Sud", email="s@example.test")
    own = client.get(URL, headers=south).json
    other_id = client.get(URL, headers=north).json["id"]
    query = {"hospital_id": other_id, "id": other_id}
    assert client.get(URL, query_string=query, headers=south).json == own
    assert client.put(URL, query_string=query, json={**VALID, "institution_name": "Changed"},
                      headers=south).json["id"] == own["id"]
    assert client.get(URL, headers=north).json["institution_name"] == "CHU Nord"
    assert client.get(f"{URL}/{other_id}", headers=south).status_code == 404


@pytest.mark.parametrize("role", [Role.ADMIN, Role.TEACHER, Role.CHILD])
def test_other_roles_are_refused(client, role):
    identity = {"username": "kid"} if role is Role.CHILD else {"email": "x@example.test"}
    headers = account(client, role, **identity)
    assert client.get(URL, headers=headers).status_code == 403
    assert client.put(URL, json=VALID, headers=headers).status_code == 403


def test_anonymous_missing_profile_and_other_methods(client, north):
    assert client.get(URL).status_code == 401
    assert client.put(URL, json=VALID).status_code == 401
    for method in (client.post, client.patch, client.delete):
        assert method(URL, json=VALID, headers=north).status_code == 405
    orphan = account(client, Role.HOSPITAL, email="h@example.test")
    assert client.get(URL, headers=orphan).status_code == 403
    assert client.put(URL, json=VALID, headers=orphan).status_code == 403


def test_deactivated_hospital_loses_access(client, north):
    user = db.session.query(User).one()
    user.is_active = False
    db.session.commit()
    assert client.get(URL, headers=north).status_code == 401
    assert client.put(URL, json=VALID, headers=north).status_code == 401
