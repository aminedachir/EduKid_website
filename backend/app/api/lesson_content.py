"""Lesson content and resources, for the owning teacher and the administrator.

Children read them through child_lessons.py, which reuses the readers below.

Content is a list of plain blocks, never HTML. Files are stored in the database and
served only through these authenticated routes: they have no public address.
Writing follows the lesson rules: never when archived, a teacher must still be
permitted to teach the lesson's subject and level, and the lesson keeps to its format.
"""
import io
import re
from urllib.parse import urlsplit

from flask import jsonify, request, send_file
from flask_jwt_extended import current_user
from sqlalchemy import func, select
from werkzeug.exceptions import RequestEntityTooLarge

from ..extensions import db
from ..models import RESOURCE_LINK_KINDS, Lesson, LessonResource, utcnow
from ..teacher_access import active_hospital_teacher_required
from .accounts import ApiError, find, invalid, json_body
from .lessons import (ID, admin_lessons_bp, admin_only, check_format, current_target,
                      lesson_json, lessons, lock_teaching, locked, own_lessons,
                      teacher_lessons_bp, transaction)

MAX_BLOCKS = 200
MAX_ITEMS = 50
MAX_CONTENT_CHARS = 50_000
MAX_CONTENT_REQUEST = 512 * 1024

MEGABYTE = 1024 * 1024
MAX_PDF = 10 * MEGABYTE
MAX_IMAGE = 5 * MEGABYTE
MAX_LESSON_FILES = 30 * MEGABYTE  # all files of one lesson together
MAX_RESOURCES = 20
MAX_UPLOAD_REQUEST = MAX_PDF + 64 * 1024  # the file plus the form around it

# Recognised by their first bytes, never by the name or type the client sends.
FILE_TYPES = {"application/pdf": ("pdf", (".pdf",)),
              "image/png": ("image", (".png",)),
              "image/jpeg": ("image", (".jpg", ".jpeg")),
              "image/webp": ("image", (".webp",))}

CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff]")


# --- content ------------------------------------------------------------------

def clean(value, maximum, what):
    if not isinstance(value, str):
        raise invalid(f"{what} must be text")
    value = value.replace("\r\n", "\n").strip()
    if not value or len(value) > maximum or CONTROL.search(value):
        raise invalid(f"{what} must be 1 to {maximum} characters")
    return value


def parse_block(block):
    if not isinstance(block, dict):
        raise invalid("Each block must be an object")
    kind = block.get("type")
    keys = {"heading": {"type", "level", "text"}, "paragraph": {"type", "text"},
            "list": {"type", "ordered", "items"}}
    if not isinstance(kind, str) or kind not in keys or set(block) != keys[kind]:
        raise invalid("A block is a heading, a paragraph or a list, with its own fields only")
    if kind == "heading":
        if type(block["level"]) is not int or block["level"] not in (2, 3):
            raise invalid("A heading level is 2 or 3")
        return {"type": kind, "level": block["level"], "text": clean(block["text"], 200, "A heading")}
    if kind == "paragraph":
        return {"type": kind, "text": clean(block["text"], 5000, "A paragraph")}
    items = block["items"]
    if type(block["ordered"]) is not bool or not isinstance(items, list) \
            or not 1 <= len(items) <= MAX_ITEMS:
        raise invalid(f"A list has 1 to {MAX_ITEMS} items")
    return {"type": kind, "ordered": block["ordered"],
            "items": [clean(item, 1000, "A list item") for item in items]}


def parse_blocks(_name, value):
    if not isinstance(value, list) or len(value) > MAX_BLOCKS:
        raise invalid(f"blocks must be a list of at most {MAX_BLOCKS}")
    blocks = [parse_block(block) for block in value]
    length = sum(len(part) for block in blocks
                 for part in block.get("items", [block.get("text")]))
    if length > MAX_CONTENT_CHARS:
        raise invalid(f"The content is longer than {MAX_CONTENT_CHARS} characters")
    return blocks


# --- resource input -----------------------------------------------------------

def resource_name(_name, value):
    value = clean(value, 150, "name")
    if "\n" in value or "\t" in value:
        raise invalid("name must be on one line")
    return value


def link(_name, value):
    value = value.strip() if isinstance(value, str) else ""
    try:
        parts = urlsplit(value)
        parts.port  # raises on an impossible port
        valid = (0 < len(value) <= 2000 and parts.scheme in ("http", "https") and parts.hostname
                 and "@" not in parts.netloc and "\\" not in value
                 and not any(c.isspace() for c in value) and not CONTROL.search(value))
    except ValueError:
        valid = False
    if not valid:
        raise invalid("url must be a complete http or https address")
    return value


def sniff(data):
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def too_large(message):
    return ApiError(413, "file_too_large", message)


def uploaded_file():
    """The fields of a new file resource, from a multipart form."""
    if set(request.form) - {"name"} or set(request.files) != {"file"} \
            or len(request.files.getlist("file")) != 1:
        raise invalid("Send one file and its name")
    upload = request.files["file"]
    data = upload.stream.read(MAX_PDF + 1)
    if len(data) > MAX_PDF:
        raise too_large("A PDF is limited to 10 MB and an image to 5 MB")
    mime = sniff(data)
    if mime is None or not (upload.filename or "").lower().endswith(FILE_TYPES[mime][1]):
        raise ApiError(400, "unsupported_file", "Only PDF, PNG, JPEG and WebP files are accepted")
    kind = FILE_TYPES[mime][0]
    if kind == "image" and len(data) > MAX_IMAGE:
        raise too_large("An image is limited to 5 MB")
    return {"kind": kind, "name": resource_name("name", request.form.get("name")),
            "mime_type": mime, "size": len(data), "data": data}


def linked_resource():
    def kind(_name, value):
        if value not in RESOURCE_LINK_KINDS:
            raise invalid("kind must be video or link")
        return value

    return json_body({"kind": kind, "name": resource_name, "url": link})


# --- reading ------------------------------------------------------------------

def resource_json(resource):
    return {"id": resource.id, "kind": resource.kind, "name": resource.name, "url": resource.url,
            "mime_type": resource.mime_type, "size": resource.size}


def resources_of(lesson_id):
    return (select(LessonResource).where(LessonResource.lesson_id == lesson_id)
            .order_by(LessonResource.id))


def show_content(lesson, status=200):
    return jsonify(lesson=lesson_json(lesson), blocks=lesson.content or [],
                   resources=[resource_json(r) for r in
                              db.session.scalars(resources_of(lesson.id))]), status


def send_resource(lesson, resource_id):
    resource = find(resources_of(lesson.id), LessonResource, resource_id)
    if resource.data is None:
        raise ApiError(404, "not_found", "Resource not found")
    extension = FILE_TYPES[resource.mime_type][1][0]
    response = send_file(io.BytesIO(resource.data), mimetype=resource.mime_type,
                         download_name=f"ressource-{resource.id}{extension}")
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


# --- writing ------------------------------------------------------------------

def write(lesson, by_teacher, apply):
    """Run a change on a locked, editable lesson and commit it."""
    def change():
        locked(lesson)
        if lesson.status == "archived":
            raise ApiError(409, "lesson_archived", "An archived lesson cannot be changed")
        if by_teacher:
            lock_teaching(lesson.teacher_id, current_target(lesson))
        apply()
        check_format(lesson)
        lesson.updated_at = utcnow()

    transaction(change)


def save_content(lesson, by_teacher):
    request.max_content_length = MAX_CONTENT_REQUEST
    blocks = json_body({"blocks": parse_blocks})["blocks"]

    def apply():
        lesson.content = blocks or None

    write(lesson, by_teacher, apply)
    return show_content(lesson)


def add_resource(lesson, by_teacher):
    request.max_content_length = MAX_UPLOAD_REQUEST
    fields = uploaded_file() if request.mimetype == "multipart/form-data" else linked_resource()

    def apply():  # the lesson is locked, so the limits cannot be passed by racing
        count, used = db.session.execute(
            select(func.count(), func.coalesce(func.sum(LessonResource.size), 0))
            .where(LessonResource.lesson_id == lesson.id)).one()
        if count >= MAX_RESOURCES:
            raise ApiError(409, "too_many_resources",
                           f"A lesson holds at most {MAX_RESOURCES} resources")
        if used + fields.get("size", 0) > MAX_LESSON_FILES:
            raise ApiError(409, "lesson_storage_full", "The files of a lesson are limited to 30 MB")
        db.session.add(LessonResource(lesson_id=lesson.id, **fields))

    write(lesson, by_teacher, apply)
    return show_content(lesson, 201)


def change_resource(lesson, by_teacher, resource_id):
    """A new name, and for a link a new address. A file is replaced by re-adding it."""
    resource = find(resources_of(lesson.id), LessonResource, resource_id)
    is_link = resource.kind in RESOURCE_LINK_KINDS
    fields = json_body({"name": resource_name, **({"url": link} if is_link else {})})

    def apply():
        current = find(resources_of(lesson.id), LessonResource, resource_id)
        for name, value in fields.items():
            setattr(current, name, value)

    write(lesson, by_teacher, apply)
    return show_content(lesson)


def remove_resource(lesson, by_teacher, resource_id):
    def apply():
        db.session.delete(find(resources_of(lesson.id), LessonResource, resource_id))

    write(lesson, by_teacher, apply)
    return show_content(lesson)


# --- routes -------------------------------------------------------------------

RESOURCE = f"<int(max={2**31 - 1}):resource_id>"


def register(blueprint, protect, scope, by_teacher):
    """The same routes for both roles: scope() decides which lessons exist for them."""
    def mine(record_id):
        return find(scope(), Lesson, record_id)

    def route(method, rule, view):
        blueprint.add_url_rule(f"/lessons/{ID}{rule}", view.__name__, protect(view),
                               methods=[method])

    def content(record_id):
        return show_content(mine(record_id))

    def content_save(record_id):
        return save_content(mine(record_id), by_teacher)

    def resource_add(record_id):
        return add_resource(mine(record_id), by_teacher)

    def resource_change(record_id, resource_id):
        return change_resource(mine(record_id), by_teacher, resource_id)

    def resource_remove(record_id, resource_id):
        return remove_resource(mine(record_id), by_teacher, resource_id)

    def resource_file(record_id, resource_id):
        return send_resource(mine(record_id), resource_id)

    route("GET", "/content", content)
    route("PUT", "/content", content_save)
    route("POST", "/resources", resource_add)
    route("PUT", f"/resources/{RESOURCE}", resource_change)
    route("DELETE", f"/resources/{RESOURCE}", resource_remove)
    route("GET", f"/resources/{RESOURCE}/file", resource_file)

    @blueprint.errorhandler(RequestEntityTooLarge)
    def request_too_large(_error):
        return jsonify(error="file_too_large", message="The request is too large"), 413


register(admin_lessons_bp, admin_only, lessons, by_teacher=False)
register(teacher_lessons_bp, active_hospital_teacher_required, own_lessons, by_teacher=True)
