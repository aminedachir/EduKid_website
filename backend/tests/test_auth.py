from datetime import timedelta

import pytest
from flask_jwt_extended import create_access_token, create_refresh_token, decode_token

from app.extensions import db
from app.models import RevokedSession, Role, User

PASSWORD = "test-only-password"
AUTH = "/api/v1/auth"


@pytest.fixture
def client(app):
    return app.test_client()


def make_user(role=Role.CHILD, active=True):
    name = role.value.lower()
    identity = {"username": name} if role is Role.CHILD else {"email": f"{name}@example.test"}
    user = User(full_name="Test", role=role, is_active=active, **identity)
    user.set_password(PASSWORD)
    db.session.add(user)
    db.session.commit()
    return user


def login(client, identifier="child", password=PASSWORD, **extra):
    field = "email" if "@" in identifier else "username"
    return client.post(f"{AUTH}/login", json={field: identifier, "password": password, **extra})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def session_tokens(client):
    make_user()
    return login(client).json


def assert_error(response, status, code):
    assert (response.status_code, response.json["error"]) == (status, code)


@pytest.mark.parametrize("role", list(Role))
def test_login_and_me_for_each_role(client, role):
    user = make_user(role)
    identifier = user.username or user.email
    response = login(client, f"  {identifier.upper()} ", role="ADMIN")  # extra role ignored
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    me = client.get(f"{AUTH}/me", headers=bearer(response.json["access_token"]))
    assert me.json == {"id": user.id, "full_name": "Test", "email": user.email,
                       "username": user.username, "role": role.value, "is_active": True}


def test_login_failures_look_identical(client):
    make_user()
    make_user(Role.TEACHER, active=False)
    responses = [login(client, password="wrong-password"),
                 login(client, "nobody@example.test"),
                 login(client, "teacher@example.test")]
    for response in responses:
        assert_error(response, 401, "invalid_credentials")
    assert len({r.data for r in responses}) == 1


@pytest.mark.parametrize("body", [None, {}, [], {"email": "a@b.test"}, {"password": "x"},
                                  {"email": "  ", "password": "x"},
                                  {"email": 1, "password": 2}])
def test_missing_credentials(client, body):
    assert_error(client.post(f"{AUTH}/login", json=body), 400, "invalid_request")


def test_missing_invalid_and_wrong_type_tokens(client):
    tokens = session_tokens(client)
    assert_error(client.get(f"{AUTH}/me"), 401, "token_missing")
    assert_error(client.get(f"{AUTH}/me", headers=bearer("junk")), 401, "token_invalid")
    tampered = tokens["access_token"][:-6] + "AAAAAA"
    assert_error(client.get(f"{AUTH}/me", headers=bearer(tampered)), 401, "token_invalid")
    assert_error(client.get(f"{AUTH}/me", headers=bearer(tokens["refresh_token"])), 401, "token_invalid")
    assert_error(client.post(f"{AUTH}/refresh", headers=bearer(tokens["access_token"])), 401, "token_invalid")


def test_refresh(client):
    tokens = session_tokens(client)
    response = client.post(f"{AUTH}/refresh", headers=bearer(tokens["refresh_token"]))
    assert response.status_code == 200 and "refresh_token" not in response.json
    new = response.json["access_token"]
    assert new != tokens["access_token"]
    assert decode_token(new)["sid"] == decode_token(tokens["access_token"])["sid"]
    assert client.get(f"{AUTH}/me", headers=bearer(new)).status_code == 200


def test_expired_tokens(client):
    user = make_user()
    options = dict(identity=str(user.id), additional_claims={"sid": "s"},
                   expires_delta=timedelta(seconds=-5))
    assert_error(client.get(f"{AUTH}/me", headers=bearer(create_access_token(**options))),
                 401, "token_expired")
    assert_error(client.post(f"{AUTH}/refresh", headers=bearer(create_refresh_token(**options))),
                 401, "token_expired")


@pytest.mark.parametrize("used", ["access_token", "refresh_token"])
def test_logout_revokes_the_whole_session(client, used):
    tokens = session_tokens(client)
    other = login(client).json  # second device
    refreshed = client.post(f"{AUTH}/refresh",
                            headers=bearer(tokens["refresh_token"])).json["access_token"]

    assert client.post(f"{AUTH}/logout", headers=bearer(tokens[used])).status_code == 200
    assert db.session.query(RevokedSession).count() == 1

    for token in (tokens["access_token"], refreshed):
        assert_error(client.get(f"{AUTH}/me", headers=bearer(token)), 401, "token_revoked")
    assert_error(client.post(f"{AUTH}/refresh", headers=bearer(tokens["refresh_token"])),
                 401, "token_revoked")
    assert_error(client.post(f"{AUTH}/logout", headers=bearer(tokens[used])), 401, "token_revoked")
    assert client.get(f"{AUTH}/me", headers=bearer(other["access_token"])).status_code == 200


def test_deactivated_after_login(client):
    tokens = session_tokens(client)
    db.session.query(User).one().is_active = False
    db.session.commit()
    for method, path, kind in [("get", "me", "access_token"), ("post", "refresh", "refresh_token"),
                               ("post", "logout", "access_token")]:
        response = getattr(client, method)(f"{AUTH}/{path}", headers=bearer(tokens[kind]))
        assert_error(response, 401, "account_unavailable")
