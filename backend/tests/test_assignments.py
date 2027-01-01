"""Teacher qualification: what each teacher may teach, its lifecycle, isolation and roles.

Until Phase 9.2 this was stored as per-level assignments (the file keeps its name).
The old table remains, so its constraints are still tested, but it grants nothing.
"""
import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (Hospital, StudyGroup, Subject, SubjectLevel, TeacherProfile,
                        TeacherSubjectAssignment, User)
from test_group_concurrency import BLOCKED, Request, paused
from test_groups import API, assign, auth, client, make, world  # noqa: F401

TARGETS = f"{API}/teacher/teaching-targets"
TEACHERS = f"{API}/admin/teachers"
LESSONS = f"{API}/admin/lessons"


def level(cycle, grade):
    return {"school_cycle": cycle, "school_grade": grade}


def new_subject(client, data, name, levels):  # noqa: F811
    response = client.post(f"{API}/admin/subjects", headers=data["as_admin"], json={
        "name": name, "description": None, "levels": [level(*x) for x in levels]})
    assert response.status_code == 201, response.json
    return response.json["id"]


@pytest.fixture
def data(client, world):  # noqa: F811
    world["french"] = db.session.query(Subject.id).filter_by(name_key="french").scalar()
    world["maths"] = new_subject(client, world, "Maths", [
        ("PRIMAIRE", g) for g in (1, 2, 3, 4, 5)] + [("CEM", 1), ("CEM", 4)])
    return world


def record(data, teacher):  # noqa: F811
    return db.session.get(TeacherProfile, data[teacher])


def qualify(data, teacher="ali", cycle="PRIMAIRE", category="FRENCH", subject=None):  # noqa: F811
    found = record(data, teacher)
    found.teaching_cycle, found.teacher_category = cycle, category
    found.teaching_subject_id = data[subject] if subject else None
    db.session.commit()


def teacher_body(data, teacher="ali", **changes):  # noqa: F811
    found = record(data, teacher)
    return {"full_name": teacher, "email": f"{teacher}@example.test", "specialization": None,
            "hospital_id": found.hospital_id, "teaching_cycle": "PRIMAIRE",
            "teacher_category": "FRENCH", **changes}


def targets(client, headers):  # noqa: F811
    response = client.get(TARGETS, headers=headers)
    assert response.status_code == 200, response.json
    return [(x["subject"]["name"], x["school_cycle"], x["school_grade"])
            for x in response.json["items"]]


def lesson(client, data, teacher="ali", subject="french", cycle="PRIMAIRE", grade=3,  # noqa: F811
           headers=None):
    return client.post(LESSONS, headers=headers or data["as_admin"], json={
        "teacher_id": data[teacher], "subject_id": data[subject], "school_cycle": cycle,
        "school_grade": grade, "title": "Une leçon", "description": None})


def refused(response, status, code):
    assert (response.status_code, response.json["error"]) == (status, code), response.json


def set_active(owner, value):
    user = db.session.get(User, owner)
    user.is_active = value
    db.session.commit()


def user_of(model, record_id):
    return db.session.get(model, record_id).user_id


FRENCH_PRIMARY = [("French", "PRIMAIRE", g) for g in (3, 4, 5)]


def test_many_subjects_levels_and_teachers(client, data):  # noqa: F811
    english = new_subject(client, data, "Anglais", [("PRIMAIRE", 3), ("CEM", 1)])
    data["english"] = english
    qualify(data, category="GENERAL")
    qualify(data, "bea", category="ENGLISH")
    assert targets(client, data["as_ali"]) == [("Maths", "PRIMAIRE", g) for g in range(1, 6)]
    assert targets(client, data["as_bea"]) == [("Anglais", "PRIMAIRE", 3)]
    qualify(data, "sam")  # same rights in another hospital
    assert targets(client, data["as_sam"]) == FRENCH_PRIMARY
    qualify(data, cycle="CEM", category=None, subject="maths")
    assert targets(client, data["as_ali"]) == [("Maths", "CEM", 1), ("Maths", "CEM", 4)]
    qualify(data, cycle="LYCEE", category=None, subject="french")
    assert targets(client, data["as_ali"]) == [("French", "LYCEE", g) for g in (1, 2, 3)]


def test_duplicates_are_refused_and_nothing_is_half_saved(client, data):  # noqa: F811
    row = dict(teacher_id=data["ali"], subject_id=data["french"],
               school_cycle="PRIMAIRE", school_grade=3)
    db.session.add(TeacherSubjectAssignment(**row))
    db.session.commit()
    db.session.add(TeacherSubjectAssignment(**row))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()
    assert targets(client, data["as_ali"]) == []  # an old row grants nothing


@pytest.mark.parametrize("values", [
    {"school_cycle": "CEM", "school_grade": 5}, {"teacher_id": 999999}, {"subject_id": 999999}])
def test_database_constraints(client, data, values):  # noqa: F811
    row = {"teacher_id": data["ali"], "subject_id": data["french"],
           "school_cycle": "PRIMAIRE", "school_grade": 3, **values}
    db.session.add(TeacherSubjectAssignment(**row))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_invalid_requests(client, data):  # noqa: F811
    url = f"{TEACHERS}/{data['ali']}"
    empty = new_subject(client, data, "Sans niveau", [])
    for changes, code in (
            ({"teaching_cycle": None}, "invalid_request"),
            ({"teaching_cycle": "PRIMARY"}, "invalid_request"),
            ({"teacher_category": None}, "invalid_request"),
            ({"teacher_category": "ARABIC"}, "invalid_request"),
            ({"teaching_subject_id": data["maths"]}, "invalid_request"),
            ({"teaching_cycle": "CEM", "teaching_subject_id": data["maths"]}, "invalid_request"),
            ({"teaching_cycle": "CEM", "teacher_category": None}, "invalid_request"),
            ({"teaching_cycle": "CEM", "teacher_category": None,
              "teaching_subject_id": 999999}, "invalid_subject"),
            ({"teaching_cycle": "CEM", "teacher_category": None,
              "teaching_subject_id": empty}, "level_unsupported")):
        response = client.put(url, headers=data["as_admin"], json=teacher_body(data, **changes))
        refused(response, 400, code)
    db.session.expire_all()
    assert record(data, "ali").teaching_cycle is None


def test_inactive_teacher_hospital_subject_and_missing_hospital(client, data):  # noqa: F811
    for teacher in ("ali", "bea", "off"):
        qualify(data, teacher)
    refused(lesson(client, data, "off"), 400, "teacher_inactive")

    north = user_of(Hospital, data["north"])
    set_active(north, False)
    refused(lesson(client, data), 400, "hospital_inactive")
    set_active(north, True)

    record(data, "bea").hospital_id = None
    db.session.commit()
    refused(lesson(client, data, "bea"), 400, "hospital_inactive")

    db.session.get(Subject, data["french"]).is_active = False
    db.session.commit()
    refused(lesson(client, data), 400, "invalid_subject")


def test_lifecycle_keeps_assignments_and_reports_why(client, data):  # noqa: F811
    qualify(data)
    set_active(user_of(Hospital, data["north"]), False)
    refused(client.get(TARGETS, headers=data["as_ali"]), 403, "hospital_inactive")
    set_active(user_of(Hospital, data["north"]), True)

    subject = db.session.get(Subject, data["french"])
    subject.is_active = False
    db.session.commit()
    assert targets(client, data["as_ali"]) == []
    subject.is_active = True
    db.session.commit()
    assert targets(client, data["as_ali"]) == FRENCH_PRIMARY

    # Removing a level in the subject editor removes the right to teach it.
    response = client.put(f"{API}/admin/subjects/{data['french']}", headers=data["as_admin"],
                          json={"name": "French", "description": None,
                                "levels": [level("PRIMAIRE", 4)]})
    assert response.status_code == 200, response.json
    assert targets(client, data["as_ali"]) == [("French", "PRIMAIRE", 4)]
    refused(lesson(client, data), 400, "level_unsupported")


def test_reassigned_teacher_takes_the_assignments(client, data):  # noqa: F811
    qualify(data)
    record(data, "ali").hospital_id = data["south"]
    db.session.commit()
    assert targets(client, data["as_ali"]) == FRENCH_PRIMARY
    found = client.get(f"{API}/hospital/teachers", headers=data["as_south"]).json["items"]
    assert data["ali"] in [x["id"] for x in found]


def test_edit_and_delete(client, data):  # noqa: F811
    url = f"{TEACHERS}/{data['ali']}"
    changed = client.put(url, headers=data["as_admin"], json=teacher_body(data))
    assert changed.status_code == 200, changed.json
    assert targets(client, data["as_ali"]) == FRENCH_PRIMARY
    body = teacher_body(data, teaching_cycle="CEM", teacher_category=None,
                        teaching_subject_id=data["maths"])
    changed = client.put(url, headers=data["as_admin"], json=body).json
    assert changed["teaching_subject"] == {"id": data["maths"], "name": "Maths"}
    assert changed["teacher_category"] is None
    assert targets(client, data["as_ali"]) == [("Maths", "CEM", 1), ("Maths", "CEM", 4)]
    # A subject deactivated since may be kept, but not newly chosen.
    db.session.get(Subject, data["maths"]).is_active = False
    db.session.commit()
    assert client.put(url, headers=data["as_admin"], json=body).status_code == 200
    refused(client.put(f"{TEACHERS}/{data['bea']}", headers=data["as_admin"], json=teacher_body(
        data, "bea", teaching_cycle="CEM", teacher_category=None,
        teaching_subject_id=data["maths"])), 400, "invalid_subject")


@pytest.mark.parametrize("name", ["French", "Français", "Anglais", "English",
                                  "اللغة الفرنسية", "الإنجليزية"])
def test_filters(client, data, name):  # noqa: F811
    """French and English are recognised by name and start in 3AP."""
    subject = db.session.query(Subject).filter_by(name_key="french").one()
    if name != "French":
        db.session.delete(subject)
        db.session.commit()
        response = client.post(f"{API}/admin/subjects", headers=data["as_admin"], json={
            "name": name, "description": None, "levels": [level("PRIMAIRE", 2)]})
        refused(response, 400, "language_level")
        data["french"] = new_subject(client, data, name, [("PRIMAIRE", 3)])
        subject = db.session.get(Subject, data["french"])
    assert subject.language in ("FRENCH", "ENGLISH")
    qualify(data, category="GENERAL")
    assert name not in {x[0] for x in targets(client, data["as_ali"])}
    # Even a stray 1AP or 2AP level never opens the language to anyone.
    db.session.add(SubjectLevel(subject_id=subject.id, school_cycle="PRIMAIRE", school_grade=1))
    db.session.commit()
    qualify(data, category=subject.language)
    assert 1 not in {x[2] for x in targets(client, data["as_ali"])}
    # Renaming does not hand the language to general teachers.
    subject.name, subject.name_key = "Autre", "autre"
    db.session.commit()
    qualify(data, category="GENERAL")
    assert "Autre" not in {x[0] for x in targets(client, data["as_ali"])}


def test_hospital_sees_only_its_own_teachers(client, data):  # noqa: F811
    qualify(data)
    qualify(data, "sam", category="GENERAL")
    url = f"{API}/hospital/teachers"
    found = client.get(url, headers=data["as_north"],
                       query_string={"hospital_id": data["south"]}).json["items"]
    assert data["sam"] not in [x["id"] for x in found]
    mine, = [x for x in found if x["id"] == data["ali"]]
    assert (mine["teaching_cycle"], mine["teacher_category"]) == ("PRIMAIRE", "FRENCH")
    refused(client.get(f"{url}/{data['sam']}", headers=data["as_north"]), 404, "not_found")
    assert client.put(f"{url}/{data['ali']}", headers=data["as_north"],
                      json={}).status_code == 405


def test_teacher_sees_only_their_own(client, data):  # noqa: F811
    qualify(data)
    qualify(data, "bea", category="GENERAL")
    response = client.get(TARGETS, headers=data["as_ali"],
                          query_string={"teacher_id": data["bea"]})
    assert {x["subject"]["name"] for x in response.json["items"]} == {"French"}
    assert client.post(TARGETS, headers=data["as_ali"], json={}).status_code == 405


def test_roles_and_anonymous(client, data):  # noqa: F811
    child = auth(client, username="amine")
    allowed = {f"{TEACHERS}/{data['ali']}/teaching-targets": "as_admin", TARGETS: "as_ali"}
    for url, owner in allowed.items():
        assert client.get(url).status_code == 401
        assert client.get(url, headers=child).status_code == 403
        for other in {"as_admin", "as_north", "as_ali"} - {owner}:
            assert client.get(url, headers=data[other]).status_code == 403
    # The per-level assignment routes are gone for everyone.
    for url in ("admin/assignments", "hospital/assignments", "teacher/assignments"):
        assert client.post(f"{API}/{url}", headers=data["as_admin"], json={}).status_code == 404


def test_groups_are_independent(client, data):  # noqa: F811
    qualify(data)
    before = targets(client, data["as_ali"])
    group = make(client, data)  # a group needs no qualification
    assert assign(client, data, "amine", group).status_code == 200
    assert targets(client, data["as_ali"]) == before
    qualify(data, "bea", category="GENERAL")  # no group, same rights as with one
    assert targets(client, data["as_bea"])
    assert db.session.query(StudyGroup).count() == 1


@pytest.mark.parametrize("what", ["teacher", "hospital", "subject"])
def test_a_deactivation_waits_for_an_assignment_being_saved(app, client, data, what):  # noqa: F811
    """Now: a deactivation waits for a lesson that is being authorised and saved."""
    qualify(data)
    url, key = {"teacher": (TEACHERS, "ali"), "hospital": (f"{API}/admin/hospitals", "north"),
                "subject": (f"{API}/admin/subjects", "french")}[what]
    record_id, admin, ids = data[key], data["as_admin"], dict(data)

    def save(http):
        return lesson(http, ids)

    def deactivate(http):
        return http.patch(f"{url}/{record_id}/status", headers=admin, json={"is_active": False})

    db.session.rollback()  # keep no transaction open in the test's own session
    with paused(app, save, "commit") as (first, release):
        other = Request(app, deactivate)
        other.join(BLOCKED)
        assert other.is_alive(), "the deactivation did not wait"
        release.set()
    assert first.result().status_code == 201, first.result().json
    assert other.result().status_code == 200
