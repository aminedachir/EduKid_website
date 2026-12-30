"""The signed-in hospital can read its own name, and nobody else can use the route."""
import pytest

from app.extensions import db
from app.models import Hospital, Role, User

API = "/api/v1"
URL = f"{API}/hospital/profile"
PASSWORD = "a-long-test-password"


def account(client, role, institution=None, **identity):
    user = User(full_name=role.value, role=role, **identity)
    user.set_password(PASSWORD)
    db.session.add(Hospital(user=user, institution_name=institution) if institution else user)
    db.session.commit()
    response = client.post(f"{API}/auth/login", json={**identity, "password": PASSWORD})
    return {"Authorization": f"Bearer {response.json['access_token']}"}


@pytest.fixture
def client(app):
    return app.test_client()


def test_each_hospital_reads_only_itself(client):
    north = account(client, Role.HOSPITAL, "CHU Nord", email="n@example.test")
    south = account(client, Role.HOSPITAL, "CHU Sud", email="s@example.test")
    first = client.get(URL, headers=north)
    assert set(first.json) == {"id", "institution_name"}
    assert first.json["institution_name"] == "CHU Nord"
    other = client.get(URL, query_string={"hospital_id": first.json["id"]}, headers=south)
    assert other.json["institution_name"] == "CHU Sud"


def test_account_without_hospital_record_is_refused(client):
    headers = account(client, Role.HOSPITAL, email="h@example.test")
    assert client.get(URL, headers=headers).status_code == 403


@pytest.mark.parametrize("role", [Role.ADMIN, Role.TEACHER, Role.CHILD])
def test_other_roles_are_refused(client, role):
    identity = {"username": "kid"} if role is Role.CHILD else {"email": "x@example.test"}
    assert client.get(URL, headers=account(client, role, **identity)).status_code == 403


def test_anonymous_and_writes_are_refused(client):
    assert client.get(URL).status_code == 401
    headers = account(client, Role.HOSPITAL, "CHU", email="h@example.test")
    assert client.put(URL, json={"institution_name": "X"}, headers=headers).status_code == 405
