"""Teacher settings, and the hospital rule that protects every teacher resource."""
import re

import pytest
from flask import g, jsonify

from app.extensions import db
from app.models import Hospital, Role, TeacherProfile, User
from app.teacher_access import active_hospital_teacher_required

API = "/api/v1"
ME = f"{API}/teacher/profile"
SETTINGS = f"{API}/teacher/settings"
PROBE = f"{API}/teacher/probe-resource"
PASSWORD = "a-long-test-password"
VALID = {"full_name": "Nadia Benali", "specialization": "Mathématiques"}
# The only teacher routes open without an active hospital. Think before adding one.
OPEN_WITHOUT_HOSPITAL = {("GET", ME)}


@pytest.fixture
def client(app):
    # Stands for a future lesson or children endpoint.
    @active_hospital_teacher_required
    def probe():
        return jsonify(hospital_id=g.teacher_hospital_id)

    app.add_url_rule(PROBE, "probe", probe, methods=["GET", "POST"])
    return app.test_client()


def account(role, email=None, **extra):
    user = User(full_name=f"Test {role.value}", role=role, email=email, **extra)
    user.set_password(PASSWORD)
    db.session.add(user)
    return user


def auth(client, **identity):
    response = client.post(f"{API}/auth/login", json={**identity, "password": PASSWORD})
    assert response.status_code == 200, response.json
    return {"Authorization": f"Bearer {response.json['access_token']}"}


@pytest.fixture
def world(client):
    account(Role.ADMIN, "admin@example.test")
    hospitals = [Hospital(user=account(Role.HOSPITAL, f"{n}@example.test"), institution_name=n)
                 for n in ("north", "south")]
    teacher = TeacherProfile(user=account(Role.TEACHER, "t@example.test"), hospital=hospitals[0])
    lone = TeacherProfile(user=account(Role.TEACHER, "lone@example.test"))
    db.session.add_all([*hospitals, teacher, lone])
    db.session.commit()
    return {"north": hospitals[0].id, "south": hospitals[1].id,
            "admin": auth(client, email="admin@example.test"),
            "teacher": auth(client, email="t@example.test"),
            "lone": auth(client, email="lone@example.test")}


def set_hospital(client, world, active):
    response = client.patch(f"{API}/admin/hospitals/{world['north']}/status",
                            json={"is_active": active}, headers=world["admin"])
    assert response.status_code == 200


def snapshot():
    db.session.remove()
    return [[tuple(getattr(row, c.name) for c in model.__table__.columns)
             for row in db.session.query(model).order_by(model.id)]
            for model in (User, TeacherProfile)]


def assert_refused(response, code):
    assert (response.status_code, response.json["error"]) == (403, code), response.json


def test_update_permitted_fields(client, world):
    response = client.put(SETTINGS, headers=world["teacher"],
                          json={"full_name": "  Nadia Benali ", "specialization": " Mathématiques "})
    assert response.status_code == 200, response.json
    assert response.headers["Cache-Control"] == "no-store"
    assert {n: response.json[n] for n in VALID} == VALID
    assert response.json["email"] == "t@example.test"
    db.session.remove()
    assert client.get(ME, headers=world["teacher"]).json == response.json
    assert client.get(f"{API}/auth/me", headers=world["teacher"]).json["full_name"] == "Nadia Benali"
    cleared = client.put(SETTINGS, json={"full_name": "N"}, headers=world["teacher"])
    assert cleared.json["specialization"] is None


@pytest.mark.parametrize("change", [
    {"email": "new@example.test"}, {"username": "prof"}, {"role": "ADMIN"}, {"is_active": False},
    {"hospital_id": 2}, {"hospital": {"id": 2}}, {"id": 9}, {"user_id": 9},
    {"password": "another-password"}, {"temporary_password": "another-password"},
    {"password_hash": "x"}, {"created_at": "2000-01-01"}, {"surprise": 1}])
def test_protected_and_unexpected_fields_are_refused(client, world, change):
    before = snapshot()
    response = client.put(SETTINGS, json={**VALID, **change}, headers=world["teacher"])
    assert (response.status_code, response.json["error"]) == (400, "invalid_request")
    assert snapshot() == before


@pytest.mark.parametrize("change", [
    {"full_name": " "}, {"full_name": None}, {"full_name": 3}, {"full_name": "a" * 151},
    {"full_name": "a\x00"}, {"specialization": "a" * 151}, {"specialization": []}])
def test_invalid_values_are_refused(client, world, change):
    before = snapshot()
    response = client.put(SETTINGS, json={**VALID, **change}, headers=world["teacher"])
    assert (response.status_code, response.json["error"]) == (400, "invalid_request")
    assert snapshot() == before


def test_only_the_signed_in_teacher_is_changed(client, world):
    client.put(SETTINGS, query_string={"hospital_id": world["south"]}, json=VALID,
               headers=world["teacher"])
    assert client.get(ME, headers=world["lone"]).json["full_name"] == "Test TEACHER"
    assert client.get(PROBE, query_string={"hospital_id": world["south"]},
                      headers=world["teacher"]).json == {"hospital_id": world["north"]}


def test_inactive_hospital_blocks_resources_until_reactivation(client, world):
    headers = world["teacher"]  # issued while the hospital was active
    assert client.get(PROBE, headers=headers).status_code == 200
    set_hospital(client, world, False)
    fresh = auth(client, email="t@example.test")  # sign-in still works
    before = snapshot()
    for token in (headers, fresh):
        profile = client.get(ME, headers=token)
        assert profile.status_code == 200 and profile.json["hospital"]["is_active"] is False
        assert profile.json["is_active"] is True
        assert_refused(client.get(PROBE, headers=token), "hospital_inactive")
        assert_refused(client.post(PROBE, json={}, headers=token), "hospital_inactive")
        assert_refused(client.put(SETTINGS, json=VALID, headers=token), "hospital_inactive")
    assert snapshot() == before

    set_hospital(client, world, True)
    for token in (headers, fresh):
        assert client.get(PROBE, headers=token).status_code == 200
        assert client.put(SETTINGS, json=VALID, headers=token).status_code == 200


def test_unassigned_teacher_is_blocked(client, world):
    profile = client.get(ME, headers=world["lone"])
    assert profile.status_code == 200 and profile.json["hospital"] is None
    assert_refused(client.get(PROBE, headers=world["lone"]), "no_hospital")
    assert_refused(client.put(SETTINGS, json=VALID, headers=world["lone"]), "no_hospital")


def test_every_teacher_route_applies_the_rule(app, client, world):
    """Fails when a new teacher endpoint forgets @active_hospital_teacher_required."""
    set_hospital(client, world, False)
    routes = [(method, re.sub(r"<[^>]+>", "1", rule.rule))
              for rule in app.url_map.iter_rules() if rule.rule.startswith(f"{API}/teacher/")
              for method in rule.methods - {"HEAD", "OPTIONS"}]
    assert ("PUT", SETTINGS) in routes
    for method, path in routes:
        assert client.open(path, method=method, json={}).status_code == 401, (method, path)
        if (method, path) not in OPEN_WITHOUT_HOSPITAL:
            for who, code in (("teacher", "hospital_inactive"), ("lone", "no_hospital")):
                assert_refused(client.open(path, method=method, json={}, headers=world[who]), code)


@pytest.mark.parametrize("role", [Role.ADMIN, Role.HOSPITAL, Role.CHILD])
def test_other_roles_are_refused(client, role):
    identity = {"username": "kid"} if role is Role.CHILD else {"email": "x@example.test"}
    account(role, **identity)
    db.session.commit()
    headers = auth(client, **identity)
    assert_refused(client.put(SETTINGS, json=VALID, headers=headers), "forbidden")
    assert_refused(client.get(PROBE, headers=headers), "forbidden")
    assert client.put(SETTINGS, json=VALID).status_code == 401


def test_teacher_account_without_profile_is_refused(client):
    account(Role.TEACHER, "t@example.test")
    db.session.commit()
    headers = auth(client, email="t@example.test")
    assert_refused(client.put(SETTINGS, json=VALID, headers=headers), "forbidden")
    assert_refused(client.get(PROBE, headers=headers), "forbidden")


def test_deactivated_teacher_loses_access(client, world):
    db.session.query(User).filter_by(email="t@example.test").one().is_active = False
    db.session.commit()
    assert client.put(SETTINGS, json=VALID, headers=world["teacher"]).status_code == 401
