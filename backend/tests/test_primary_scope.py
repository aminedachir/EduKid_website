"""Primary school is 3AP to 5AP: 1AP and 2AP are refused, earlier records are kept."""
import pytest

from app.extensions import db
from app.models import (ChildProfile, StudyGroup, Subject, SubjectLevel, TeacherProfile,
                        TeacherSubjectAssignment)
from test_assignments import ADMIN, add, data, level, refused  # noqa: F401
from test_groups import API, CHILDREN, GROUPS, assign, body, client, make, world  # noqa: F401

SUBJECTS = f"{API}/admin/subjects"


def child_changes(grade, name="Amine"):
    return {"full_name": name, "username": "amine", "school_cycle": "PRIMAIRE",
            "school_grade": grade, "date_of_birth": None}


@pytest.mark.parametrize("grade", [1, 2])
def test_new_values_are_refused(client, data, grade):  # noqa: F811
    hospital = data["as_north"]
    new_child = {**child_changes(grade), "username": "nouveau",
                 "temporary_password": "a-long-password", "guardian_consent": True}
    refused(client.post(CHILDREN, headers=hospital, json=new_child), 400, "level_unsupported")
    refused(client.put(f"{CHILDREN}/{data['amine']}", headers=hospital,
                       json=child_changes(grade)), 400, "level_unsupported")
    refused(client.post(GROUPS, headers=hospital, json=body(data, grade=grade)),
            400, "level_unsupported")
    group = make(client, data)
    refused(client.put(f"{GROUPS}/{group}", headers=hospital, json=body(data, grade=grade)),
            400, "level_unsupported")
    subject = {"name": "Arabe", "description": None, "levels": [level("PRIMAIRE", grade)]}
    refused(client.post(SUBJECTS, headers=data["as_admin"], json=subject),
            400, "level_unsupported")
    refused(client.put(f"{SUBJECTS}/{data['french']}", headers=data["as_admin"],
                       json={**subject, "name": "Langue A"}), 400, "level_unsupported")
    refused(add(client, data, levels=[("PRIMAIRE", grade)]), 400, "level_unsupported")
    assert ChildProfile.query.filter_by(school_grade=grade).count() == 0
    assert StudyGroup.query.filter_by(school_grade=grade).count() == 0


def test_earlier_records_are_kept_and_can_be_saved(client, data):  # noqa: F811
    hospital, admin = data["as_north"], data["as_admin"]
    # Records as an earlier version could have saved them.
    child = db.session.get(ChildProfile, data["amine"])
    child.school_grade = 2
    group = StudyGroup(hospital_id=child.hospital_id, teacher_id=data["ali"], name="Ancien",
                       name_key="ancien", school_cycle="PRIMAIRE", school_grade=2)
    subject = db.session.get(Subject, data["french"])
    subject.levels.append(SubjectLevel(school_cycle="PRIMAIRE", school_grade=2))
    assignment = TeacherSubjectAssignment(
        teacher_id=data["ali"], subject_id=subject.id, school_cycle="PRIMAIRE", school_grade=2)
    db.session.add_all([group, assignment])
    db.session.commit()
    group_id, assignment_id = group.id, assignment.id

    response = client.put(f"{CHILDREN}/{data['amine']}", headers=hospital,
                          json=child_changes(2, "Amine B"))
    assert response.status_code == 200, response.json
    assert assign(client, data, "amine", group_id).status_code == 200
    assert client.put(f"{GROUPS}/{group_id}", headers=hospital,
                      json=body(data, name="Ancien B", grade=2)).status_code == 200
    levels = client.get(f"{SUBJECTS}/{data['french']}", headers=admin).json["levels"]
    assert client.put(f"{SUBJECTS}/{data['french']}", headers=admin, json={
        "name": "Langue B", "description": None, "levels": levels}).status_code == 200
    same = {"subject_id": data["french"], "school_cycle": "PRIMAIRE", "school_grade": 2}
    assert client.put(f"{ADMIN}/{assignment_id}", headers=admin, json=same).status_code == 200
    # Another subject at the old level would be a new value.
    refused(client.put(f"{ADMIN}/{assignment_id}", headers=admin,
                       json={**same, "subject_id": data["maths"]}), 400, "level_unsupported")
    refused(add(client, data, teacher="bea", levels=[("PRIMAIRE", 2)]), 400, "level_unsupported")

    rows = client.get(f"{API}/hospital/statistics", headers=hospital).json["children_by_grade"]
    assert [row["grade"] for row in rows if row["school_cycle"] == "PRIMAIRE"] == [2, 3, 4, 5]
    assert db.session.get(TeacherProfile, data["ali"]) is not None
