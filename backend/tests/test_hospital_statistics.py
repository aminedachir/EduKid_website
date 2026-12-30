"""Hospital statistics: own children only, zeros when empty, hospital role only."""
import pytest
from sqlalchemy.exc import OperationalError

from app.extensions import db
from app.models import ChildProfile, Hospital, Role, User

API = "/api/v1"
URL = f"{API}/hospital/statistics"
PASSWORD = "a-long-test-password"


def levels(primary=(0, 0, 0, 0, 0)):
    """All twelve levels; only the primary ones have children here."""
    return ([{"school_cycle": "PRIMAIRE", "grade": g, "children": n}
             for g, n in enumerate(primary, 1)]
            + [{"school_cycle": c, "grade": g, "children": 0}
               for c, years in (("CEM", 4), ("LYCEE", 3)) for g in range(1, years + 1)])


def user(role, **identity):
    record = User(full_name=role.value, role=role, **identity)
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
    """North: grades 1, 3, 3 with one grade 3 inactive. South: grade 5. East: nobody."""
    hospitals = {name: Hospital(user=user(Role.HOSPITAL, email=f"{name}@example.test"),
                                institution_name=name) for name in ("north", "south", "east")}
    db.session.add_all(hospitals.values())
    children = [("north", "kid1", 1, True), ("north", "kid2", 3, True), ("north", "kid3", 3, False),
                ("south", "kid4", 5, True)]
    for name, username, grade, active in children:
        db.session.add(ChildProfile(user=user(Role.CHILD, username=username, is_active=active),
                                    hospital=hospitals[name], school_grade=grade))
    db.session.commit()
    return {name: h.id for name, h in hospitals.items()}


def statistics(client, name, **query):
    response = client.get(URL, query_string=query or None,
                          headers=auth(client, email=f"{name}@example.test"))
    assert response.status_code == 200, response.json
    return response.json


def shape(total, active, inactive, grades):
    return {"total_children": total, "accounts": {"active": active, "inactive": inactive},
            "children_by_grade": levels(grades)}


def test_each_hospital_sees_only_its_own_children(client, world):
    assert statistics(client, "north") == shape(3, 2, 1, [1, 0, 2, 0, 0])
    assert statistics(client, "south") == shape(1, 1, 0, [0, 0, 0, 0, 1])
    assert statistics(client, "east") == shape(0, 0, 0, [0, 0, 0, 0, 0])


def test_hospital_id_from_the_client_is_ignored(client, world):
    assert statistics(client, "south", hospital_id=world["north"]) == statistics(client, "south")


def test_other_roles_anonymous_and_missing_profile_are_refused(client, world):
    db.session.add_all([user(Role.ADMIN, email="adm@example.test"),
                        user(Role.TEACHER, email="t@example.test"),
                        user(Role.HOSPITAL, email="bare@example.test")])
    db.session.commit()
    for identity in ({"email": "adm@example.test"}, {"email": "t@example.test"},
                     {"username": "kid1"}, {"email": "bare@example.test"}):
        assert client.get(URL, headers=auth(client, **identity)).status_code == 403
    assert client.get(URL).status_code == 401


def test_database_error_is_reported_without_details(client, world, monkeypatch):
    def fail(_hospital_id):
        raise OperationalError("SELECT secret", {}, Exception("driver detail"))

    headers = auth(client, email="north@example.test")
    monkeypatch.setattr("app.api.hospital.hospital_statistics", fail)
    response = client.get(URL, headers=headers)
    assert (response.status_code, response.json["error"]) == (503, "database_unavailable")
    assert "secret" not in response.get_data(as_text=True)
