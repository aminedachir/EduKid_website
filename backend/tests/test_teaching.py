"""Teaching rules end to end: lesson formats, child access, progress, files and migration."""
import io

import pytest
from flask_migrate import upgrade
from sqlalchemy import text

from app.extensions import db
from app.models import ChildProfile, Subject, TeacherProfile
from conftest import MIGRATIONS
from test_assignments import data, new_subject, qualify, refused, set_active, user_of  # noqa: F401
from test_groups import API, auth, client, world  # noqa: F401
from test_migration import old_app, safe_upgrade  # noqa: F401

TEACHER = f"{API}/teacher/lessons"
CHILD = f"{API}/child"
PDF = b"%PDF-1.4\n%test\n"
BLOCKS = [{"type": "paragraph", "text": "Bonjour"}]
VIDEO = {"kind": "video", "name": "Video", "url": "https://example.test/v"}


def write(client, data, teacher="ali", subject="french", cycle="PRIMAIRE", grade=3,  # noqa: F811
          **extra):
    response = client.post(TEACHER, headers=data[f"as_{teacher}"], json={
        "subject_id": data[subject], "school_cycle": cycle, "school_grade": grade,
        "title": f"{teacher} {cycle} {grade}", "description": None, **extra})
    assert response.status_code == 201, response.json
    return response.json["id"]


def publish(client, data, lesson, teacher="ali"):  # noqa: F811
    return client.post(f"{TEACHER}/{lesson}/publish", headers=data[f"as_{teacher}"])


def put_text(client, data, lesson, blocks=BLOCKS):  # noqa: F811
    return client.put(f"{TEACHER}/{lesson}/content", headers=data["as_ali"],
                      json={"blocks": blocks})


def put_pdf(client, data, lesson):  # noqa: F811
    return client.post(f"{TEACHER}/{lesson}/resources", headers=data["as_ali"],
                       content_type="multipart/form-data",
                       data={"name": "Fiche", "file": (io.BytesIO(PDF), "a.pdf")})


def put_video(client, data, lesson):  # noqa: F811
    return client.post(f"{TEACHER}/{lesson}/resources", headers=data["as_ali"], json=VIDEO)


def seen(client, headers):  # noqa: F811
    response = client.get(f"{CHILD}/lessons", headers=headers, query_string={"per_page": 100})
    assert response.status_code == 200, response.json
    return {item["id"] for item in response.json["items"]}


def child_at(client, data, name, cycle, grade):  # noqa: F811
    child = db.session.get(ChildProfile, data[name])
    child.school_cycle, child.school_grade = cycle, grade
    db.session.commit()
    return auth(client, username=name)


@pytest.mark.parametrize("category, subject, grades", [
    ("GENERAL", "maths", [1, 2, 3, 4, 5]), ("FRENCH", "french", [3, 4, 5]),
    ("ENGLISH", "english", [3, 4, 5])])
def test_primary_rules_apply_to_writing_and_reading(client, data, category, subject,  # noqa: F811
                                                    grades):
    data["english"] = new_subject(client, data, "English",
                                  [("PRIMAIRE", g) for g in (3, 4, 5)] + [("CEM", 1)])
    qualify(data, category=category)
    for grade in range(1, 6):
        for name in ("french", "english", "maths"):
            response = client.post(TEACHER, headers=data["as_ali"], json={
                "subject_id": data[name], "school_cycle": "PRIMAIRE", "school_grade": grade,
                "title": "x", "description": None})
            assert (response.status_code == 201) is (name == subject and grade in grades), (
                name, grade, response.json)
            if response.status_code != 201:
                assert response.json["error"] in ("not_assigned", "level_unsupported")
                continue
            lesson = response.json["id"]
            assert publish(client, data, lesson).status_code == 200
            child = child_at(client, data, "amine", "PRIMAIRE", grade)
            assert lesson in seen(client, child)


@pytest.mark.parametrize("cycle, grades", [("CEM", [1, 2, 3, 4]), ("LYCEE", [1, 2, 3])])
def test_secondary_teachers_have_one_subject_across_the_cycle(client, data, cycle,  # noqa: F811
                                                              grades):
    data["physics"] = new_subject(client, data, "Physique",
                                  [("PRIMAIRE", 3)] + [(cycle, g) for g in grades])
    qualify(data, cycle=cycle, category=None, subject="physics")
    for grade in grades:
        lesson = write(client, data, subject="physics", cycle=cycle, grade=grade)
        assert publish(client, data, lesson).status_code == 200
        assert seen(client, child_at(client, data, "amine", cycle, grade)) == {lesson}
    for subject, other_cycle, grade in (("french", cycle, 1), ("physics", "PRIMAIRE", 3)):
        refused(client.post(TEACHER, headers=data["as_ali"], json={
            "subject_id": data[subject], "school_cycle": other_cycle, "school_grade": grade,
            "title": "x", "description": None}), 403, "not_assigned")


def test_child_sees_only_eligible_published_lessons_of_their_hospital(client, data):  # noqa: F811
    qualify(data)
    qualify(data, "bea", category="GENERAL")
    qualify(data, "sam")  # the other hospital
    french = write(client, data)
    draft = write(client, data)
    maths = write(client, data, "bea", "maths")
    other_grade = write(client, data, grade=4)
    foreign = write(client, data, "sam")
    for lesson, teacher in ((french, "ali"), (maths, "bea"), (other_grade, "ali"),
                            (foreign, "sam")):
        assert publish(client, data, lesson, teacher).status_code == 200
    put_text(client, data, french)
    child = auth(client, username="amine")  # 3AP, north, no group

    assert seen(client, child) == {french, maths}
    assert seen(client, auth(client, username="sara")) == {foreign}
    for hidden in (draft, other_grade, foreign):
        for method, path in (("get", ""), ("get", "/content"), ("post", "/complete")):
            response = getattr(client, method)(f"{CHILD}/lessons/{hidden}{path}", headers=child)
            refused(response, 404, "not_found")
    assert client.get(f"{CHILD}/lessons/{french}/content", headers=child).json["blocks"] == BLOCKS

    set_active(user_of(TeacherProfile, data["ali"]), False)
    assert seen(client, child) == {maths}
    set_active(user_of(TeacherProfile, data["ali"]), True)
    db.session.get(Subject, data["maths"]).is_active = False
    db.session.commit()
    assert seen(client, child) == {french}
    client.post(f"{TEACHER}/{french}/archive", headers=data["as_ali"])
    assert seen(client, child) == set()


def test_files_are_private(client, data):  # noqa: F811
    qualify(data)
    qualify(data, "bea")
    qualify(data, "sam")
    lesson = write(client, data, content_format="pdf")
    resource = put_pdf(client, data, lesson).json["resources"][0]["id"]
    url = f"{CHILD}/lessons/{lesson}/resources/{resource}/file"
    amine, sara = auth(client, username="amine"), auth(client, username="sara")

    refused(client.get(url, headers=amine), 404, "not_found")  # still a draft
    assert publish(client, data, lesson).status_code == 200
    response = client.get(url, headers=amine)
    assert response.data == PDF and response.headers["X-Content-Type-Options"] == "nosniff"
    assert client.get(url).status_code == 401
    refused(client.get(url, headers=sara), 404, "not_found")
    for teacher in ("bea", "sam"):
        refused(client.get(f"{TEACHER}/{lesson}/resources/{resource}/file",
                           headers=data[f"as_{teacher}"]), 404, "not_found")
    assert client.get(url, headers=data["as_north"]).status_code == 403


@pytest.mark.parametrize("wanted, add, others", [
    ("text", put_text, [put_pdf, put_video]), ("pdf", put_pdf, [put_text, put_video]),
    ("video", put_video, [put_text, put_pdf])])
def test_each_format_holds_and_publishes_its_own_content(client, data, wanted, add,  # noqa: F811
                                                         others):
    qualify(data)
    lesson = write(client, data, content_format=wanted)
    refused(publish(client, data, lesson), 409, "content_missing")
    for other in others:
        refused(other(client, data, lesson), 409, "format_conflict")
    assert add(client, data, lesson).status_code in (200, 201)
    assert publish(client, data, lesson).status_code == 200

    url = f"{TEACHER}/{lesson}"
    body = {"subject_id": data["french"], "school_cycle": "PRIMAIRE", "school_grade": 3,
            "title": "Nouveau", "description": None, "display_order": 0}
    assert client.put(url, headers=data["as_ali"], json=body).json["content_format"] == wanted
    other_format = "pdf" if wanted != "pdf" else "text"
    refused(client.put(url, headers=data["as_ali"],
                       json={**body, "content_format": other_format}), 409, "format_conflict")
    # A published lesson cannot be emptied.
    if wanted == "text":
        refused(put_text(client, data, lesson, []), 409, "content_missing")
    else:
        resource = client.get(f"{url}/content", headers=data["as_ali"]).json["resources"][0]
        refused(client.delete(f"{url}/resources/{resource['id']}", headers=data["as_ali"]),
                409, "content_missing")
    child = auth(client, username="amine")
    assert client.get(f"{CHILD}/lessons/{lesson}/content", headers=child).status_code == 200


def test_progress(client, data):  # noqa: F811
    qualify(data)
    first, second = write(client, data), write(client, data)
    for lesson in (first, second):
        publish(client, data, lesson)
    child = auth(client, username="amine")

    def summary():
        found = client.get(f"{CHILD}/progress/summary", headers=child).json
        return tuple(found[k] for k in ("total", "completed", "in_progress", "percentage"))

    assert summary() == (2, 0, 0, 0)
    assert client.get(f"{CHILD}/lessons/{first}", headers=child).json["progress_status"] == (
        "IN_PROGRESS")
    assert summary() == (2, 0, 1, 0)
    for _ in range(2):  # repeating is harmless
        assert client.post(f"{CHILD}/lessons/{first}/complete", headers=child).status_code == 200
    assert summary() == (2, 1, 0, 50)
    client.get(f"{CHILD}/lessons/{first}", headers=child)  # reopening keeps it completed
    assert summary() == (2, 1, 0, 50)
    listed = client.get(f"{CHILD}/progress", headers=child).json
    assert listed["total"] == 1
    # Another child has their own progress.
    lina = auth(client, username="lina")
    assert client.get(f"{CHILD}/progress", headers=lina).json["total"] == 0

    qualify(data, category="ENGLISH")  # hidden, but the progress is kept
    assert summary() == (0, 0, 0, 0)
    qualify(data)
    assert summary() == (2, 1, 0, 50)


@pytest.mark.parametrize("assigned, expected", [
    ([("PRIMAIRE", 3, "french")], ("PRIMAIRE", "FRENCH", None)),
    ([("PRIMAIRE", 3, "maths")], ("PRIMAIRE", "GENERAL", None)),
    ([("CEM", 1, "maths"), ("CEM", 2, "maths")], ("CEM", None, 60)),
    ([("PRIMAIRE", 3, "french"), ("PRIMAIRE", 3, "maths")], (None, None, None)),
    ([("CEM", 1, "maths"), ("CEM", 1, "french")], (None, None, None)),
    ([("CEM", 1, "maths"), ("LYCEE", 1, "maths")], (None, None, None)),
    ([], (None, None, None))])
def test_upgrade_infers_only_unambiguous_qualifications(old_app, assigned, expected):  # noqa: F811
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.PROGRESS)
    db.session.execute(text("INSERT INTO subjects (id, name, name_key) VALUES (60, 'M', 'maths')"))
    for cycle, grade, key in assigned:
        db.session.execute(text(
            "INSERT INTO teacher_subject_assignments (teacher_id, subject_id, school_cycle, "
            "school_grade) SELECT 1, id, :cycle, :grade FROM subjects WHERE name_key = :key"),
            {"cycle": cycle, "grade": grade, "key": key})
    db.session.commit()
    db.session.remove()
    upgrade(directory=MIGRATIONS)
    found = db.session.execute(text(
        "SELECT teaching_cycle, teacher_category, teaching_subject_id FROM teacher_profiles")).one()
    assert tuple(found) == expected
    assert db.session.scalar(text(
        "SELECT count(*) FROM teacher_subject_assignments")) == len(assigned)
    assert db.session.scalar(text(
        "SELECT language FROM subjects WHERE name_key = 'french'")) == "FRENCH"
    for statement in ("DELETE FROM teacher_subject_assignments",
                      "UPDATE teacher_profiles SET teaching_cycle = NULL, "
                      "teacher_category = NULL, teaching_subject_id = NULL",
                      "DELETE FROM subject_levels", "DELETE FROM subjects"):
        db.session.execute(text(statement))
    db.session.commit()
    db.session.remove()
