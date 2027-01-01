"""Teacher management: search, status filter, pagination, validation and access."""
import pytest

from app.extensions import db
from app.models import Hospital, Role, User

API = "/api/v1"
URL = f"{API}/admin/teachers"
PASSWORD = "a-long-test-password"
HOSPITAL = 1


def login(client, email):
    return client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})


def auth(client, email):
    return {"Authorization": f"Bearer {login(client, email).json['access_token']}"}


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
    # Every teacher needs a hospital; the database is new, so its id is HOSPITAL.
    owner = User(full_name="H", email="chu@example.test", role=Role.HOSPITAL)
    owner.set_password(PASSWORD)
    db.session.add(Hospital(id=HOSPITAL, user=owner, institution_name="CHU"))
    db.session.commit()
    return auth(client, "admin@example.test")


def payload(name, email, specialization=None):
    return {"full_name": name, "email": email, "specialization": specialization,
            "temporary_password": PASSWORD, "hospital_id": HOSPITAL,
            "teaching_cycle": "PRIMAIRE", "teacher_category": "GENERAL"}


def create(client, admin, name, email):
    response = client.post(URL, json=payload(name, email), headers=admin)
    assert response.status_code == 201, response.json
    return response.json


def names(client, admin, query):
    response = client.get(URL, query_string=query, headers=admin)
    assert response.status_code == 200, response.json
    return [item["user"]["full_name"] for item in response.json["items"]]


@pytest.fixture
def three(client, admin):
    records = [create(client, admin, "Élodie Benali", "elodie@school.test"),
               create(client, admin, "Karim Haddad", "karim@school.test"),
               create(client, admin, "Sara Mansouri", "sara@other.test")]
    client.patch(f"{URL}/{records[1]['id']}/status", json={"is_active": False}, headers=admin)
    return records


@pytest.mark.parametrize("term, expected", [
    ("elodie", ["Élodie Benali"]), ("ÉLODIE", ["Élodie Benali"]), ("hadd", ["Karim Haddad"]),
    ("@SCHOOL.test", ["Élodie Benali", "Karim Haddad"]), ("nobody", []), ("%", []),
    ("   ", ["Élodie Benali", "Karim Haddad", "Sara Mansouri"])])
def test_search_by_name_or_email(client, admin, three, term, expected):
    assert names(client, admin, {"q": term}) == expected


def test_status_filter_and_combination(client, admin, three):
    assert names(client, admin, {"status": "active"}) == ["Élodie Benali", "Sara Mansouri"]
    assert names(client, admin, {"status": "inactive"}) == ["Karim Haddad"]
    assert names(client, admin, {"status": "active", "q": "school"}) == ["Élodie Benali"]


def test_pagination_follows_the_filters(client, admin, three):
    page = client.get(URL, query_string={"status": "active", "per_page": 1, "page": 2},
                      headers=admin).json
    assert (page["total"], page["page"], page["per_page"]) == (2, 2, 1)
    assert [i["user"]["full_name"] for i in page["items"]] == ["Sara Mansouri"]
    assert names(client, admin, {"page": 9}) == []


@pytest.mark.parametrize("query", [
    {"status": "yes"}, {"status": ""}, {"q": "a" * 201}, {"page": 0}, {"per_page": 101},
    {"page": "x"}])
def test_invalid_query_is_refused(client, admin, query):
    response = client.get(URL, query_string=query, headers=admin)
    assert (response.status_code, response.json["error"]) == (400, "invalid_request")


@pytest.mark.parametrize("change", [
    {"full_name": " "}, {"email": "bad"}, {"temporary_password": "short"},
    {"specialization": "a" * 151}, {"hospital_id": 999}, {"role": "ADMIN"}])
def test_invalid_creation_stores_nothing(client, admin, change):
    body = {**payload("Name", "n@school.test"), **change}
    assert client.post(URL, json=body, headers=admin).status_code == 400
    assert db.session.query(User).count() == 2  # the admin and the hospital


def test_missing_teacher_and_taken_email(client, admin, three):
    missing = client.get(f"{URL}/999999", headers=admin)
    assert (missing.status_code, missing.json["error"]) == (404, "not_found")
    taken = client.put(f"{URL}/{three[0]['id']}", headers=admin,
                       json={"full_name": "X", "email": "KARIM@school.test",
                             "hospital_id": HOSPITAL,
                             "teaching_cycle": "PRIMAIRE", "teacher_category": "GENERAL"})
    assert (taken.status_code, taken.json["error"]) == (409, "email_taken")


@pytest.mark.parametrize("role", [Role.HOSPITAL, Role.TEACHER])
def test_only_admin_has_access(client, app, role):
    account(role, "other@example.test")
    headers = auth(client, "other@example.test")
    body = payload("Name", "n@school.test")
    for method, url in [("get", URL), ("post", URL), ("get", f"{URL}/1"), ("put", f"{URL}/1"),
                        ("patch", f"{URL}/1/status")]:
        assert getattr(client, method)(url, json=body, headers=headers).status_code == 403
        assert getattr(client, method)(url, json=body).status_code == 401
