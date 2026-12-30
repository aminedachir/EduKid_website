from datetime import timedelta

import pytest
from flask_jwt_extended import create_access_token
from sqlalchemy import text

from app.authz import ROLE_POLICY, Permission, permission_required, roles_required
from app.extensions import db
from app.models import Role, User

PASSWORD = "test-only-password"
A, H, T, C = Role.ADMIN, Role.HOSPITAL, Role.TEACHER, Role.CHILD

# Written out independently of ROLE_POLICY, so a policy change must be deliberate.
EXPECTED = {
    "manage_users": {A}, "manage_hospitals": {A}, "manage_teachers": {A},
    "manage_system": {A}, "manage_children": {A, H}, "manage_content": {A, T},
    "access_learning": {C},
}
ROUTES = {f"/t/permission/{p.value}": (permission_required(p), EXPECTED[p.value])
          for p in Permission}
ROUTES |= {f"/t/only/{r.value}": (roles_required(r), {r}) for r in Role}
ROUTES["/t/shared"] = (roles_required(H, T), {H, T})


@pytest.fixture
def client(app):
    # Test-only endpoints: the application has no role-restricted routes yet.
    for path, (guard, _) in ROUTES.items():
        app.add_url_rule(path, path, guard(lambda: {"ok": True}), methods=["GET", "POST"])
    return app.test_client()


def sign_in(client, role):
    name = role.value.lower()
    identity = {"username": name} if role is C else {"email": f"{name}@example.test"}
    user = User(full_name="Test", role=role, **identity)
    user.set_password(PASSWORD)
    db.session.add(user)
    db.session.commit()
    return client.post("/api/v1/auth/login",
                       json={**identity, "password": PASSWORD}).json


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def assert_error(response, status, code):
    assert (response.status_code, response.json["error"]) == (status, code)


def test_policy_covers_every_permission():
    assert {p.value: set(r) for p, r in ROLE_POLICY.items()} == EXPECTED
    assert set(ROLE_POLICY) == set(Permission)


@pytest.mark.parametrize("role", list(Role))
def test_access_matrix(client, role):
    headers = bearer(sign_in(client, role)["access_token"])
    for path, (_, allowed) in ROUTES.items():
        response = client.get(path, headers=headers)
        if role in allowed:
            assert response.status_code == 200, path
        else:
            assert_error(response, 403, "forbidden")


def test_without_or_with_bad_token(client):
    tokens = sign_in(client, A)
    expired = create_access_token(identity="1", additional_claims={"sid": "s"},
                                  expires_delta=timedelta(seconds=-5))
    for path in ROUTES:
        assert_error(client.get(path), 401, "token_missing")
    path = "/t/only/ADMIN"
    assert_error(client.get(path, headers=bearer("junk")), 401, "token_invalid")
    assert_error(client.get(path, headers=bearer(tokens["refresh_token"])), 401, "token_invalid")
    assert_error(client.get(path, headers=bearer(expired)), 401, "token_expired")


def test_revoked_session(client):
    headers = bearer(sign_in(client, A)["access_token"])
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    assert_error(client.get("/t/only/ADMIN", headers=headers), 401, "token_revoked")


def test_inactive_account(client):
    headers = bearer(sign_in(client, A)["access_token"])
    db.session.query(User).one().is_active = False
    db.session.commit()
    assert_error(client.get("/t/only/ADMIN", headers=headers), 401, "account_unavailable")


def test_client_supplied_role_is_ignored(client):
    sign_in(client, C)
    user = db.session.query(User).one()
    forged_claim = create_access_token(identity=str(user.id),
                                       additional_claims={"sid": "s", "role": "ADMIN"})
    response = client.post("/t/only/ADMIN?role=ADMIN", json={"role": "ADMIN"},
                           headers={**bearer(forged_claim), "X-Role": "ADMIN"})
    assert_error(response, 403, "forbidden")


def test_role_is_read_from_the_database(client):
    headers = bearer(sign_in(client, T)["access_token"])
    assert client.get("/t/only/TEACHER", headers=headers).status_code == 200
    db.session.execute(text("UPDATE users SET role = 'HOSPITAL'"))
    db.session.commit()
    assert_error(client.get("/t/only/TEACHER", headers=headers), 403, "forbidden")


@pytest.mark.parametrize("roles", [(), ("ADMIN",)])
def test_misconfigured_decorator_fails_early(roles):
    with pytest.raises(TypeError):
        roles_required(*roles)
