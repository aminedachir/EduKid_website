"""A hospital lists, searches, views and switches its own children only."""
import pytest

from app.extensions import db
from app.models import ChildProfile, Hospital, Role, User

API = "/api/v1"
URL = f"{API}/hospital/children"
PASSWORD = "a-long-test-password"


def user(role, name=None, **identity):
    record = User(full_name=name or role.value, role=role, **identity)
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
    hospitals = {n: Hospital(user=user(Role.HOSPITAL, email=f"{n}@example.test"),
                             institution_name=n) for n in ("north", "south")}
    db.session.add_all(hospitals.values())
    children = {}
    for owner, name, username, grade, active in [
            ("north", "Inès Amrani", "ines", 1, True), ("north", "Yacine Brahimi", "yacine", 3, False),
            ("north", "Lina Cherif", "lina.c", 3, True), ("south", "Inès Sud", "ines.sud", 3, True)]:
        record = ChildProfile(user=user(Role.CHILD, name, username=username, is_active=active),
                              hospital=hospitals[owner], school_grade=grade)
        db.session.add(record)
        db.session.flush()
        children[username] = record.id
    db.session.commit()
    return {"ids": children, "south_id": hospitals["south"].id,
            "north": auth(client, email="north@example.test")}


def usernames(client, world, **query):
    response = client.get(URL, query_string=query or None, headers=world["north"])
    assert response.status_code == 200, response.json
    assert "password" not in response.get_data(as_text=True)
    return [item["user"]["username"] for item in response.json["items"]]


def test_list_search_and_filters_stay_inside_the_hospital(client, world):
    assert usernames(client, world) == ["ines", "yacine", "lina.c"]
    assert usernames(client, world, q="INES") == ["ines"]  # not ines.sud
    assert usernames(client, world, q="brahimi") == ["yacine"]
    assert usernames(client, world, grade=3) == ["yacine", "lina.c"]
    assert usernames(client, world, status="inactive") == ["yacine"]
    assert usernames(client, world, status="active", grade=3, q="lin") == ["lina.c"]
    assert usernames(client, world, hospital_id=world["south_id"]) == ["ines", "yacine", "lina.c"]


def test_pagination(client, world):
    page = client.get(URL, query_string={"per_page": 2, "page": 2}, headers=world["north"]).json
    assert (page["total"], [i["user"]["username"] for i in page["items"]]) == (3, ["lina.c"])


@pytest.mark.parametrize("query", [
    {"grade": 0}, {"grade": 6}, {"grade": "x"}, {"status": "all"}, {"q": "a" * 201},
    {"page": 0}, {"per_page": 101}])
def test_invalid_query_is_refused(client, world, query):
    response = client.get(URL, query_string=query, headers=world["north"])
    assert (response.status_code, response.json["error"]) == (400, "invalid_request")


def test_details_and_status(client, world):
    url = f"{URL}/{world['ids']['ines']}"
    assert client.get(url, headers=world["north"]).json["user"]["username"] == "ines"
    off = client.patch(f"{url}/status", json={"is_active": False}, headers=world["north"])
    assert off.status_code == 200 and off.json["user"]["is_active"] is False
    login = client.post(f"{API}/auth/login", json={"username": "ines", "password": PASSWORD})
    assert login.status_code == 401
    client.patch(f"{url}/status", json={"is_active": True}, headers=world["north"])
    assert auth(client, username="ines")
    bad = client.patch(f"{url}/status", json={"is_active": "yes"}, headers=world["north"])
    assert bad.status_code == 400


def test_another_hospitals_child_looks_missing(client, world):
    other = f"{URL}/{world['ids']['ines.sud']}"
    missing = client.get(f"{URL}/999999", headers=world["north"])
    seen = client.get(other, headers=world["north"])
    assert (seen.status_code, seen.json) == (404, missing.json)
    assert client.patch(f"{other}/status", json={"is_active": False},
                        headers=world["north"]).status_code == 404
    assert db.session.get(ChildProfile, world["ids"]["ines.sud"]).user.is_active


def test_other_roles_anonymous_and_deletion_are_refused(client, world):
    db.session.add_all([user(Role.ADMIN, email="a@example.test"),
                        user(Role.TEACHER, email="t@example.test")])
    db.session.commit()
    target = f"{URL}/{world['ids']['ines']}"
    for identity in ({"email": "a@example.test"}, {"email": "t@example.test"},
                     {"username": "ines"}):
        headers = auth(client, **identity)
        assert client.get(URL, headers=headers).status_code == 403
        assert client.get(target, headers=headers).status_code == 403
        assert client.patch(f"{target}/status", json={"is_active": False},
                            headers=headers).status_code == 403
    assert client.get(URL).status_code == 401
    assert client.delete(target, headers=world["north"]).status_code == 405
