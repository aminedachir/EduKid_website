"""Phase 6 end to end: the three roles together, and every protected route."""
import re

from app.extensions import db
from app.models import TeacherProfile
from test_assignments import (TARGETS, TEACHERS, data, lesson, qualify, refused,  # noqa: F401
                              set_active, targets, teacher_body, user_of)
from test_groups import API, auth, client, world  # noqa: F401

PREFIXES = {"admin": "ADMIN", "hospital": "HOSPITAL", "teacher": "TEACHER"}


def protected_calls(app):
    for rule in app.url_map.iter_rules():
        parts = rule.rule.split("/")
        if len(parts) > 3 and parts[3] in PREFIXES:
            path = re.sub(r"<[^>]+>", "1", rule.rule)
            for method in rule.methods - {"HEAD", "OPTIONS"}:
                yield PREFIXES[parts[3]], method, path


def test_admin_hospital_and_teacher_routes_are_closed_to_others(app, client, data):  # noqa: F811
    child = db.session.execute(db.text(
        "SELECT username FROM users WHERE role = 'CHILD' AND is_active LIMIT 1")).scalar_one()
    tokens = {"ADMIN": data["as_admin"],
              "HOSPITAL": auth(client, email="north@example.test"),
              "TEACHER": auth(client, email="ali@example.test"),
              "CHILD": auth(client, username=child)}
    calls = list(protected_calls(app))
    assert len(calls) > 30
    for owner, method, path in calls:
        assert client.open(path, method=method, json={}).status_code == 401, (method, path)
        for role, headers in tokens.items():
            if role != owner:
                response = client.open(path, method=method, json={}, headers=headers)
                assert response.status_code == 403, (role, method, path, response.status_code)


def test_the_three_roles_follow_one_assignment(client, data):  # noqa: F811
    """Admin qualifies, the teacher writes and publishes, the hospital's children read."""
    qualify(data)
    teacher = auth(client, email="ali@example.test")
    hospital = auth(client, email="north@example.test")
    other = auth(client, email="south@example.test")
    child = auth(client, username="amine")  # 3AP, north, in no group

    made = lesson(client, data, headers=data["as_admin"])
    assert made.status_code == 201, made.json
    url = f"{API}/teacher/lessons/{made.json['id']}"
    assert client.get(f"{API}/child/lessons", headers=child).json["total"] == 0  # draft
    assert client.post(f"{url}/publish", headers=teacher).status_code == 200
    assert client.get(f"{API}/child/lessons", headers=child).json["total"] == 1

    found = client.get(f"{API}/hospital/teachers", headers=other).json["items"]
    assert data["ali"] not in [item["id"] for item in found]
    refused(client.get(f"{API}/hospital/teachers/{data['ali']}", headers=other), 404, "not_found")

    changed = client.put(f"{TEACHERS}/{data['ali']}", headers=data["as_admin"],
                         json=teacher_body(data, teacher_category="ENGLISH"))
    assert changed.status_code == 200, changed.json
    assert targets(client, teacher) == []
    assert client.get(f"{API}/child/lessons", headers=child).json["total"] == 0

    # A token issued before a deactivation stops working at once.
    set_active(user_of(TeacherProfile, data["ali"]), False)
    assert client.get(TARGETS, headers=teacher).status_code == 401
