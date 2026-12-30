"""Teacher subject assignments: rules, lifecycle, isolation and roles."""
import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (Hospital, StudyGroup, Subject, SubjectLevel, TeacherProfile,
                        TeacherSubjectAssignment, User)
from test_group_concurrency import BLOCKED, Request, paused
from test_groups import API, assign, auth, client, make, world  # noqa: F401

ADMIN = f"{API}/admin/assignments"
HOSPITAL = f"{API}/hospital/assignments"
TEACHER = f"{API}/teacher/assignments"


def level(cycle, grade):
    return {"school_cycle": cycle, "school_grade": grade}


@pytest.fixture
def data(client, world):  # noqa: F811
    for key, name in (("french", "Langue A"), ("maths", "Maths")):
        response = client.post(f"{API}/admin/subjects", headers=world["as_admin"], json={
            "name": name, "description": None,
            "levels": [level("PRIMAIRE", g) for g in (3, 4, 5)] + [level("CEM", 1)]})
        assert response.status_code == 201, response.json
        world[key] = response.json["id"]
    return world


def add(client, data, teacher="ali", subject="french", levels=(("PRIMAIRE", 3),),  # noqa: F811
        headers="as_admin"):
    return client.post(ADMIN, headers=data[headers], json={
        "teacher_id": data[teacher], "subject_id": data[subject],
        "levels": [level(*x) for x in levels]})


def ok(client, data, **kwargs):  # noqa: F811
    response = add(client, data, **kwargs)
    assert response.status_code == 201, response.json
    return response.json["items"]


def listed(client, headers, url=ADMIN, **query):  # noqa: F811
    response = client.get(url, headers=headers, query_string=query)
    assert response.status_code == 200, response.json
    return response.json["items"]


def refused(response, status, code):
    assert (response.status_code, response.json["error"]) == (status, code), response.json


def set_active(owner, value):
    user = db.session.get(User, owner)
    user.is_active = value
    db.session.commit()


def user_of(model, record_id):
    return db.session.get(model, record_id).user_id


def test_many_subjects_levels_and_teachers(client, data):  # noqa: F811
    made = ok(client, data, levels=[("CEM", 1), ("PRIMAIRE", 4), ("PRIMAIRE", 3),
                                    ("PRIMAIRE", 3)])
    assert [(x["school_cycle"], x["school_grade"]) for x in made] == [
        ("PRIMAIRE", 3), ("PRIMAIRE", 4), ("CEM", 1)]
    assert made[0]["teacher"]["full_name"] == "ali" and made[0]["issues"] == []
    assert made[0]["hospital"]["institution_name"] == "CHU north"
    ok(client, data, subject="maths")
    ok(client, data, teacher="bea")  # same subject and level as ali
    assert len(listed(client, data["as_admin"])) == 5


def test_duplicates_are_refused_and_nothing_is_half_saved(client, data):  # noqa: F811
    ok(client, data)
    refused(add(client, data, levels=[("PRIMAIRE", 4), ("PRIMAIRE", 3)]),
            409, "assignment_exists")
    assert len(listed(client, data["as_admin"])) == 1
    db.session.add(TeacherSubjectAssignment(
        teacher_id=data["ali"], subject_id=data["french"],
        school_cycle="PRIMAIRE", school_grade=3))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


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
    refused(add(client, data, levels=[("PRIMAIRE", 1)]), 400, "level_unsupported")
    refused(add(client, data, levels=[("PRIMAIRE", 3), ("LYCEE", 1)]), 400, "level_unsupported")
    refused(add(client, data, levels=[("CEM", 5)]), 400, "invalid_request")
    refused(add(client, data, levels=[]), 400, "invalid_request")
    data["ghost"] = 999999
    refused(add(client, data, teacher="ghost"), 400, "invalid_teacher")
    refused(add(client, data, subject="ghost"), 400, "invalid_subject")
    assert listed(client, data["as_admin"]) == []


def test_inactive_teacher_hospital_subject_and_missing_hospital(client, data):  # noqa: F811
    refused(add(client, data, teacher="off"), 400, "teacher_inactive")

    north = user_of(Hospital, data["north"])
    set_active(north, False)
    refused(add(client, data), 400, "hospital_inactive")
    set_active(north, True)

    teacher = db.session.get(TeacherProfile, data["bea"])
    teacher.hospital_id = None
    db.session.commit()
    refused(add(client, data, teacher="bea"), 400, "hospital_inactive")

    db.session.get(Subject, data["french"]).is_active = False
    db.session.commit()
    refused(add(client, data), 400, "invalid_subject")


def test_lifecycle_keeps_assignments_and_reports_why(client, data):  # noqa: F811
    item = ok(client, data)[0]

    def issues():
        return listed(client, data["as_admin"])[0]["issues"]

    set_active(user_of(TeacherProfile, data["ali"]), False)
    assert issues() == ["teacher_inactive"]
    set_active(user_of(TeacherProfile, data["ali"]), True)
    set_active(user_of(Hospital, data["north"]), False)
    assert issues() == ["hospital_inactive"]
    refused(client.get(TEACHER, headers=data["as_ali"]), 403, "hospital_inactive")
    set_active(user_of(Hospital, data["north"]), True)

    subject = db.session.get(Subject, data["french"])
    subject.is_active = False
    db.session.commit()
    assert issues() == ["subject_inactive"]
    assert listed(client, data["as_ali"], TEACHER)[0]["issues"] == ["subject_inactive"]
    subject.is_active = True
    db.session.commit()

    # Removing the level through the existing subject editor still works.
    response = client.put(f"{API}/admin/subjects/{data['french']}", headers=data["as_admin"],
                          json={"name": "Langue A", "description": None,
                                "levels": [level("CEM", 1)]})
    assert response.status_code == 200, response.json
    assert issues() == ["level_unsupported"]
    # An unchanged save is accepted, a change to another unsupported level is not.
    url = f"{ADMIN}/{item['id']}"
    body = {"subject_id": data["french"], **level("PRIMAIRE", 3)}
    assert client.put(url, headers=data["as_admin"], json=body).status_code == 200
    refused(client.put(url, headers=data["as_admin"], json={**body, **level("PRIMAIRE", 4)}),
            400, "level_unsupported")
    assert client.delete(url, headers=data["as_admin"]).status_code == 204


def test_reassigned_teacher_takes_the_assignments(client, data):  # noqa: F811
    ok(client, data)
    db.session.get(TeacherProfile, data["ali"]).hospital_id = data["south"]
    db.session.commit()
    assert listed(client, data["as_north"], HOSPITAL) == []
    assert len(listed(client, data["as_south"], HOSPITAL)) == 1
    assert len(listed(client, data["as_ali"], TEACHER)) == 1


def test_edit_and_delete(client, data):  # noqa: F811
    first, second = ok(client, data, levels=[("PRIMAIRE", 3), ("PRIMAIRE", 4)])
    url = f"{ADMIN}/{first['id']}"
    body = {"subject_id": data["maths"], **level("CEM", 1)}
    changed = client.put(url, headers=data["as_admin"], json=body).json
    assert changed["subject"]["name"] == "Maths" and changed["school_cycle"] == "CEM"
    refused(client.put(url, headers=data["as_admin"], json={
        "subject_id": data["french"], **level("PRIMAIRE", 4)}), 409, "assignment_exists")
    refused(client.put(url, headers=data["as_admin"], json={**body, "teacher_id": data["bea"]}),
            400, "invalid_request")
    assert client.delete(url, headers=data["as_admin"]).status_code == 204
    refused(client.delete(url, headers=data["as_admin"]), 404, "not_found")
    refused(client.put(url, headers=data["as_admin"], json=body), 404, "not_found")
    assert [x["id"] for x in listed(client, data["as_admin"])] == [second["id"]]


def test_filters(client, data):  # noqa: F811
    ok(client, data, levels=[("PRIMAIRE", 3), ("CEM", 1)])
    ok(client, data, teacher="sam", subject="maths", levels=[("PRIMAIRE", 4)])

    def count(**query):
        return len(listed(client, data["as_admin"], **query))

    assert count(q="ALI") == 2 and count(q="sam@example") == 1 and count(q="nobody") == 0
    assert count(teacher_id=data["sam"]) == 1 and count(subject_id=data["french"]) == 2
    assert count(cycle="PRIMAIRE") == 2 and count(grade=1) == 1
    assert count(cycle="PRIMAIRE", grade=4, q="sam") == 1
    refused(client.get(ADMIN, headers=data["as_admin"], query_string={"cycle": "X"}),
            400, "invalid_request")


def test_hospital_sees_only_its_own_teachers(client, data):  # noqa: F811
    ok(client, data)
    ok(client, data, teacher="sam", subject="maths")
    north = data["as_north"]
    assert [x["teacher"]["full_name"] for x in listed(client, north, HOSPITAL)] == ["ali"]
    assert listed(client, north, HOSPITAL, teacher_id=data["sam"]) == []
    assert listed(client, north, HOSPITAL, q="sam") == []
    # Parameters cannot widen the scope.
    assert len(listed(client, north, HOSPITAL, hospital_id=data["south"])) == 1
    assert client.post(HOSPITAL, headers=north, json={}).status_code == 405
    assert client.delete(f"{HOSPITAL}/1", headers=north).status_code == 404


def test_teacher_sees_only_their_own(client, data):  # noqa: F811
    ok(client, data)
    ok(client, data, teacher="bea", subject="maths")
    mine = listed(client, data["as_ali"], TEACHER, teacher_id=data["bea"])
    assert [x["subject"]["name"] for x in mine] == ["Langue A"]
    assert "teacher" not in mine[0] and "hospital" not in mine[0]
    assert client.post(TEACHER, headers=data["as_ali"], json={}).status_code == 405


def test_roles_and_anonymous(client, data):  # noqa: F811
    item = ok(client, data)[0]
    child = auth(client, username="amine")
    allowed = {ADMIN: "as_admin", HOSPITAL: "as_north", TEACHER: "as_ali"}
    for url, owner in allowed.items():
        assert client.get(url).status_code == 401
        assert client.get(url, headers=child).status_code == 403
        for other in set(allowed.values()) - {owner}:
            assert client.get(url, headers=data[other]).status_code == 403
    for headers in (child, data["as_north"], data["as_ali"]):
        assert add(client, {**data, "x": headers}, headers="x").status_code == 403
        assert client.put(f"{ADMIN}/{item['id']}", headers=headers, json={}).status_code == 403
        assert client.delete(f"{ADMIN}/{item['id']}", headers=headers).status_code == 403
    assert client.delete(f"{ADMIN}/{item['id']}").status_code == 401


def test_groups_are_independent(client, data):  # noqa: F811
    group = make(client, data)  # a group needs no assignment
    assert assign(client, data, "amine", group).status_code == 200
    before = db.session.query(StudyGroup).count()
    item = ok(client, data, teacher="bea")[0]
    ok(client, data)
    client.delete(f"{ADMIN}/{item['id']}", headers=data["as_admin"])
    assert db.session.query(StudyGroup).count() == before == 1
    assert client.get(f"{API}/teacher/groups", headers=data["as_ali"]).json["items"][0][
        "children_count"] == 1
    assert db.session.query(SubjectLevel).count() > 0


@pytest.mark.parametrize("what", ["teacher", "hospital", "subject"])
def test_a_deactivation_waits_for_an_assignment_being_saved(app, client, data, what):  # noqa: F811
    url, key = {
        "teacher": (f"{API}/admin/teachers", "ali"),
        "hospital": (f"{API}/admin/hospitals", "north"),
        "subject": (f"{API}/admin/subjects", "french")}[what]

    record = data[key]

    def save(http):
        return add(http, data)

    def deactivate(http):
        return http.patch(f"{url}/{record}/status", headers=data["as_admin"],
                          json={"is_active": False})

    db.session.rollback()  # keep no transaction open in the test's own session
    with paused(app, save, "commit") as (first, release):
        other = Request(app, deactivate)
        other.join(BLOCKED)
        assert other.is_alive(), "the deactivation did not wait"
        release.set()
    assert first.result().status_code == 201
    assert other.result().status_code == 200
    db.session.rollback()
    assert listed(client, data["as_admin"])[0]["issues"] == [f"{what}_inactive"]
