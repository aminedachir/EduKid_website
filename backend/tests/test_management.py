import pytest

from app.extensions import db
from app.models import Role, User

PASSWORD = "test-only-password"
API = "/api/v1"


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, identifier, password=PASSWORD):
    field = "email" if "@" in identifier else "username"
    return client.post(f"{API}/auth/login", json={field: identifier, "password": password})


def auth(client, email):
    return {"Authorization": f"Bearer {login(client, email).json['access_token']}"}


@pytest.fixture
def admin(client):
    user = User(full_name="Admin", email="admin@example.test", role=Role.ADMIN)
    user.set_password(PASSWORD)
    db.session.add(user)
    db.session.commit()
    return auth(client, user.email)


def body(name, **extra):
    return {"full_name": name, "email": f"{name}@example.test",
            "temporary_password": PASSWORD, **extra}


def child_body(name, **extra):
    return {"full_name": name, "username": name, "temporary_password": PASSWORD,
            "school_cycle": "PRIMAIRE", "guardian_consent": True, **extra}


def create(client, headers, path, data):
    response = client.post(f"{API}{path}", json=data, headers=headers)
    assert response.status_code == 201, response.json
    assert "password" not in response.get_data(as_text=True)
    return response.json


def hospital(client, admin, name):
    record = create(client, admin, "/admin/hospitals", body(name, institution_name=name))
    return record, auth(client, record["user"]["email"])


def child(client, headers, name, grade=2):
    return create(client, headers, "/hospital/children", child_body(name, school_grade=grade))


TEACHING = {"teaching_cycle": "PRIMAIRE", "teacher_category": "GENERAL"}


def teacher_body(client, admin, name, **extra):
    """A teacher needs a hospital: create one for this teacher."""
    record, _ = hospital(client, admin, f"{name}-chu")
    return body(name, hospital_id=record["id"], **{**TEACHING, **extra})


def assert_error(response, status, code):
    assert (response.status_code, response.json["error"]) == (status, code), response.json


@pytest.mark.parametrize("kind, fields, role", [
    ("hospitals", {"institution_name": "CHU", "address": "Alger", "phone": "021"}, "HOSPITAL"),
    ("teachers", {"specialization": "French"}, "TEACHER")])
def test_admin_manages_hospitals_and_teachers(client, admin, kind, fields, role):
    if kind == "teachers":
        fields = {**fields, **TEACHING, "hospital_id": hospital(client, admin, "chu")[0]["id"]}
    record = create(client, admin, f"/admin/{kind}", body("one", **fields))
    assert record["user"]["role"] == role and record["user"]["is_active"]
    stored = db.session.get(User, record["user"]["id"])
    assert stored.password_hash != PASSWORD and stored.check_password(PASSWORD)

    url = f"{API}/admin/{kind}/{record['id']}"
    listing = client.get(f"{API}/admin/{kind}", headers=admin)
    assert listing.json["total"] == 1 and listing.json["items"] == [record]
    assert client.get(url, headers=admin).json == record

    changed = {"full_name": "Renamed", "email": "NEW@example.test", **fields}
    updated = client.put(url, json=changed, headers=admin)
    assert updated.json["user"]["email"] == "new@example.test"
    assert updated.json["user"]["full_name"] == "Renamed"

    token = auth(client, "new@example.test")
    off = client.patch(f"{url}/status", json={"is_active": False}, headers=admin)
    assert off.json["user"]["is_active"] is False
    assert_error(client.get(f"{API}/auth/me", headers=token), 401, "account_unavailable")
    assert login(client, "new@example.test").status_code == 401
    client.patch(f"{url}/status", json={"is_active": True}, headers=admin)
    assert login(client, "new@example.test").status_code == 200
    for response in (listing, updated, off):
        assert "password" not in response.get_data(as_text=True)


def test_admin_users_and_own_account(client, admin):
    hospital(client, admin, "h1")
    listing = client.get(f"{API}/admin/users?role=HOSPITAL", headers=admin).json
    assert listing["total"] == 1
    user_id = listing["items"][0]["id"]
    assert client.get(f"{API}/admin/users/{user_id}", headers=admin).status_code == 200
    off = client.patch(f"{API}/admin/users/{user_id}/status", json={"is_active": False}, headers=admin)
    assert off.json["is_active"] is False and "password" not in off.get_data(as_text=True)
    me = client.get(f"{API}/auth/me", headers=admin).json["id"]
    assert_error(client.patch(f"{API}/admin/users/{me}/status", json={"is_active": False},
                              headers=admin), 409, "own_account")


def test_hospital_manages_its_children(client, admin):
    record, headers = hospital(client, admin, "h1")
    kid = child(client, headers, "kid")
    assert kid["user"]["username"] == "kid" and kid["user"]["email"] is None
    assert kid["hospital_id"] == record["id"] and kid["user"]["role"] == "CHILD"
    url = f"{API}/hospital/children/{kid['id']}"
    assert client.get(url, headers=headers).json == kid
    updated = client.put(url, headers=headers, json={
        "full_name": "Kid", "username": "kid", "school_cycle": "PRIMAIRE", "school_grade": 3,
        "date_of_birth": "2018-05-04"})
    assert (updated.json["school_grade"], updated.json["date_of_birth"]) == (3, "2018-05-04")
    off = client.patch(f"{url}/status", json={"is_active": False}, headers=headers)
    assert off.json["user"]["is_active"] is False
    assert login(client, "kid").status_code == 401
    # The admin can view and update children too.
    assert client.get(f"{API}/admin/children/{kid['id']}", headers=admin).status_code == 200


def test_hospitals_are_isolated(client, admin):
    _, first = hospital(client, admin, "h1")
    _, second = hospital(client, admin, "h2")
    mine, theirs = child(client, first, "mine"), child(client, second, "theirs")
    listing = client.get(f"{API}/hospital/children", headers=first).json
    assert [c["id"] for c in listing["items"]] == [mine["id"]] and listing["total"] == 1

    url = f"{API}/hospital/children/{theirs['id']}"
    change = {"full_name": "Stolen", "username": "stolen", "school_cycle": "PRIMAIRE",
              "school_grade": 1}
    for response in (client.get(url, headers=first),
                     client.put(url, json=change, headers=first),
                     client.patch(f"{url}/status", json={"is_active": False}, headers=first)):
        assert_error(response, 404, "not_found")
    assert client.get(url, headers=second).json == theirs


@pytest.mark.parametrize("extra", [{"role": "ADMIN"}, {"role": "TEACHER"}, {"hospital_id": 1},
                                   {"is_active": False}, {"password_hash": "x"}])
def test_forbidden_fields_create_nothing(client, admin, extra):
    _, headers = hospital(client, admin, "h1")
    before = db.session.query(User).count()
    response = client.post(f"{API}/hospital/children", headers=headers,
                           json=child_body("kid", school_grade=1, **extra))
    assert_error(response, 400, "invalid_request")
    assert db.session.query(User).count() == before


@pytest.mark.parametrize("change", [
    {"full_name": "  "}, {"full_name": 5}, {"email": "kid@example.test"}, {"username": None},
    {"temporary_password": "short"}, {"temporary_password": None}, {"school_grade": 6},
    {"school_grade": "2"}, {"date_of_birth": "2999-01-01"}, {"date_of_birth": "04/05/2018"},
    {"full_name": "a\u0000b"}, {"full_name": "x" * 151}])
def test_invalid_input(client, admin, change):
    _, headers = hospital(client, admin, "h1")
    data = {**child_body("kid", school_grade=1), **change}
    assert_error(client.post(f"{API}/hospital/children", json=data, headers=headers),
                 400, "invalid_request")


def test_bad_requests(client, admin):
    assert_error(client.post(f"{API}/admin/teachers", data="x", headers=admin), 400, "invalid_request")
    assert_error(client.get(f"{API}/admin/users?per_page=1000", headers=admin), 400, "invalid_request")
    assert_error(client.get(f"{API}/admin/hospitals/999", headers=admin), 404, "not_found")
    assert client.get(f"{API}/admin/hospitals/99999999999999999999", headers=admin).status_code == 404


def test_duplicate_emails(client, admin):
    record, headers = hospital(client, admin, "h1")
    create(client, admin, "/admin/teachers", teacher_body(client, admin, "kid"))
    duplicate = body("x", email=" KID@example.test ", hospital_id=record["id"], **TEACHING)
    assert_error(client.post(f"{API}/admin/teachers", json=duplicate, headers=admin),
                 409, "email_taken")
    change = {"full_name": "H", "email": "kid@example.test", "institution_name": "H"}
    assert_error(client.put(f"{API}/admin/hospitals/{record['id']}", json=change, headers=admin),
                 409, "email_taken")


def test_permissions(app, client, admin):
    _, hospital_headers = hospital(client, admin, "h1")
    create(client, admin, "/admin/teachers", teacher_body(client, admin, "teacher"))
    child(client, hospital_headers, "kid")
    users = {"HOSPITAL": hospital_headers,
             "TEACHER": auth(client, "teacher@example.test"),
             "CHILD": auth(client, "kid")}
    routes = [(m, r.rule.replace(f"<int(max=2147483647):record_id>", "1")
               .replace("<int(max=2147483647):resource_id>", "1"))
              for r in app.url_map.iter_rules() for m in r.methods - {"HEAD", "OPTIONS"}
              if r.rule.startswith((f"{API}/admin", f"{API}/hospital"))]
    assert len(routes) >= 20
    for method, path in routes:
        assert_error(client.open(path, method=method), 401, "token_missing")
        for role, headers in users.items():
            if not (role == "HOSPITAL" and "/hospital/" in path):
                assert_error(client.open(path, method=method, headers=headers, json={}),
                             403, "forbidden")
        if "/hospital/" in path:
            assert_error(client.open(path, method=method, headers=admin, json={}), 403, "forbidden")


def test_inactive_hospital_is_blocked(client, admin):
    record, headers = hospital(client, admin, "h1")
    client.patch(f"{API}/admin/hospitals/{record['id']}/status", json={"is_active": False},
                 headers=admin)
    assert_error(client.get(f"{API}/hospital/children", headers=headers), 401, "account_unavailable")
