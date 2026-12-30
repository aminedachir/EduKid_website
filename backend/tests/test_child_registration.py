"""A hospital registers children for itself, at any of the twelve levels."""
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import ChildProfile, Hospital, Role, User

API = "/api/v1"
URL = f"{API}/hospital/children"
PASSWORD = "a-long-test-password"
LEVELS = [("PRIMAIRE", g) for g in range(1, 6)] + [("CEM", g) for g in range(1, 5)] + [
    ("LYCEE", g) for g in range(1, 4)]


def account(role, **identity):
    record = User(full_name=role.value, role=role, **identity)
    record.set_password(PASSWORD)
    return record


def login(client, **identity):
    return client.post(f"{API}/auth/login", json={**identity, "password": PASSWORD})


def auth(client, **identity):
    return {"Authorization": f"Bearer {login(client, **identity).json['access_token']}"}


def body(**change):
    return {"full_name": "Amel Test", "username": "amel", "temporary_password": PASSWORD,
            "school_cycle": "CEM", "school_grade": 2, "guardian_consent": True, **change}


def children():
    return db.session.scalar(select(func.count()).select_from(ChildProfile))


@pytest.fixture
def world(app):
    client = app.test_client()
    hospitals = {n: Hospital(user=account(Role.HOSPITAL, email=f"{n}@example.test"),
                             institution_name=n) for n in ("north", "south")}
    db.session.add_all([*hospitals.values(), account(Role.ADMIN, email="a@example.test"),
                        account(Role.TEACHER, email="t@example.test")])
    db.session.commit()
    ids = {name: h.id for name, h in hospitals.items()}
    return client, auth(client, email="north@example.test"), ids


@pytest.mark.parametrize("cycle,grade", LEVELS)
def test_every_level_can_be_registered(world, cycle, grade):
    client, north, ids = world
    response = client.post(URL, json=body(school_cycle=cycle, school_grade=grade), headers=north)
    assert response.status_code == 201, response.json
    made = response.json
    assert (made["school_cycle"], made["school_grade"], made["hospital_id"]) == (
        cycle, grade, ids["north"])
    assert made["user"]["role"] == "CHILD" and made["guardian_consent_at"]
    assert PASSWORD not in response.get_data(as_text=True)
    record = db.session.get(ChildProfile, made["id"])
    assert record.guardian_consent_at is not None
    assert record.user.password_hash != PASSWORD and record.user.check_password(PASSWORD)
    assert login(client, username="amel").status_code == 200
    listed = client.get(URL, query_string={"cycle": cycle, "grade": grade}, headers=north).json
    assert listed["total"] == 1


@pytest.mark.parametrize("change", [
    {"school_cycle": "PRIMAIRE", "school_grade": 6}, {"school_cycle": "CEM", "school_grade": 5},
    {"school_cycle": "LYCEE", "school_grade": 4}, {"school_grade": 0},
    {"school_cycle": "UNIVERSITE"}, {"school_cycle": "cem"}, {"school_cycle": None},
    {"school_cycle": ["CEM"]}, {"guardian_consent": False}, {"guardian_consent": None},
    {"guardian_consent": "true"}, {"guardian_consent": 1},
])
def test_invalid_level_or_consent_is_refused(world, change):
    client, north, _ = world
    response = client.post(URL, json=body(**change), headers=north)
    assert (response.status_code, response.json["error"]) == (400, "invalid_request")
    assert children() == 0


@pytest.mark.parametrize("field", ["school_cycle", "guardian_consent"])
def test_required_fields(world, field):
    client, north, _ = world
    data = body()
    del data[field]
    assert client.post(URL, json=data, headers=north).status_code == 400


@pytest.mark.parametrize("extra", [
    {"hospital_id": 2}, {"role": "ADMIN"}, {"email": "x@example.test"}, {"is_active": False},
    {"guardian_consent_at": "2000-01-01"}, {"medical_notes": "x"},
])
def test_client_cannot_choose_hospital_role_or_add_fields(world, extra):
    client, north, _ = world
    response = client.post(URL, json=body(**extra), headers=north)
    assert response.status_code == 400 and children() == 0


def test_hospital_cannot_register_for_another(world):
    client, north, ids = world
    client.post(f"{URL}?hospital_id={ids['south']}", json=body(), headers=north)
    assert [c.hospital_id for c in db.session.scalars(select(ChildProfile))] == [ids["north"]]
    south = auth(client, email="south@example.test")
    assert client.get(URL, headers=south).json["total"] == 0


def test_duplicate_username_across_hospitals_and_case(world):
    client, north, _ = world
    assert client.post(URL, json=body(), headers=north).status_code == 201
    south = auth(client, email="south@example.test")
    again = client.post(URL, json=body(username="AMEL"), headers=south)
    assert (again.status_code, again.json["error"]) == (409, "username_taken")
    assert children() == 1


def test_only_hospitals_can_register(world):
    client, north, _ = world
    client.post(URL, json=body(), headers=north)
    for identity in ({"email": "a@example.test"}, {"email": "t@example.test"},
                     {"username": "amel"}):
        response = client.post(URL, json=body(username="other"), headers=auth(client, **identity))
        assert response.status_code == 403
    assert client.post(URL, json=body(username="other")).status_code == 401
    for path in ("/admin/hospitals", "/admin/teachers", "/admin/children"):
        assert client.post(f"{API}{path}", json=body(), headers=north).status_code in (403, 405)
    assert children() == 1


def test_edit_validates_level_and_keeps_consent(world):
    client, north, _ = world
    made = client.post(URL, json=body(), headers=north).json
    url = f"{URL}/{made['id']}"
    change = {"full_name": "Amel", "username": "amel", "school_cycle": "LYCEE", "school_grade": 4}
    assert client.put(url, json=change, headers=north).status_code == 400
    saved = client.put(url, json={**change, "school_grade": 3}, headers=north)
    assert saved.status_code == 200
    assert saved.json["guardian_consent_at"] == made["guardian_consent_at"]


def test_database_refuses_an_impossible_level(world):
    client, north, _ = world
    client.post(URL, json=body(), headers=north)
    with pytest.raises(IntegrityError):
        db.session.execute(text("UPDATE child_profiles SET school_grade = 5"))
    db.session.rollback()


def test_admin_sees_cycle_and_statistics(world):
    client, north, _ = world
    client.post(URL, json=body(), headers=north)
    client.post(URL, json=body(username="sami", school_cycle="PRIMAIRE"), headers=north)
    admin = auth(client, email="a@example.test")
    found = client.get(f"{API}/admin/children?cycle=CEM&grade=2", headers=admin).json
    assert [c["user"]["username"] for c in found["items"]] == ["amel"]
    assert client.get(f"{API}/admin/children?cycle=CEM&grade=5", headers=admin).status_code == 400
    for url, headers in ((f"{API}/admin/statistics", admin), (f"{API}/hospital/statistics", north)):
        rows = client.get(url, headers=headers).json["children_by_grade"]
        counted = {(r["school_cycle"], r["grade"]): r["children"] for r in rows if r["children"]}
        assert len(rows) == 12 and counted == {("CEM", 2): 1, ("PRIMAIRE", 2): 1}
