"""1AP and 2AP work like every other grade, for all three roles."""
import pytest

from app.extensions import db
from app.models import ChildProfile, StudyGroup
from test_assignments import data, level, lesson, qualify, refused, targets  # noqa: F401
from test_groups import API, CHILDREN, GROUPS, assign, auth, body, client, make, world  # noqa: F401

SUBJECTS = f"{API}/admin/subjects"


@pytest.mark.parametrize("grade", [1, 2])
def test_admin_hospital_and_teacher_workflow(client, data, grade):  # noqa: F811
    admin, hospital = data["as_admin"], data["as_north"]
    teacher = auth(client, email="ali@example.test")

    made = client.post(SUBJECTS, headers=admin, json={
        "name": "Arabe", "description": None, "levels": [level("PRIMAIRE", grade)]})
    assert made.status_code == 201, made.json
    data["arabic"] = made.json["id"]
    qualify(data, category="GENERAL")
    assert ("Arabe", "PRIMAIRE", grade) in targets(client, teacher)
    written = lesson(client, data, subject="arabic", grade=grade)
    assert written.status_code == 201, written.json
    refused(lesson(client, data, subject="french", grade=grade), 400, "level_unsupported")

    child = client.post(CHILDREN, headers=hospital, json={
        "full_name": "Petit", "username": "petit", "school_cycle": "PRIMAIRE",
        "school_grade": grade, "temporary_password": "a-long-password",
        "guardian_consent": True})
    assert child.status_code == 201, child.json
    data["petit"] = child.json["id"]
    group = make(client, data, grade=grade)
    assert assign(client, data, "petit", group).status_code == 200
    # A child of another grade still cannot join.
    assert assign(client, data, "amine", group).status_code == 409

    seen = client.get(f"{API}/teacher/groups/{group}", headers=teacher)
    assert seen.status_code == 200, seen.json
    assert "Petit" in seen.get_data(as_text=True)
    found = client.get(f"{CHILDREN}?cycle=PRIMAIRE&grade={grade}", headers=hospital).json
    assert found["total"] == 1

    for url, headers in ((f"{API}/hospital/statistics", hospital),
                         (f"{API}/admin/statistics", admin)):
        response = client.get(url, headers=headers)
        assert response.status_code == 200, response.json
        rows = {(r["school_cycle"], r["grade"]): r["children"]
                for r in response.json["children_by_grade"]}
        assert rows[("PRIMAIRE", grade)] == 1
        assert [g for c, g in rows if c == "PRIMAIRE"] == [1, 2, 3, 4, 5]


def test_records_saved_earlier_are_usable_without_copies(client, data):  # noqa: F811
    child = db.session.get(ChildProfile, data["amine"])
    child.school_grade = 2
    group = StudyGroup(hospital_id=child.hospital_id, teacher_id=data["ali"], name="Ancien",
                       name_key="ancien", school_cycle="PRIMAIRE", school_grade=2)
    db.session.add(group)
    db.session.commit()
    group_id = group.id
    counts = (ChildProfile.query.count(), StudyGroup.query.count())

    assert assign(client, data, "amine", group_id).status_code == 200
    assert client.put(f"{GROUPS}/{group_id}", headers=data["as_north"],
                      json=body(data, name="Ancien B", grade=2)).status_code == 200
    assert (ChildProfile.query.count(), StudyGroup.query.count()) == counts
