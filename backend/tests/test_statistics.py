import pytest
from sqlalchemy import event

from app.extensions import db
from app.models import ChildProfile, Hospital, Role, TeacherProfile, User

from test_management import API, PASSWORD, admin, assert_error, auth, client  # noqa: F401

URL = f"{API}/admin/statistics"


def levels(primary=(0, 0, 0, 0, 0)):
    """All twelve levels; only the primary ones have children here."""
    return ([{"school_cycle": "PRIMAIRE", "grade": g, "children": n}
             for g, n in enumerate(primary, 1)]
            + [{"school_cycle": c, "grade": g, "children": 0}
               for c, years in (("CEM", 4), ("LYCEE", 3)) for g in range(1, years + 1)])


def account(role, name, active=True):
    identity = {"username": name} if role is Role.CHILD else {"email": f"{name}@example.test"}
    user = User(full_name=f"Person {name}", role=role, is_active=active, **identity)
    user.set_password(PASSWORD)
    db.session.add(user)
    return user


def add_hospital(name, grades=(), active=True, inactive_children=0):
    hospital = Hospital(user=account(Role.HOSPITAL, name, active), institution_name=name.upper())
    db.session.add(hospital)
    for number, grade in enumerate(grades):
        user = account(Role.CHILD, f"{name}-kid{number}", number >= inactive_children)
        db.session.add(ChildProfile(user=user, hospital=hospital, school_grade=grade))
    return hospital


@pytest.fixture
def populated(app, admin):  # noqa: F811
    add_hospital("small", grades=[5])
    add_hospital("big", grades=[1, 1, 3], inactive_children=1)
    add_hospital("empty", active=False)
    db.session.add(TeacherProfile(user=account(Role.TEACHER, "t1")))
    db.session.add(TeacherProfile(user=account(Role.TEACHER, "t2", active=False)))
    db.session.commit()
    return admin


def test_empty_database(client, admin):  # noqa: F811
    response = client.get(URL, headers=admin)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json == {  # only the signed-in admin exists
        "totals": {"hospitals": 0, "children": 0, "teachers": 0, "users": 1},
        "accounts": {"active": 1, "inactive": 0},
        "children_by_hospital": [],
        "children_by_grade": levels(),
    }


def test_statistics_match_the_database(client, populated):  # noqa: F811
    data = client.get(URL, headers=populated).json
    # Deactivated accounts stay in the totals.
    assert data["totals"] == {"hospitals": 3, "children": 4, "teachers": 2, "users": 10}
    assert data["accounts"] == {"active": 7, "inactive": 3}
    assert [(h["institution_name"], h["children"]) for h in data["children_by_hospital"]] == [
        ("BIG", 3), ("SMALL", 1), ("EMPTY", 0)]
    assert [g["children"] for g in data["children_by_grade"]] == [2, 0, 1, 0, 1] + [0] * 7


def test_status_change_is_reflected(client, populated):  # noqa: F811
    user = db.session.query(User).filter_by(username="small-kid0").one()
    client.patch(f"{API}/admin/users/{user.id}/status", json={"is_active": False},
                 headers=populated)
    assert client.get(URL, headers=populated).json["accounts"] == {"active": 6, "inactive": 4}


def test_no_personal_data(client, populated):  # noqa: F811
    response = client.get(URL, headers=populated)
    body = response.get_data(as_text=True)
    for secret in ["Person ", "@example.test", "-kid", "password", "scrypt", "pbkdf2", "token"]:
        assert secret not in body
    assert {key for row in response.json["children_by_hospital"] for key in row} == {
        "hospital_id", "institution_name", "children"}


@pytest.mark.parametrize("identifier", ["big@example.test", "t1@example.test", "small-kid0"])
def test_other_roles_are_forbidden(client, populated, identifier):  # noqa: F811
    assert_error(client.get(URL, headers=auth(client, identifier)), 403, "forbidden")


def test_unauthenticated_or_invalid(client, admin):  # noqa: F811
    assert_error(client.get(URL), 401, "token_missing")
    assert_error(client.get(URL, headers={"Authorization": "Bearer junk"}), 401, "token_invalid")
    tokens = client.post(f"{API}/auth/login", json={"email": "admin@example.test",
                                                    "password": PASSWORD}).json
    refresh = {"Authorization": f"Bearer {tokens['refresh_token']}"}
    assert_error(client.get(URL, headers=refresh), 401, "token_invalid")
    db.session.query(User).one().is_active = False
    db.session.commit()
    assert_error(client.get(URL, headers=admin), 401, "account_unavailable")


def test_query_count_does_not_grow_with_the_data(client, admin):  # noqa: F811
    def queries():
        statements = []

        def record(conn, cursor, statement, *args):
            statements.append(statement)

        event.listen(db.engine, "before_cursor_execute", record)
        try:
            db.session.remove()
            assert client.get(URL, headers=admin).status_code == 200
        finally:
            event.remove(db.engine, "before_cursor_execute", record)
        return len(statements)

    before = queries()
    for number in range(8):
        add_hospital(f"h{number}", grades=[1, 2])
    db.session.commit()
    assert queries() == before <= 6  # 4 aggregates + session and user checks
