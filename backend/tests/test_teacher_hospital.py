"""Each teacher belongs to one hospital, chosen by the administrator."""
import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Hospital, Role, TeacherProfile, User

API = "/api/v1"
ADMIN = f"{API}/admin/teachers"
OWN = f"{API}/hospital/teachers"
ME = f"{API}/teacher/profile"
PASSWORD = "a-long-test-password"


@pytest.fixture
def client(app):
    return app.test_client()


def account(role, email=None, **extra):
    user = User(full_name=role.value, role=role, email=email, **extra)
    user.set_password(PASSWORD)
    db.session.add(user)
    return user


def auth(client, **identity):
    response = client.post(f"{API}/auth/login", json={**identity, "password": PASSWORD})
    return {"Authorization": f"Bearer {response.json['access_token']}"}


def new_hospital(email, name, active=True):
    hospital = Hospital(user=account(Role.HOSPITAL, email, is_active=active),
                        institution_name=name)
    db.session.add(hospital)
    db.session.commit()
    return hospital.id


@pytest.fixture
def world(client):
    account(Role.ADMIN, "admin@example.test")
    north = new_hospital("north@example.test", "CHU Nord")
    south = new_hospital("south@example.test", "CHU Sud")
    closed = new_hospital("closed@example.test", "CHU Fermé", active=False)
    return {"north": north, "south": south, "closed": closed,
            "admin": auth(client, email="admin@example.test"),
            "as_north": auth(client, email="north@example.test"),
            "as_south": auth(client, email="south@example.test")}


def body(email, hospital_id, **extra):
    return {"full_name": "Prof", "email": email, "specialization": None,
            "hospital_id": hospital_id,
            "teaching_cycle": "PRIMAIRE", "teacher_category": "GENERAL", **extra}


def create(client, world, email, hospital="north"):
    response = client.post(ADMIN, headers=world["admin"],
                           json=body(email, world[hospital], temporary_password=PASSWORD))
    assert response.status_code == 201, response.json
    return response.json


def legacy_teacher(email="old@example.test"):
    teacher = TeacherProfile(user=account(Role.TEACHER, email))
    db.session.add(teacher)
    db.session.commit()
    return teacher.id


def stored(teacher_id):
    db.session.remove()
    return db.session.get(TeacherProfile, teacher_id).hospital_id


def test_admin_assigns_and_changes_the_hospital(client, world):
    record = create(client, world, "t@example.test")
    assert record["hospital_id"] == world["north"]
    assert record["hospital"] == {"id": world["north"], "institution_name": "CHU Nord",
                                  "is_active": True}
    url = f"{ADMIN}/{record['id']}"
    moved = client.put(url, headers=world["admin"], json=body("t@example.test", world["south"]))
    assert moved.status_code == 200 and moved.json["hospital"]["institution_name"] == "CHU Sud"
    assert stored(record["id"]) == world["south"]
    assert client.get(url, headers=world["admin"]).json == moved.json
    listed = client.get(ADMIN, headers=world["admin"]).json["items"]
    assert listed == [moved.json]


@pytest.mark.parametrize("value", [None, 0, -1, 999999, 2**31, "1", 1.0, True, [1], "closed"])
def test_invalid_hospital_is_refused(client, world, value):
    record = create(client, world, "t@example.test")
    value = world["closed"] if value == "closed" else value
    users = db.session.query(User).count()
    for response in (
            client.post(ADMIN, headers=world["admin"],
                        json=body("x@example.test", value, temporary_password=PASSWORD)),
            client.put(f"{ADMIN}/{record['id']}", headers=world["admin"],
                       json=body("t@example.test", value))):
        assert response.status_code == 400, response.json
        assert response.json["error"] in ("invalid_request", "invalid_hospital")
    assert db.session.query(User).count() == users
    assert stored(record["id"]) == world["north"]


def test_hospital_is_mandatory_and_cannot_be_removed(client, world):
    record = create(client, world, "t@example.test")
    change = {"full_name": "Prof", "email": "t@example.test"}
    assert client.put(f"{ADMIN}/{record['id']}", headers=world["admin"],
                      json=change).status_code == 400
    missing = client.post(ADMIN, headers=world["admin"],
                          json={**change, "email": "y@example.test",
                                "temporary_password": PASSWORD})
    assert missing.status_code == 400
    assert stored(record["id"]) == world["north"]


def test_current_hospital_may_be_kept_after_it_is_deactivated(client, world):
    record = create(client, world, "t@example.test")
    db.session.get(Hospital, world["north"]).user.is_active = False
    db.session.commit()
    kept = client.put(f"{ADMIN}/{record['id']}", headers=world["admin"],
                      json=body("t@example.test", world["north"], full_name="Renamed"))
    assert kept.status_code == 200 and kept.json["hospital"]["is_active"] is False
    mine = client.get(ME, headers=auth(client, email="t@example.test"))
    assert mine.json["hospital"]["is_active"] is False


def test_existing_teacher_stays_unassigned_until_the_admin_acts(client, world):
    teacher_id = legacy_teacher()
    headers = auth(client, email="old@example.test")
    assert client.get(ME, headers=headers).json["hospital"] is None
    record = client.get(f"{ADMIN}/{teacher_id}", headers=world["admin"]).json
    assert record["hospital_id"] is None and record["hospital"] is None
    for hospital in ("as_north", "as_south"):
        assert client.get(OWN, headers=world[hospital]).json["total"] == 0
    off = client.patch(f"{ADMIN}/{teacher_id}/status", json={"is_active": False},
                       headers=world["admin"])
    assert off.status_code == 200 and stored(teacher_id) is None
    assigned = client.put(f"{ADMIN}/{teacher_id}", headers=world["admin"],
                          json=body("old@example.test", world["south"]))
    assert assigned.status_code == 200 and stored(teacher_id) == world["south"]


def test_teacher_reads_own_profile_and_cannot_change_it(client, world):
    record = create(client, world, "t@example.test")
    headers = auth(client, email="t@example.test")
    response = client.get(ME, query_string={"hospital_id": world["south"]}, headers=headers)
    assert response.headers["Cache-Control"] == "no-store"
    assert set(response.json) == {"full_name", "email", "is_active", "created_at",
                                  "specialization", "hospital", "teaching_cycle",
                                  "teacher_category", "teaching_subject_id",
                                  "teaching_subject"}
    assert response.json["hospital"]["id"] == world["north"]

    change = body("t@example.test", world["south"], role="ADMIN")
    for method in (client.put, client.post, client.patch, client.delete):
        assert method(ME, json=change, headers=headers).status_code == 405
    for url in (f"{ADMIN}/{record['id']}", f"{API}/hospital/settings"):
        assert client.put(url, json=change, headers=headers).status_code == 403
    assert stored(record["id"]) == world["north"]


def test_teacher_cannot_reach_hospital_data(client, world):
    record = create(client, world, "t@example.test")
    headers = auth(client, email="t@example.test")
    for path in ("/hospital/profile", "/hospital/settings", "/hospital/children",
                 "/hospital/statistics", "/hospital/teachers",
                 f"/hospital/teachers/{record['id']}", "/admin/hospitals",
                 f"/admin/hospitals/{world['south']}", "/admin/children", "/admin/teachers"):
        assert client.get(f"{API}{path}", headers=headers).status_code == 403, path


def test_hospital_sees_only_its_own_teachers(client, world):
    mine = create(client, world, "north.prof@example.test", "north")
    theirs = create(client, world, "south.prof@example.test", "south")
    listed = client.get(OWN, query_string={"hospital_id": world["south"]},
                        headers=world["as_north"]).json
    assert listed["total"] == 1
    assert listed["items"] == [{"id": mine["id"], "full_name": "Prof",
                                "email": "north.prof@example.test",
                                "specialization": None, "is_active": True,
                                "teaching_cycle": "PRIMAIRE", "teacher_category": "GENERAL",
                                "teaching_subject_id": None, "teaching_subject": None}]
    assert client.get(OWN, query_string={"q": "south"}, headers=world["as_north"]).json["total"] == 0
    assert client.get(f"{OWN}/{mine['id']}", headers=world["as_north"]).status_code == 200
    assert client.get(f"{OWN}/{theirs['id']}", headers=world["as_north"]).status_code == 404
    for method in (client.post, client.put, client.patch, client.delete):
        assert method(f"{OWN}/{mine['id']}", json={}, headers=world["as_north"]).status_code == 405

    # A reassignment moves the visibility at once.
    client.put(f"{ADMIN}/{mine['id']}", headers=world["admin"],
               json=body("north.prof@example.test", world["south"]))
    assert client.get(f"{OWN}/{mine['id']}", headers=world["as_north"]).status_code == 404
    assert client.get(OWN, headers=world["as_south"]).json["total"] == 2


@pytest.mark.parametrize("role", [Role.ADMIN, Role.HOSPITAL, Role.CHILD])
def test_other_roles_cannot_use_the_teacher_api(client, role):
    identity = {"username": "kid"} if role is Role.CHILD else {"email": "x@example.test"}
    account(role, **identity)
    db.session.commit()
    assert client.get(ME, headers=auth(client, **identity)).status_code == 403
    assert client.get(ME).status_code == 401
    if role is not Role.HOSPITAL:
        assert client.get(OWN, headers=auth(client, **identity)).status_code == 403


def test_teacher_account_without_profile_is_refused(client):
    account(Role.TEACHER, "t@example.test")
    db.session.commit()
    assert client.get(ME, headers=auth(client, email="t@example.test")).status_code == 403


def test_database_protects_the_relationship(client, world):
    create(client, world, "t@example.test")
    for statement in (db.delete(Hospital).where(Hospital.id == world["north"]),
                      db.update(TeacherProfile).values(hospital_id=999999)):
        with pytest.raises(IntegrityError):
            db.session.execute(statement)
        db.session.rollback()
