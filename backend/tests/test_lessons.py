"""Lessons: CRUD, status changes, ownership and subject/level authorization."""
import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Lesson, TeacherProfile
from test_assignments import (data, qualify, refused, set_active, teacher_body,  # noqa: F401
                              user_of)
from test_group_concurrency import BLOCKED, Request, paused
from test_groups import API, auth, client, world  # noqa: F401

TEACHER = f"{API}/teacher/lessons"
ADMIN = f"{API}/admin/lessons"


@pytest.fixture
def ali(client, data):  # noqa: F811
    """ali teaches primary French; bea (same hospital) has no qualification."""
    qualify(data)
    return auth(client, email="ali@example.test")


def body(data, **changes):  # noqa: F811
    return {"subject_id": data["french"], "school_cycle": "PRIMAIRE", "school_grade": 3,
            "title": "Les articles", "description": "le, la, les", **changes}


def made(client, headers, data, **changes):  # noqa: F811
    response = client.post(TEACHER, headers=headers, json=body(data, **changes))
    assert response.status_code == 201, response.json
    return response.json


def edit(data, **changes):  # noqa: F811
    return body(data, **{"display_order": 0, **changes})


def test_create_read_update_and_order(client, data, ali):  # noqa: F811
    first = made(client, ali, data, title="  Les articles  ")
    assert (first["title"], first["status"], first["display_order"]) == ("Les articles", "draft", 0)
    assert first["teacher"]["id"] == data["ali"] and first["subject"]["id"] == data["french"]
    assert first["created_at"].endswith("Z") and first["updated_at"].endswith("Z")
    second = made(client, ali, data, title="Être et avoir", description=None)
    assert second["display_order"] == 1
    assert made(client, ali, data, school_grade=4)["display_order"] == 0

    url = f"{TEACHER}/{first['id']}"
    assert client.get(url, headers=ali).json == first
    response = client.put(url, headers=ali, json=edit(data, title="Nouveau", display_order=5))
    assert response.status_code == 200, response.json
    assert (response.json["title"], response.json["display_order"]) == ("Nouveau", 5)

    def titles(**query):
        response = client.get(TEACHER, headers=ali, query_string=query)
        assert response.status_code == 200, response.json
        return [item["title"] for item in response.json["items"]]

    assert titles(cycle="PRIMAIRE") == ["Être et avoir", "Nouveau", "Les articles"]
    assert titles(cycle="CEM") == []
    assert titles(q="etre") == ["Être et avoir"]
    assert titles(grade=4) == ["Les articles"]
    assert titles(status="published") == []
    assert client.get(TEACHER, headers=ali, query_string={"per_page": 1}).json["total"] == 3


@pytest.mark.parametrize("change", [
    {"title": " "}, {"title": None}, {"title": "x" * 151}, {"description": "x" * 2001},
    {"school_cycle": "CEM", "school_grade": 5}, {"school_grade": "3"}, {"subject_id": 0},
    {"display_order": -1}, {"display_order": True}, {"status": "published"}, {"teacher_id": 1}])
def test_invalid_input_is_refused(client, data, ali, change):  # noqa: F811
    refused(client.post(TEACHER, headers=ali, json=body(data, **change)), 400, "invalid_request")
    assert Lesson.query.count() == 0


def test_bad_queries_and_missing_lessons(client, data, ali):  # noqa: F811
    for query in ({"status": "all"}, {"grade": 6}, {"cycle": "X"}, {"page": 0}):
        refused(client.get(TEACHER, headers=ali, query_string=query), 400, "invalid_request")
    for method, url in (("get", "999999"), ("put", "999999"), ("post", "999999/publish"),
                        ("post", "999999/archive")):
        response = getattr(client, method)(f"{TEACHER}/{url}", headers=ali, json=edit(data))
        refused(response, 404, "not_found")
        response = getattr(client, method)(f"{ADMIN}/{url}", headers=data["as_admin"],
                                           json=edit(data))
        refused(response, 404, "not_found")


def test_only_assigned_subjects_and_levels(client, data, ali):  # noqa: F811
    refused(client.post(TEACHER, headers=ali, json=body(data, school_grade=2)),
            400, "level_unsupported")
    for change in ({"school_cycle": "CEM", "school_grade": 1},
                   {"subject_id": data["maths"]}):
        refused(client.post(TEACHER, headers=ali, json=body(data, **change)), 403, "not_assigned")
    lesson = made(client, ali, data)
    refused(client.put(f"{TEACHER}/{lesson['id']}", headers=ali,
                       json=edit(data, school_grade=2)), 400, "level_unsupported")
    assert client.get(f"{TEACHER}/{lesson['id']}", headers=ali).json == lesson


def test_removed_assignment_leaves_the_teacher_read_only(client, data, ali):  # noqa: F811
    lesson = made(client, ali, data)
    url = f"{TEACHER}/{lesson['id']}"
    qualify(data, category="ENGLISH")
    assert client.get(url, headers=ali).status_code == 200
    refused(client.put(url, headers=ali, json=edit(data)), 403, "not_assigned")
    refused(client.put(url, headers=ali, json=edit(data, school_grade=4)), 403, "not_assigned")
    refused(client.post(f"{url}/publish", headers=ali), 403, "not_assigned")
    refused(client.post(f"{ADMIN}/{lesson['id']}/publish", headers=data["as_admin"]),
            403, "not_assigned")
    # Withdrawing one's own lesson stays possible.
    assert client.post(f"{url}/archive", headers=ali).json["status"] == "archived"
    response = client.post(f"{ADMIN}/{lesson['id']}/archive", headers=data["as_admin"])
    assert response.json["status"] == "archived"


def test_status_only_moves_forward(client, data, ali):  # noqa: F811
    lesson = made(client, ali, data)
    url = f"{TEACHER}/{lesson['id']}"
    for _ in range(2):  # repeating a request is harmless
        assert client.post(f"{url}/publish", headers=ali).json["status"] == "published"
    assert client.put(url, headers=ali, json=edit(data, title="Corrigé")).json["status"] == (
        "published")
    for _ in range(2):
        assert client.post(f"{url}/archive", headers=ali).json["status"] == "archived"
    refused(client.post(f"{url}/publish", headers=ali), 409, "lesson_archived")
    refused(client.put(url, headers=ali, json=edit(data)), 409, "lesson_archived")
    refused(client.put(f"{ADMIN}/{lesson['id']}", headers=data["as_admin"], json=edit(data)),
            409, "lesson_archived")
    draft = made(client, ali, data)
    assert client.post(f"{TEACHER}/{draft['id']}/archive", headers=ali).json["status"] == (
        "archived")


def test_other_teachers_and_roles(client, data, ali):  # noqa: F811
    lesson = made(client, ali, data)
    qualify(data, "bea")  # same subject, level and hospital
    bea = auth(client, email="bea@example.test")
    assert client.get(TEACHER, headers=bea).json["items"] == []
    for method, path in (("get", ""), ("put", ""), ("post", "/publish"), ("post", "/archive")):
        response = getattr(client, method)(f"{TEACHER}/{lesson['id']}{path}", headers=bea,
                                           json=edit(data))
        refused(response, 404, "not_found")
    hospital = auth(client, email="north@example.test")
    for url in (TEACHER, ADMIN):
        assert client.get(url, headers=hospital).status_code == 403
        assert client.post(url, headers=hospital, json=body(data)).status_code == 403
        assert client.get(url).status_code == 401
    assert client.get(ADMIN, headers=ali).status_code == 403
    assert client.get(f"{TEACHER}/{lesson['id']}", headers=ali).json == lesson


def test_inactive_teacher_hospital_or_subject(client, data, ali):  # noqa: F811
    lesson = made(client, ali, data)
    url = f"{TEACHER}/{lesson['id']}"
    client.patch(f"{API}/admin/subjects/{data['french']}/status", headers=data["as_admin"],
                 json={"is_active": False})
    refused(client.put(url, headers=ali, json=edit(data)), 400, "invalid_subject")
    refused(client.post(f"{url}/publish", headers=ali), 400, "invalid_subject")
    hospital = db.session.get(TeacherProfile, data["ali"]).hospital.user_id
    set_active(hospital, False)
    refused(client.get(url, headers=ali), 403, "hospital_inactive")
    set_active(hospital, True)
    set_active(user_of(TeacherProfile, data["ali"]), False)
    assert client.get(url, headers=ali).status_code == 401
    refused(client.post(f"{ADMIN}/{lesson['id']}/publish", headers=data["as_admin"]),
            400, "teacher_inactive")


def test_admin_manages_every_lesson(client, data, ali):  # noqa: F811
    admin = data["as_admin"]
    refused(client.post(ADMIN, headers=admin, json=body(data, teacher_id=data["bea"])),
            403, "not_assigned")
    response = client.post(ADMIN, headers=admin, json=body(data, teacher_id=data["ali"]))
    assert response.status_code == 201, response.json
    url = f"{ADMIN}/{response.json['id']}"
    assert client.get(url, headers=admin).json == response.json
    assert client.put(url, headers=admin, json=edit(data, title="Revu")).json["title"] == "Revu"
    assert client.post(f"{url}/publish", headers=admin).json["status"] == "published"
    listed = client.get(ADMIN, headers=admin, query_string={"teacher_id": data["ali"]}).json
    assert listed["total"] == 1
    assert client.get(ADMIN, headers=admin,
                      query_string={"teacher_id": data["bea"]}).json["total"] == 0


def test_database_refuses_bad_rows(client, data, ali):  # noqa: F811
    good = dict(teacher_id=data["ali"], subject_id=data["french"], school_cycle="PRIMAIRE",
                school_grade=3, title="x")
    for bad in ({"status": "deleted"}, {"display_order": -1}, {"school_grade": 6}):
        db.session.add(Lesson(**{**good, **bad}))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_removing_an_assignment_waits_for_a_lesson_being_saved(app, client, data, ali):  # noqa: F811
    """Now: a change of the teacher's qualification waits for the lesson being saved."""
    payload, admin = body(data), data["as_admin"]
    url = f"{API}/admin/teachers/{data['ali']}"
    change = teacher_body(data, teacher_category="ENGLISH")

    def save(http):
        return http.post(TEACHER, headers=ali, json=payload)

    def requalify(http):
        return http.put(url, headers=admin, json=change)

    db.session.rollback()  # keep no transaction open in the test's own session
    with paused(app, save, "commit") as (first, release):
        other = Request(app, requalify)
        other.join(BLOCKED)
        assert other.is_alive(), "the change did not wait"
        release.set()
    assert first.result().status_code == 201
    assert other.result().status_code == 200
