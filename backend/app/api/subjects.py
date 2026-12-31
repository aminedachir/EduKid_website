"""The administrator's school subjects and the levels each one is taught at.

A subject is deactivated, never deleted: there is no DELETE route.
"""
from flask import Blueprint, jsonify, request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..authz import Permission, permission_required
from ..extensions import db
from ..models import LANGUAGE_KEYS, SCHOOL_CYCLES, Subject, SubjectLevel, utcnow
from ..teaching import LANGUAGE_PRIMARY_GRADES
from .accounts import (MAX_ID, ApiError, check_level, cycle, find, grade, invalid,
                       json_body, paginate, register_errors, set_status, text)
from .hospital_groups import lock_row, name_key

subjects_bp = Blueprint("subjects", __name__)
register_errors(subjects_bp)

# Not MANAGE_CONTENT: that permission also includes teachers.
admin_only = permission_required(Permission.MANAGE_SYSTEM)

ID = f"<int(max={MAX_ID}):record_id>"
CYCLE_ORDER = list(SCHOOL_CYCLES)


def subject_key(name):
    """name_key, also treating the French ligatures as their two letters."""
    return name_key(name).replace("œ", "oe").replace("æ", "ae")


def subject_name(name, value):
    value = " ".join(text(100)(name, value).split())
    if not subject_key(value):
        raise invalid(f"{name} is required")
    return value


def levels(name, value):
    """A list of {"school_cycle", "school_grade"}; empty means no level yet."""
    if not isinstance(value, list) or len(value) > 100:
        raise invalid(f"{name} must be a list of school levels")
    found = set()
    for item in value:
        if not isinstance(item, dict) or set(item) != {"school_cycle", "school_grade"}:
            raise invalid(f"Each item of {name} needs school_cycle and school_grade only")
        level = {"school_cycle": cycle("school_cycle", item["school_cycle"]),
                 "school_grade": grade("school_grade", item["school_grade"])}
        check_level(level)
        found.add((level["school_cycle"], level["school_grade"]))
    return found


FIELDS = {"name": subject_name, "description": text(500, False), "levels": levels}


def subject_json(subject):
    ordered = sorted(subject.levels,
                     key=lambda x: (CYCLE_ORDER.index(x.school_cycle), x.school_grade))
    return {"id": subject.id, "name": subject.name, "name_key": subject.name_key,
            "description": subject.description, "is_active": subject.is_active,
            "levels": [{"school_cycle": x.school_cycle, "school_grade": x.school_grade}
                       for x in ordered],
            "created_at": subject.created_at.date().isoformat(),
            "updated_at": subject.updated_at.date().isoformat()}


def name_taken():
    return ApiError(409, "subject_name_taken", "A subject with this name already exists")


def check_name_free(key, subject_id=None):
    owner = db.session.scalar(select(Subject.id).where(Subject.name_key == key))
    if owner is not None and owner != subject_id:
        raise name_taken()


def commit(key):
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        check_name_free(key)  # another request may have just taken the name
        raise ApiError(409, "conflict", "The subject conflicts with existing data") from None


def check_language_levels(language, wanted):
    if language and any(cycle == "PRIMAIRE" and grade not in LANGUAGE_PRIMARY_GRADES
                        for cycle, grade in wanted):
        raise ApiError(400, "language_level", "French and English start in 3AP")


def set_fields(subject, data, key):
    check_language_levels(subject.language or LANGUAGE_KEYS.get(key), data["levels"])
    subject.name, subject.name_key = data["name"], key
    subject.description = data["description"]
    # Keep the rows that stay; only the differences are written.
    current = {(x.school_cycle, x.school_grade): x for x in subject.levels}
    subject.levels = [current.get(level)
                      or SubjectLevel(school_cycle=level[0], school_grade=level[1])
                      for level in sorted(data["levels"])]


@subjects_bp.get("/subjects")
@admin_only
def list_subjects():
    """?q= (part of the name) and ?status=active|inactive, combinable."""
    query = select(Subject).order_by(Subject.name_key, Subject.id)
    status = request.args.get("status")
    if status is not None:
        if status not in ("active", "inactive"):
            raise invalid("status must be active or inactive")
        query = query.where(Subject.is_active.is_(status == "active"))
    term = text(200, False)("q", request.args.get("q"))
    if term:
        query = query.where(Subject.name_key.contains(subject_key(term), autoescape=True))
    return paginate(query, subject_json)


@subjects_bp.post("/subjects")
@admin_only
def create_subject():
    data = json_body(FIELDS)
    key = subject_key(data["name"])
    check_name_free(key)
    subject = Subject()
    set_fields(subject, data, key)
    db.session.add(subject)
    commit(key)
    return jsonify(subject_json(subject)), 201


@subjects_bp.get(f"/subjects/{ID}")
@admin_only
def get_subject(record_id):
    return jsonify(subject_json(find(select(Subject), Subject, record_id)))


@subjects_bp.put(f"/subjects/{ID}")
@admin_only
def update_subject(record_id):
    """Replaces name, description and levels. The status has its own route."""
    subject = find(select(Subject), Subject, record_id)
    data = json_body(FIELDS)
    key = subject_key(data["name"])
    check_name_free(key, subject.id)
    # Concurrent edits of one subject wait for each other, then see its levels.
    lock_row(Subject, Subject.id == subject.id)
    db.session.refresh(subject)
    set_fields(subject, data, key)
    subject.updated_at = utcnow()  # a change of levels alone counts too
    commit(key)
    return jsonify(subject_json(subject))


@subjects_bp.patch(f"/subjects/{ID}/status")
@admin_only
def subject_status(record_id):
    subject = find(select(Subject), Subject, record_id)
    set_status(subject)
    return jsonify(subject_json(subject))
