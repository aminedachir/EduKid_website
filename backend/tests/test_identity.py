"""Staff sign in with an email, children with a username."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Role, User

from test_management import (API, PASSWORD, admin, assert_error, child, child_body,  # noqa: F401
                             client, hospital)


def post_login(client, **body):
    return client.post(f"{API}/auth/login", json={"password": PASSWORD, **body})


@pytest.fixture
def hospital_headers(client, admin):  # noqa: F811
    return hospital(client, admin, "h1")[1]


def test_child_signs_in_by_username_only(client, hospital_headers):  # noqa: F811
    child(client, hospital_headers, "lina.b_2")
    assert post_login(client, username="  LINA.B_2 ").status_code == 200
    assert_error(post_login(client, email="lina.b_2"), 401, "invalid_credentials")


def test_staff_cannot_sign_in_by_username(client, hospital_headers):  # noqa: F811
    assert_error(post_login(client, username="h1@example.test"), 401, "invalid_credentials")
    assert_error(post_login(client, username="h1"), 401, "invalid_credentials")


@pytest.mark.parametrize("body", [{"email": "a@b.test", "username": "abc"}, {"username": " "},
                                  {"username": 5}, {}])
def test_exactly_one_identifier(client, body):  # noqa: F811
    assert_error(post_login(client, **body), 400, "invalid_request")


@pytest.mark.parametrize("name", ["abc", "a" * 32, "a.b-c_9"])
def test_valid_usernames(client, hospital_headers, name):  # noqa: F811
    assert child(client, hospital_headers, name)["user"]["username"] == name


@pytest.mark.parametrize("name", ["ab", "a" * 33, "has space", "a@b.test", "élève", "a/b", "", 7])
def test_invalid_usernames(client, hospital_headers, name):  # noqa: F811
    response = client.post(f"{API}/hospital/children", headers=hospital_headers,
                           json={**child_body("valid", school_grade=1), "username": name})
    assert_error(response, 400, "invalid_request")


def test_usernames_are_unique_ignoring_case(client, hospital_headers):  # noqa: F811
    child(client, hospital_headers, "lina")
    other = child(client, hospital_headers, "adam")
    response = client.post(f"{API}/hospital/children", headers=hospital_headers,
                           json=child_body("LiNa", school_grade=1))
    assert_error(response, 409, "username_taken")
    change = {"full_name": "A", "username": "LINA", "school_cycle": "PRIMAIRE",
              "school_grade": 1}
    response = client.put(f"{API}/hospital/children/{other['id']}", json=change,
                          headers=hospital_headers)
    assert_error(response, 409, "username_taken")


@pytest.mark.parametrize("statement", [
    "UPDATE users SET username = NULL WHERE role = 'CHILD'",
    "UPDATE users SET username = 'LINA' WHERE role = 'CHILD'",
    "UPDATE users SET username = 'ab' WHERE role = 'CHILD'",
    "UPDATE users SET email = NULL WHERE role = 'ADMIN'",
    "UPDATE users SET username = 'boss' WHERE role = 'ADMIN'"])
def test_database_enforces_identity(client, hospital_headers, statement):  # noqa: F811
    child(client, hospital_headers, "lina")
    with pytest.raises(IntegrityError):
        db.session.execute(text(statement))
    db.session.rollback()


@pytest.mark.parametrize("role", [Role.ADMIN, Role.HOSPITAL, Role.TEACHER])
def test_staff_require_an_email(app, role):
    user = User(full_name="Test", role=role)
    user.set_password(PASSWORD)
    db.session.add(user)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()
