"""A hospital edits its own children's profile and nothing else about them."""
import pytest

from app.extensions import db
from app.models import ChildProfile, Role

from test_child_registration import API, LEVELS, URL, account, auth, body, login, world  # noqa: F401


def change(**values):
    return {"full_name": "Amel Modifiée", "username": "amel", "school_cycle": "LYCEE",
            "school_grade": 1, "date_of_birth": "2012-03-04", **values}


def stored(child_id):
    db.session.expire_all()
    c = db.session.get(ChildProfile, child_id)
    u = c.user
    return (u.full_name, u.username, u.role, u.is_active, u.password_hash, c.hospital_id,
            c.school_cycle, c.school_grade, c.date_of_birth, c.guardian_consent_at, c.created_at)


@pytest.fixture
def made(world):  # noqa: F811
    client, north, ids = world
    child = client.post(URL, json=body(), headers=north).json
    return client, north, ids, child["id"], f"{URL}/{child['id']}"


@pytest.mark.parametrize("cycle,grade", LEVELS)
def test_every_level_can_be_saved_and_nothing_else_moves(made, cycle, grade):
    client, north, _, child_id, url = made
    before = stored(child_id)
    response = client.put(url, json=change(school_cycle=cycle, school_grade=grade), headers=north)
    assert response.status_code == 200, response.json
    assert "password" not in response.get_data(as_text=True)
    after = stored(child_id)
    assert (after[0], after[6], after[7]) == ("Amel Modifiée", cycle, grade)
    # username, role, status, password, hospital, consent and registration date
    for index in (1, 2, 3, 4, 5, 9, 10):
        assert after[index] == before[index]
    assert client.get(url, headers=north).json == response.json
    assert login(client, username="amel").status_code == 200


@pytest.mark.parametrize("values", [
    {"school_cycle": "PRIMAIRE", "school_grade": 6}, {"school_cycle": "CEM", "school_grade": 5},
    {"school_cycle": "LYCEE", "school_grade": 4}, {"school_grade": "1"}, {"school_grade": None},
    {"school_cycle": "X"}, {"full_name": " "}, {"full_name": "a" * 151},
    {"date_of_birth": "2999-01-01"}, {"date_of_birth": "2012-02-30"},
    {"hospital_id": 2}, {"role": "ADMIN"}, {"is_active": False}, {"email": "x@example.test"},
    {"guardian_consent": False}, {"guardian_consent_at": None}, {"password": "another-password"},
    {"temporary_password": "another-password"}, {"created_at": "2000-01-01"},
])
def test_invalid_or_forbidden_change_changes_nothing(made, values):
    client, north, _, child_id, url = made
    before = stored(child_id)
    response = client.put(url, json=change(**values), headers=north)
    assert (response.status_code, response.json["error"]) == (400, "invalid_request")
    assert stored(child_id) == before


def test_another_hospital_cannot_view_or_edit(made):
    client, _, _, child_id, url = made
    before = stored(child_id)
    south = auth(client, email="south@example.test")
    assert client.get(url, headers=south).status_code == 404
    assert client.put(url, json=change(), headers=south).status_code == 404
    assert client.patch(url, json=change(), headers=south).status_code == 405
    assert stored(child_id) == before


def test_other_roles_cannot_use_the_hospital_edit(made):
    client, _, _, child_id, url = made
    before = stored(child_id)
    for identity in ({"email": "a@example.test"}, {"email": "t@example.test"},
                     {"username": "amel"}):
        headers = auth(client, **identity)
        assert client.put(url, json=change(), headers=headers).status_code == 403
    assert client.put(url, json=change()).status_code == 401
    assert stored(child_id) == before


def test_child_registered_before_consent_existed_stays_without_it(made):
    client, north, ids, _, _ = made
    old = ChildProfile(user=account(Role.CHILD, username="ancien"), hospital_id=ids["north"],
                       school_grade=2)
    db.session.add(old)
    db.session.commit()
    response = client.put(f"{URL}/{old.id}", json=change(username="ancien"), headers=north)
    assert response.status_code == 200 and response.json["guardian_consent_at"] is None
