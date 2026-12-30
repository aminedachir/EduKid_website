"""Lesson content, resources, and the administrator's status and statistics routes."""
import io

import pytest
from flask_migrate import upgrade
from sqlalchemy import text

from app.api import lesson_content
from app.extensions import db
from app.models import Lesson, LessonResource
from conftest import MIGRATIONS
from test_assignments import data, ok, refused  # noqa: F401
from test_groups import auth, client, world  # noqa: F401
from test_lessons import ADMIN, TEACHER, ali, edit, made  # noqa: F401
from test_migration import old_app, safe_upgrade  # noqa: F401

PDF = b"%PDF-1.4\n%test\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20
BLOCKS = [{"type": "heading", "level": 2, "text": "Les articles"},
          {"type": "paragraph", "text": "**Le** et *la*.\nÉcoute <script>."},
          {"type": "list", "ordered": False, "items": ["le", "la"]}]
LINK = {"kind": "video", "name": "Chanson", "url": "https://example.test/v?id=1"}


@pytest.fixture
def lesson(client, data, ali):  # noqa: F811
    return made(client, ali, data)


def upload(client, url, headers, content=PDF, filename="fiche.pdf", name="Fiche"):
    return client.post(f"{url}/resources", headers=headers, content_type="multipart/form-data",
                       data={"name": name, "file": (io.BytesIO(content), filename)})


def test_content_is_saved_on_the_right_lesson(client, data, ali, lesson):  # noqa: F811
    other = made(client, ali, data, title="Autre")
    url = f"{TEACHER}/{lesson['id']}"
    empty = client.get(f"{url}/content", headers=ali).json
    assert (empty["blocks"], empty["resources"]) == ([], [])

    saved = client.put(f"{url}/content", headers=ali, json={"blocks": BLOCKS})
    assert saved.status_code == 200, saved.json
    assert saved.json["blocks"] == BLOCKS and saved.json["lesson"]["status"] == "draft"
    assert client.get(f"{TEACHER}/{other['id']}/content", headers=ali).json["blocks"] == []
    # Metadata and status changes keep the content.
    client.put(url, headers=ali, json=edit(data, title="Nouveau"))
    client.post(f"{url}/publish", headers=ali)
    shown = client.get(f"{ADMIN}/{lesson['id']}/content", headers=data["as_admin"]).json
    assert shown["blocks"] == BLOCKS and shown["lesson"]["status"] == "published"
    assert "blocks" not in client.get(url, headers=ali).json
    assert client.put(f"{url}/content", headers=ali, json={"blocks": []}).json["blocks"] == []
    assert db.session.get(Lesson, lesson["id"]).content is None


@pytest.mark.parametrize("blocks", [
    None, "texte", [None], [{"type": "html", "text": "x"}], [{"type": [], "text": "x"}],
    [{"type": "heading", "level": 1, "text": "x"}], [{"type": "paragraph", "text": " "}],
    [{"type": "paragraph", "text": "a\x00"}], [{"type": "paragraph", "text": "x", "html": "y"}],
    [{"type": "list", "ordered": True, "items": []}],
    [{"type": "paragraph", "text": "x" * 5000}] * 11, [{"type": "paragraph", "text": "x"}] * 201])
def test_invalid_content_is_refused(client, ali, lesson, blocks):  # noqa: F811
    response = client.put(f"{TEACHER}/{lesson['id']}/content", headers=ali,
                          json={"blocks": blocks})
    refused(response, 400, "invalid_request")


def test_files_and_links(client, data, ali, lesson):  # noqa: F811
    url = f"{TEACHER}/{lesson['id']}"
    first = upload(client, url, ali)
    assert first.status_code == 201, first.json
    upload(client, url, ali, PNG, "Image.PNG", "Image")
    response = client.post(f"{url}/resources", headers=ali, json=LINK)
    assert response.status_code == 201, response.json
    pdf, image, video = response.json["resources"]
    assert (pdf["kind"], pdf["size"], image["kind"], video["url"]) == (
        "pdf", len(PDF), "image", LINK["url"])

    for headers, base in ((ali, url), (data["as_admin"], f"{ADMIN}/{lesson['id']}")):
        file = client.get(f"{base}/resources/{pdf['id']}/file", headers=headers)
        assert (file.status_code, file.data, file.mimetype) == (200, PDF, "application/pdf")
        assert file.headers["X-Content-Type-Options"] == "nosniff"
        assert file.headers["Cache-Control"] == "no-store"
    refused(client.get(f"{url}/resources/{video['id']}/file", headers=ali), 404, "not_found")

    renamed = client.put(f"{url}/resources/{video['id']}", headers=ali,
                         json={"name": "Vidéo", "url": "http://example.test/2"})
    assert renamed.json["resources"][2]["name"] == "Vidéo"
    refused(client.put(f"{url}/resources/{pdf['id']}", headers=ali,
                       json={"name": "x", "url": LINK["url"]}), 400, "invalid_request")
    left = client.delete(f"{url}/resources/{pdf['id']}", headers=ali).json["resources"]
    assert [r["id"] for r in left] == [image["id"], video["id"]]


@pytest.mark.parametrize("content,filename", [
    (b"<svg onload=alert(1)>", "a.svg"), (b"<html>", "a.pdf"), (PDF, "a.png"), (PNG, "a.pdf"),
    (b"", "a.pdf")])
def test_refused_files(client, ali, lesson, content, filename):  # noqa: F811
    refused(upload(client, f"{TEACHER}/{lesson['id']}", ali, content, filename),
            400, "unsupported_file")


def test_sizes_and_limits(client, ali, lesson, monkeypatch):  # noqa: F811
    url = f"{TEACHER}/{lesson['id']}"
    too_big = b"0" * lesson_content.MAX_IMAGE
    refused(upload(client, url, ali, PNG + too_big, "a.png"), 413, "file_too_large")
    refused(upload(client, url, ali, PDF + too_big * 2), 413, "file_too_large")
    refused(upload(client, url, ali, PDF + too_big * 3), 413, "file_too_large")
    monkeypatch.setattr(lesson_content, "MAX_LESSON_FILES", len(PDF))
    assert upload(client, url, ali).status_code == 201
    refused(upload(client, url, ali), 409, "lesson_storage_full")
    monkeypatch.setattr(lesson_content, "MAX_RESOURCES", 1)
    refused(client.post(f"{url}/resources", headers=ali, json=LINK), 409, "too_many_resources")
    assert LessonResource.query.count() == 1


@pytest.mark.parametrize("url", [
    "javascript:alert(1)", "data:text/html,x", "ftp://example.test", "https://", "/relative",
    "https://user:pw@example.test", "https://exa mple.test", "https://example.test:99999"])
def test_unsafe_links_are_refused(client, ali, lesson, url):  # noqa: F811
    refused(client.post(f"{TEACHER}/{lesson['id']}/resources", headers=ali,
                        json={**LINK, "url": url}), 400, "invalid_request")


def test_nobody_else_reaches_content_or_files(client, data, ali, lesson):  # noqa: F811
    url = f"{TEACHER}/{lesson['id']}"
    resource = upload(client, url, ali).json["resources"][0]["id"]
    ok(client, data, teacher="bea")
    bea = auth(client, email="bea@example.test")
    mine = made(client, bea, data)
    paths = (("get", "/content"), ("put", "/content"), ("post", "/resources"),
             ("put", f"/resources/{resource}"), ("delete", f"/resources/{resource}"),
             ("get", f"/resources/{resource}/file"))
    for method, path in paths:
        refused(getattr(client, method)(f"{url}{path}", headers=bea, json={}), 404, "not_found")
    # Her own lesson does not give access to his resource either.
    refused(client.get(f"{TEACHER}/{mine['id']}/resources/{resource}/file", headers=bea),
            404, "not_found")
    hospital = auth(client, email="north@example.test")
    for base in (url, f"{ADMIN}/{lesson['id']}"):
        for method, path in paths:
            call = getattr(client, method)
            assert call(f"{base}{path}", headers=hospital, json={}).status_code == 403
            assert call(f"{base}{path}", json={}).status_code == 401
    assert client.get(f"{ADMIN}/{lesson['id']}/content", headers=ali).status_code == 403


def test_archived_and_unassigned_lessons_are_read_only(client, data, ali, lesson):  # noqa: F811
    url = f"{TEACHER}/{lesson['id']}"
    client.put(f"{url}/content", headers=ali, json={"blocks": BLOCKS})
    resource = upload(client, url, ali).json["resources"][0]["id"]

    def refuses(base, headers, status, code):
        refused(client.put(f"{base}/content", headers=headers, json={"blocks": []}), status, code)
        refused(upload(client, base, headers), status, code)
        refused(client.delete(f"{base}/resources/{resource}", headers=headers), status, code)
        assert client.get(f"{base}/content", headers=headers).json["blocks"] == BLOCKS
        assert client.get(f"{base}/resources/{resource}/file", headers=headers).data == PDF

    db.session.execute(text("DELETE FROM teacher_subject_assignments"))
    db.session.commit()
    refuses(url, ali, 403, "not_assigned")
    client.post(f"{ADMIN}/{lesson['id']}/archive", headers=data["as_admin"])
    refuses(f"{ADMIN}/{lesson['id']}", data["as_admin"], 409, "lesson_archived")


def test_admin_status_changes_and_statistics(client, data, ali, lesson):  # noqa: F811
    admin, url = data["as_admin"], f"{ADMIN}/{lesson['id']}"
    made(client, ali, data, school_cycle="CEM", school_grade=1)

    def status(action):
        response = client.post(f"{url}/{action}", headers=admin)
        return response.json.get("status", response.json.get("error"))

    assert [status(a) for a in ("publish", "restore", "unpublish", "unpublish", "archive",
                                "unpublish", "publish", "restore")] == [
        "published", "lesson_not_archived", "draft", "draft", "archived",
        "lesson_archived", "lesson_archived", "draft"]
    for action in ("unpublish", "restore"):
        assert client.post(f"{url}/{action}", headers=ali).status_code == 403
        assert client.post(f"{TEACHER}/{lesson['id']}/{action}", headers=ali).status_code == 404
    status("publish")

    found = client.get(f"{ADMIN}/statistics", headers=admin).json
    assert found["totals"] == {"total": 2, "draft": 1, "published": 1, "archived": 0}
    assert [(g["school_cycle"], g["total"]) for g in found["groups"]] == [
        ("PRIMAIRE", 1), ("CEM", 1)]
    hospital = client.get(url, headers=admin).json["hospital"]["id"]
    for wanted, total in ((hospital, 2), (hospital + 1000, 0)):
        listed = client.get(ADMIN, headers=admin, query_string={"hospital_id": wanted}).json
        assert listed["total"] == total


def test_upgrade_from_the_lessons_release(old_app):  # noqa: F811
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.LESSONS)
    db.session.execute(text("UPDATE teacher_profiles SET hospital_id = NULL"))
    db.session.execute(text(
        "INSERT INTO lessons (teacher_id, subject_id, school_cycle, school_grade, title) "
        "SELECT 1, id, 'CEM', 1, 'Ancienne' FROM subjects"))
    db.session.commit()
    db.session.remove()
    if db.engine.dialect.name == "sqlite":
        path = db.engine.url.database
        db.engine.dispose()
        safe_upgrade.run(safe_upgrade.Path(path), apply=True)
    else:
        upgrade(directory=MIGRATIONS)
    row = db.session.execute(text("SELECT title, content FROM lessons")).one()
    assert tuple(row) == ("Ancienne", None)
    db.session.execute(text("DELETE FROM lessons"))
    db.session.commit()
    db.session.remove()
