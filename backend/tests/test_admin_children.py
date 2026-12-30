"""Admin oversight of children: global list, filters, details, status and access."""
import pytest

from app.extensions import db
from app.models import Role, User

API = "/api/v1"
URL = f"{API}/admin/children"
PASSWORD = "a-long-test-password"


def auth(client, **identity):
    response = client.post(f"{API}/auth/login", json={**identity, "password": PASSWORD})
    return {"Authorization": f"Bearer {response.json['access_token']}"}


def account(role, email):
    user = User(full_name=role.value, email=email, role=role)
    user.set_password(PASSWORD)
    db.session.add(user)
    db.session.commit()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def admin(client):
    account(Role.ADMIN, "admin@example.test")
    return auth(client, email="admin@example.test")


@pytest.fixture
def world(client, admin):
    """Two hospitals, three children; the second child is inactive."""
    hospitals, headers = [], []
    for name in ("north", "south"):
        response = client.post(f"{API}/admin/hospitals", headers=admin, json={
            "full_name": name, "email": f"{name}@example.test", "institution_name": f"CHU {name}",
            "temporary_password": PASSWORD})
        hospitals.append(response.json["id"])
        headers.append(auth(client, email=f"{name}@example.test"))
    kids = []
    for hospital, full_name, username, grade in [
            (0, "Inès Amrani", "ines", 1), (0, "Yacine Brahimi", "yacine", 3),
            (1, "Lina Cherif", "lina.c", 3)]:
        response = client.post(f"{API}/hospital/children", headers=headers[hospital], json={
            "full_name": full_name, "username": username, "school_grade": grade,
            "school_cycle": "PRIMAIRE", "guardian_consent": True,
            "temporary_password": PASSWORD})
        assert response.status_code == 201, response.json
        kids.append(response.json["id"])
    client.patch(f"{URL}/{kids[1]}/status", json={"is_active": False}, headers=admin)
    return {"hospitals": hospitals, "headers": headers, "kids": kids}


def usernames(client, admin, **query):
    response = client.get(URL, query_string=query, headers=admin)
    assert response.status_code == 200, response.json
    return [item["user"]["username"] for item in response.json["items"]]


def test_global_list_with_hospital_and_no_secrets(client, admin, world):
    response = client.get(URL, headers=admin)
    assert response.json["total"] == 3
    assert [i["hospital"]["institution_name"] for i in response.json["items"]] == [
        "CHU north", "CHU north", "CHU south"]
    assert "password" not in response.get_data(as_text=True)


def test_search_and_each_filter(client, admin, world):
    north, south = world["hospitals"]
    assert usernames(client, admin, q="ines") == ["ines"]
    assert usernames(client, admin, q="LINA.") == ["lina.c"]
    assert usernames(client, admin, q="brahimi") == ["yacine"]
    assert usernames(client, admin, hospital_id=north) == ["ines", "yacine"]
    assert usernames(client, admin, hospital_id=south) == ["lina.c"]
    assert usernames(client, admin, hospital_id=999999) == []
    assert usernames(client, admin, grade=3) == ["yacine", "lina.c"]
    assert usernames(client, admin, status="active") == ["ines", "lina.c"]
    assert usernames(client, admin, status="inactive") == ["yacine"]


def test_filters_combine_and_paginate(client, admin, world):
    north = world["hospitals"][0]
    everything = {"hospital_id": north, "grade": 3, "status": "inactive", "q": "yac"}
    assert usernames(client, admin, **everything) == ["yacine"]
    assert usernames(client, admin, **{**everything, "status": "active"}) == []
    page = client.get(URL, query_string={"grade": 3, "per_page": 1, "page": 2}, headers=admin).json
    assert (page["total"], [i["user"]["username"] for i in page["items"]]) == (2, ["lina.c"])


@pytest.mark.parametrize("query", [
    {"grade": 0}, {"grade": 6}, {"grade": "x"}, {"grade": ""}, {"hospital_id": 0},
    {"hospital_id": "-1"}, {"hospital_id": "9999999999"}, {"status": "all"}])
def test_invalid_filter_is_refused(client, admin, query):
    response = client.get(URL, query_string=query, headers=admin)
    assert (response.status_code, response.json["error"]) == (400, "invalid_request")


def test_details_and_status(client, admin, world):
    url = f"{URL}/{world['kids'][0]}"
    details = client.get(url, headers=admin).json
    assert details["hospital"] == {"id": world["hospitals"][0], "institution_name": "CHU north"}
    off = client.patch(f"{url}/status", json={"is_active": False}, headers=admin)
    assert off.json["user"]["is_active"] is False and off.json["hospital"] == details["hospital"]
    refused = client.post(f"{API}/auth/login", json={"username": "ines", "password": PASSWORD})
    assert refused.status_code == 401
    client.patch(f"{url}/status", json={"is_active": True}, headers=admin)
    assert auth(client, username="ines")


def test_admin_cannot_create_or_move_children(client, admin, world):
    body = {"full_name": "X", "username": "xavier", "school_grade": 1,
            "school_cycle": "PRIMAIRE",
            "temporary_password": PASSWORD}
    assert client.post(URL, json=body, headers=admin).status_code == 405
    assert client.post(f"{API}/hospital/children", json=body, headers=admin).status_code == 403
    move = client.put(f"{URL}/{world['kids'][0]}", headers=admin, json={
        "full_name": "X", "username": "ines", "school_grade": 1,
        "school_cycle": "PRIMAIRE",
        "hospital_id": world["hospitals"][1]})
    assert move.status_code == 400
    assert client.delete(f"{URL}/{world['kids'][0]}", headers=admin).status_code == 405


def test_only_admin_and_hospital_scope_unchanged(client, admin, world):
    account(Role.TEACHER, "t@example.test")
    others = [world["headers"][0], auth(client, email="t@example.test"),
              auth(client, username="ines")]
    target = f"{URL}/{world['kids'][2]}"
    for headers in others:
        assert client.get(URL, headers=headers).status_code == 403
        assert client.get(target, headers=headers).status_code == 403
        assert client.patch(f"{target}/status", json={"is_active": False},
                            headers=headers).status_code == 403
    assert client.get(URL).status_code == 401
    mine = client.get(f"{API}/hospital/children", query_string={
        "hospital_id": world["hospitals"][1]}, headers=world["headers"][0]).json
    assert mine["total"] == 2 and all("hospital" not in item for item in mine["items"])
