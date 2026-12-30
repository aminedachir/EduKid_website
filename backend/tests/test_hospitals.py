"""Admin hospital management: listing filters and the guarantees the page relies on."""
import pytest

from app.extensions import db
from app.models import ChildProfile, Hospital, User

from test_management import (API, PASSWORD, admin, assert_error, auth, body, child,  # noqa: F401
                             client, create, hospital, login)

URL = f"{API}/admin/hospitals"


def add(client, admin, login_name, institution, **extra):  # noqa: F811
    return create(client, admin, "/admin/hospitals",
                  body(login_name, institution_name=institution, **extra))


def names(client, headers, query=""):  # noqa: F811
    response = client.get(f"{URL}{query}", headers=headers)
    assert response.status_code == 200, response.json
    return [h["institution_name"] for h in response.json["items"]]


def set_active(client, headers, record, active):  # noqa: F811
    return client.patch(f"{URL}/{record['id']}/status", json={"is_active": active},
                        headers=headers)


@pytest.fixture
def three(client, admin):  # noqa: F811
    return [add(client, admin, "a", "CHU Mustapha"),
            add(client, admin, "b", "Établissement Hospitalier d'Oran"),
            add(client, admin, "c", "مستشفى الأطفال")]


@pytest.mark.parametrize("term, expected", [
    ("mustapha", ["CHU Mustapha"]), ("  CHU ", ["CHU Mustapha"]),
    ("etablissement", ["Établissement Hospitalier d'Oran"]),
    ("ÉTABLISSEMENT", ["Établissement Hospitalier d'Oran"]),
    ("الاطفال", ["مستشفى الأطفال"]), ("introuvable", []), ("%", []), ("_", [])])
def test_search_by_name(client, admin, three, term, expected):  # noqa: F811
    response = client.get(URL, query_string={"q": term}, headers=admin)
    assert [h["institution_name"] for h in response.json["items"]] == expected
    assert response.json["total"] == len(expected)


def test_status_filter_with_search_and_pages(client, admin, three):  # noqa: F811
    set_active(client, admin, three[1], False)
    assert names(client, admin, "?status=inactive") == ["Établissement Hospitalier d'Oran"]
    assert names(client, admin, "?status=active") == ["CHU Mustapha", "مستشفى الأطفال"]
    assert names(client, admin, "?status=inactive&q=chu") == []
    page = client.get(f"{URL}?status=active&per_page=1&page=2", headers=admin).json
    assert (page["total"], page["items"][0]["institution_name"]) == (2, "مستشفى الأطفال")
    assert len(names(client, admin)) == 3


@pytest.mark.parametrize("query", ["?status=all", "?status=", "?q=" + "a" * 201])
def test_invalid_filters(client, admin, query):  # noqa: F811
    assert_error(client.get(f"{URL}{query}", headers=admin), 400, "invalid_request")


def test_create_validate_and_update(client, admin):  # noqa: F811
    record = add(client, admin, "a", "CHU", phone="023 00 00 00", address="Alger")
    assert record["user"]["is_active"] and record["phone"] == "023 00 00 00"
    assert login(client, "a@example.test").status_code == 200

    for change in [{"institution_name": " "}, {"email": "nope"}, {"temporary_password": "short"},
                   {"phone": "1" * 31}, {"city": "Alger"}]:
        data = {**body("z", institution_name="Z"), **change}
        assert_error(client.post(URL, json=data, headers=admin), 400, "invalid_request")
    duplicate = body("x", institution_name="X", email=" A@EXAMPLE.test ")
    assert_error(client.post(URL, json=duplicate, headers=admin), 409, "email_taken")
    assert names(client, admin) == ["CHU"]

    change = {"full_name": "Dr B", "email": "new@example.test", "institution_name": "CHU 2",
              "phone": None, "address": "Oran"}
    updated = client.put(f"{URL}/{record['id']}", json=change, headers=admin).json
    assert (updated["institution_name"], updated["phone"], updated["address"]) == (
        "CHU 2", None, "Oran")
    assert client.get(f"{URL}/{record['id']}", headers=admin).json == updated
    assert login(client, "new@example.test").status_code == 200  # password unchanged

    other = add(client, admin, "b", "Other")
    change["email"] = other["user"]["email"]
    assert_error(client.put(f"{URL}/{record['id']}", json=change, headers=admin), 409,
                 "email_taken")


def test_deactivation_keeps_children(client, admin):  # noqa: F811
    record, headers = hospital(client, admin, "a")
    child(client, headers, "kid", grade=3)

    def rows():
        return (db.session.query(User).count(), db.session.query(Hospital).count(),
                [(c.id, c.hospital_id, c.school_grade, c.user.is_active)
                 for c in db.session.query(ChildProfile)])

    before = rows()
    assert set_active(client, admin, record, False).json["user"]["is_active"] is False
    assert rows() == before
    assert login(client, "a@example.test").status_code == 401
    assert client.get(f"{API}/hospital/children", headers=headers).status_code == 401
    assert login(client, "kid").status_code == 200  # children are not deactivated
    assert set_active(client, admin, record, True).json["user"]["is_active"] is True
    assert login(client, "a@example.test").status_code == 200
    assert rows() == before


def test_hospital_cannot_administer_hospitals(client, admin):  # noqa: F811
    _, headers = hospital(client, admin, "a")
    other, _ = hospital(client, admin, "b")
    url = f"{URL}/{other['id']}"
    for response in [client.get(f"{URL}?q=b&status=active", headers=headers),
                     client.get(url, headers=headers),
                     client.post(URL, json=body("x", institution_name="X"), headers=headers),
                     client.put(url, json={}, headers=headers),
                     set_active(client, headers, other, False),
                     client.get(f"{API}/admin/statistics", headers=headers)]:
        assert_error(response, 403, "forbidden")
    assert client.get(url, headers=admin).json["user"]["is_active"] is True
    assert_error(client.get(URL), 401, "token_missing")
