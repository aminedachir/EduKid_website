"""Admin subject management."""
import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Role, Subject, SubjectLevel

from test_management import (API, admin, assert_error, auth, body, child,  # noqa: F401
                             client, create, hospital, login)

URL = f"{API}/admin/subjects"


@pytest.fixture(autouse=True)
def without_french(app):
    """These tests describe the subjects they create; test_french.py covers French."""
    db.session.query(SubjectLevel).delete()
    db.session.query(Subject).delete()
    db.session.commit()


def level(cycle, grade):
    return {"school_cycle": cycle, "school_grade": grade}


def payload(name="Mathématiques", description=None, levels=()):
    return {"name": name, "description": description, "levels": list(levels)}


def add(client, headers, name="Mathématiques", **extra):  # noqa: F811
    response = client.post(URL, json=payload(name, **extra), headers=headers)
    assert response.status_code == 201, response.json
    return response.json


def names(client, headers, **query):  # noqa: F811
    response = client.get(URL, query_string=query, headers=headers)
    assert response.status_code == 200, response.json
    return [s["name"] for s in response.json["items"]]


def test_create_and_read(client, admin):  # noqa: F811
    made = add(client, admin, "  Éveil    scientifique ", description=" Découverte ",
               levels=[level("LYCEE", 1), level("PRIMAIRE", 2), level("CEM", 4),
                       level("PRIMAIRE", 1), level("PRIMAIRE", 1)])
    assert made["name"] == "Éveil scientifique"
    assert made["name_key"] == "eveil scientifique"
    assert made["description"] == "Découverte"
    assert made["is_active"] is True
    assert made["created_at"] and made["updated_at"]
    assert made["levels"] == [level("PRIMAIRE", 1), level("PRIMAIRE", 2),
                              level("CEM", 4), level("LYCEE", 1)]
    assert client.get(f"{URL}/{made['id']}", headers=admin).json == made
    listed = client.get(URL, headers=admin).json
    assert (listed["total"], listed["items"]) == (1, [made])


def test_every_school_level_is_accepted_and_none_is_allowed(client, admin):  # noqa: F811
    every = [level(c, g) for c, years in (("PRIMAIRE", 5), ("CEM", 4), ("LYCEE", 3))
             for g in range(1, years + 1)]
    assert add(client, admin, "Tout", levels=every)["levels"] == every
    assert add(client, admin, "Rien")["levels"] == []


def test_edit_replaces_fields_and_levels(client, admin):  # noqa: F811
    made = add(client, admin, "Histoire", description="x",
               levels=[level("CEM", 1), level("CEM", 2)])
    url = f"{URL}/{made['id']}"
    for _ in range(2):  # saving the same levels twice must work
        response = client.put(url, headers=admin, json=payload(
            "histoire", levels=[level("CEM", 2), level("LYCEE", 3)]))
        assert response.status_code == 200, response.json
        assert response.json["levels"] == [level("CEM", 2), level("LYCEE", 3)]
    assert (response.json["name"], response.json["description"]) == ("histoire", None)
    assert client.put(url, headers=admin, json=payload("Histoire")).json["levels"] == []
    assert db.session.query(SubjectLevel).count() == 0


def test_deactivate_and_activate_without_deleting(client, admin):  # noqa: F811
    made = add(client, admin, levels=[level("CEM", 1)])
    url = f"{URL}/{made['id']}"
    for active in (False, True):
        response = client.patch(f"{url}/status", json={"is_active": active}, headers=admin)
        assert response.status_code == 200
        assert response.json["is_active"] is active
        assert response.json["levels"] == [level("CEM", 1)]
    assert client.delete(url, headers=admin).status_code == 405
    assert db.session.query(Subject).count() == 1


@pytest.mark.parametrize("duplicate", [
    "éducation civique", "ÉDUCATION CIVIQUE", "Education Civique",
    "  Éducation \t\n  civique  ", "Éducation\u00a0civique",
    "E\u0301ducation civique"])  # decomposed accent
def test_duplicate_names_are_refused(client, admin, duplicate):  # noqa: F811
    add(client, admin, "Éducation civique")
    assert_error(client.post(URL, json=payload(duplicate), headers=admin),
                 409, "subject_name_taken")
    other = add(client, admin, "Autre")
    assert_error(client.put(f"{URL}/{other['id']}", json=payload(duplicate), headers=admin),
                 409, "subject_name_taken")


def test_ligatures_count_as_two_letters_and_inactive_names_stay_taken(client, admin):  # noqa: F811
    made = add(client, admin, "Œuvres")
    client.patch(f"{URL}/{made['id']}/status", json={"is_active": False}, headers=admin)
    assert_error(client.post(URL, json=payload("oeuvres"), headers=admin),
                 409, "subject_name_taken")


@pytest.mark.parametrize("bad", [
    [level("PRIMAIRE", 6)], [level("CEM", 5)], [level("LYCEE", 4)], [level("CEM", 0)],
    [level("MATERNELLE", 1)], [level("CEM", "1")], [level("CEM", True)],
    [{"school_cycle": "CEM"}], [{**level("CEM", 1), "extra": 1}], ["1AM"], "1AM", None])
def test_invalid_levels(client, admin, bad):  # noqa: F811
    made = add(client, admin, "Stable", levels=[level("CEM", 1)])
    data = {"name": "Nouvelle", "description": None, "levels": bad}
    assert_error(client.post(URL, json=data, headers=admin), 400, "invalid_request")
    assert_error(client.put(f"{URL}/{made['id']}", json=data, headers=admin),
                 400, "invalid_request")
    assert db.session.query(Subject).count() == 1
    assert client.get(f"{URL}/{made['id']}", headers=admin).json["levels"] == [level("CEM", 1)]


@pytest.mark.parametrize("change", [
    {"name": ""}, {"name": "   "}, {"name": "\u0301"}, {"name": "x" * 101},
    {"name": 3}, {"description": "x" * 501}, {"is_active": False}, {"name_key": "z"}])
def test_invalid_fields(client, admin, change):  # noqa: F811
    assert_error(client.post(URL, json={**payload(), **change}, headers=admin),
                 400, "invalid_request")


def test_search_status_filter_and_pages(client, admin):  # noqa: F811
    for name in ("Géographie", "Français", "Anglais"):
        made = add(client, admin, name)
    client.patch(f"{URL}/{made['id']}/status", json={"is_active": False}, headers=admin)
    assert names(client, admin) == ["Anglais", "Français", "Géographie"]
    assert names(client, admin, q="  FRANCAIS ") == ["Français"]
    assert names(client, admin, q="géo") == ["Géographie"]
    assert names(client, admin, q="%") == names(client, admin, q="_") == []
    assert names(client, admin, status="inactive") == ["Anglais"]
    assert names(client, admin, status="active", q="ais") == ["Français"]
    page = client.get(URL, query_string={"per_page": 1, "page": 2}, headers=admin).json
    assert (page["total"], page["items"][0]["name"]) == (3, "Français")
    for query in ({"status": "all"}, {"q": "a" * 201}, {"q": "a\x00"}, {"page": 0}):
        assert_error(client.get(URL, query_string=query, headers=admin),
                     400, "invalid_request")


def test_unknown_subject(client, admin):  # noqa: F811
    assert_error(client.get(f"{URL}/999", headers=admin), 404, "not_found")
    assert_error(client.put(f"{URL}/999", json=payload(), headers=admin), 404, "not_found")
    assert_error(client.patch(f"{URL}/999/status", json={"is_active": False}, headers=admin),
                 404, "not_found")


def calls(client, headers, record_id):  # noqa: F811
    return [client.get(URL, headers=headers),
            client.post(URL, json=payload("Intrus"), headers=headers),
            client.get(f"{URL}/{record_id}", headers=headers),
            client.put(f"{URL}/{record_id}", json=payload("Intrus"), headers=headers),
            client.patch(f"{URL}/{record_id}/status", json={"is_active": False},
                         headers=headers)]


def test_requires_authentication(client, admin):  # noqa: F811
    made = add(client, admin)
    assert [r.status_code for r in calls(client, {}, made["id"])] == [401] * 5


def test_other_roles_are_refused(client, admin):  # noqa: F811
    made = add(client, admin)
    hospital_record, hospital_headers = hospital(client, admin, "h")
    create(client, admin, "/admin/teachers", body("t", hospital_id=hospital_record["id"],
                                               teaching_cycle="PRIMAIRE",
                                               teacher_category="GENERAL"))
    child(client, hospital_headers, "kid")
    for who in (hospital_headers, auth(client, "t@example.test"), auth(client, "kid")):
        assert [r.status_code for r in calls(client, who, made["id"])] == [403] * 5
    assert client.get(f"{URL}/{made['id']}", headers=admin).json == made


def test_database_refuses_impossible_levels_and_duplicates(app):
    db.session.add(Subject(name="A", name_key="a"))
    db.session.commit()
    subject_id = db.session.query(Subject.id).scalar()
    for row in (SubjectLevel(subject_id=subject_id, school_cycle="CEM", school_grade=5),
                SubjectLevel(subject_id=999, school_cycle="CEM", school_grade=1),
                Subject(name="a", name_key="a")):
        db.session.add(row)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()
