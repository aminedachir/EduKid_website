"""Global user management: list, search, filters, details, status and access."""
import pytest
from sqlalchemy import event

from app.extensions import db
from app.models import ChildProfile, Hospital, Role, TeacherProfile, User

API = "/api/v1"
URL = f"{API}/admin/users"
PASSWORD = "a-long-test-password"
KEYS = {"id", "full_name", "email", "username", "role", "is_active", "created_at"}


def user(role, name, **identity):
    record = User(full_name=name, role=role, **identity)
    record.set_password(PASSWORD)
    return record


def auth(client, **identity):
    response = client.post(f"{API}/auth/login", json={**identity, "password": PASSWORD})
    return {"Authorization": f"Bearer {response.json['access_token']}"}


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def world(client):
    admin = user(Role.ADMIN, "Admin Root", email="admin@example.test")
    hospital = Hospital(user=user(Role.HOSPITAL, "Resp Nord", email="nord@example.test"),
                        institution_name="CHU Nord", phone="021")
    teacher = TeacherProfile(user=user(Role.TEACHER, "Élodie Prof", email="prof@school.test"),
                             specialization="Français")
    child = ChildProfile(user=user(Role.CHILD, "Yacine Enfant", username="yaya.b"),
                         hospital=hospital, school_grade=3)
    for record in (admin, hospital, teacher, child):
        db.session.add(record)
        db.session.flush()  # ids follow this order
    db.session.commit()
    ids = {"admin": admin.id, "hospital": hospital.user_id, "teacher": teacher.user_id,
           "child": child.user_id, "hospital_record": hospital.id}
    return {**ids, "headers": auth(client, email="admin@example.test")}


def get(client, world, path="", **query):
    response = client.get(f"{URL}{path}", query_string=query or None, headers=world["headers"])
    assert response.status_code == 200, response.json
    text = response.get_data(as_text=True).lower()
    assert not any(secret in text for secret in ("password", "hash", "token", "scrypt", "pbkdf2"))
    return response.json


def names(client, world, **query):
    return [item["full_name"] for item in get(client, world, **query)["items"]]


def test_all_roles_are_listed_with_safe_fields(client, world):
    items = get(client, world)["items"]
    assert sorted(i["role"] for i in items) == ["ADMIN", "CHILD", "HOSPITAL", "TEACHER"]
    assert [i["id"] for i in items] == sorted(i["id"] for i in items)
    assert all(set(i) == KEYS for i in items)


@pytest.mark.parametrize("term, expected", [
    ("elodie", ["Élodie Prof"]), ("NORD@example", ["Resp Nord"]),
    ("yaya.", ["Yacine Enfant"]), ("nobody", []), ("none", [])])
def test_search(client, world, term, expected):
    assert names(client, world, q=term) == expected


def test_filters_combine_and_paginate(client, world):
    assert names(client, world, role="CHILD") == ["Yacine Enfant"]
    client.patch(f"{URL}/{world['teacher']}/status", json={"is_active": False},
                 headers=world["headers"])
    assert names(client, world, status="inactive") == ["Élodie Prof"]
    assert names(client, world, status="active", role="TEACHER") == []
    assert names(client, world, status="inactive", role="TEACHER", q="prof") == ["Élodie Prof"]
    page = get(client, world, status="active", per_page=2, page=2)
    assert (page["total"], len(page["items"])) == (3, 1)


@pytest.mark.parametrize("query", [
    {"role": "admin"}, {"role": ""}, {"status": "all"}, {"q": "a" * 201}, {"page": 0}])
def test_invalid_query_is_refused(client, world, query):
    response = client.get(URL, query_string=query or None, headers=world["headers"])
    assert (response.status_code, response.json["error"]) == (400, "invalid_request")


def test_details_for_every_role_in_one_query(client, world):
    profile = lambda who: get(client, world, f"/{world[who]}")["profile"]
    assert profile("admin") is None
    assert profile("hospital") == {"institution_name": "CHU Nord", "address": None, "phone": "021"}
    assert profile("teacher") == {"specialization": "Français"}
    assert profile("child") == {
        "school_cycle": "PRIMAIRE", "school_grade": 3, "date_of_birth": None,
        "hospital": {"id": world["hospital_record"], "institution_name": "CHU Nord"}}

    def queries(per_page):
        seen = []
        record = lambda *args: seen.append(args[2])
        event.listen(db.engine, "before_cursor_execute", record)
        db.session.expire_all()
        get(client, world, per_page=per_page)
        event.remove(db.engine, "before_cursor_execute", record)
        return len(seen)

    # The same number for one account as for four: no per-row queries.
    assert queries(1) == queries(4)


def test_status_keeps_children_of_a_hospital(client, world):
    url = f"{URL}/{world['hospital']}/status"
    off = client.patch(url, json={"is_active": False}, headers=world["headers"])
    assert off.status_code == 200 and off.json["is_active"] is False
    assert auth(client, username="yaya.b")
    assert client.patch(url, json={"is_active": True}, headers=world["headers"]).json["is_active"]
    own = client.patch(f"{URL}/{world['admin']}/status", json={"is_active": False},
                       headers=world["headers"])
    assert (own.status_code, own.json["error"]) == (409, "own_account")


def test_only_admin_and_no_creation(client, world):
    for identity in ({"email": "nord@example.test"}, {"email": "prof@school.test"},
                     {"username": "yaya.b"}):
        headers = auth(client, **identity)
        assert client.get(URL, headers=headers).status_code == 403
        assert client.get(f"{URL}/{world['admin']}", headers=headers).status_code == 403
        assert client.patch(f"{URL}/{world['admin']}/status", json={"is_active": False},
                            headers=headers).status_code == 403
    assert client.get(URL).status_code == 401
    assert client.post(URL, json={}, headers=world["headers"]).status_code == 405
    assert client.delete(f"{URL}/{world['child']}", headers=world["headers"]).status_code == 405
