"""The lessons a signed-in child may read, and the child's own progress on them.

Opening a lesson (details or content) records it as in progress. The only other
write is the child marking it completed.

A lesson is available to a child only when all of this holds, checked on every
request, from the database:

* it is published;
* it is written by the teacher of the child's study group, and that group belongs
  to the child's hospital and school level;
* that teacher is active, still belongs to the hospital and is still assigned to
  the lesson's subject and level;
* its subject is French, active and taught at that level;
* it is at the child's school level.

A child without a group has no teacher, so no lesson. The child, the hospital and
the group come from the account, never from the request. A lesson outside this
scope answers 404, like one that does not exist.
"""
from functools import wraps

from flask import Blueprint, jsonify
from flask_jwt_extended import current_user
from sqlalchemy import exists, func, select

from ..auth_callbacks import error
from ..authz import Permission, permission_required
from ..extensions import db
from ..models import (COMPLETED, IN_PROGRESS, Lesson, LessonProgress, StudyGroup, Subject,
                      SubjectLevel, TeacherProfile,
                      TeacherSubjectAssignment as Assignment, User)
from .accounts import find, paginate, register_errors
from .lesson_content import RESOURCE, resource_json, resources_of, send_resource
from .lessons import ID
from .progress import (NOT_STARTED, mark_completed, mark_opened, progress_json,
                       statuses)

child_bp = Blueprint("child", __name__)
register_errors(child_bp)

# The normalized names of the French subject (see the French subject migration).
FRENCH_KEYS = ("french", "francais")


def child_required(view):
    """CHILD only, with a profile in an active hospital."""
    @permission_required(Permission.ACCESS_LEARNING)
    @wraps(view)
    def wrapper(*args, **kwargs):
        child = current_user.child_profile
        if child is None:
            return error(403, "forbidden", "This account has no child profile")
        if not child.hospital.user.is_active:
            return error(403, "hospital_inactive", "The assigned hospital is inactive")
        return view(*args, **kwargs)

    return wrapper


def available_lessons():
    """The only source of lessons for a child: every route here goes through it."""
    child = current_user.child_profile
    own_group_teacher = exists().where(
        StudyGroup.id == child.group_id,
        StudyGroup.hospital_id == child.hospital_id,
        StudyGroup.school_cycle == child.school_cycle,
        StudyGroup.school_grade == child.school_grade,
        StudyGroup.teacher_id == Lesson.teacher_id)
    active_teacher = exists().where(
        TeacherProfile.id == Lesson.teacher_id,
        TeacherProfile.hospital_id == child.hospital_id,
        TeacherProfile.user_id == User.id,
        User.is_active.is_(True))
    french = exists().where(
        Subject.id == Lesson.subject_id,
        Subject.name_key.in_(FRENCH_KEYS),
        Subject.is_active.is_(True),
        SubjectLevel.subject_id == Subject.id,
        SubjectLevel.school_cycle == Lesson.school_cycle,
        SubjectLevel.school_grade == Lesson.school_grade)
    assigned = exists().where(
        Assignment.teacher_id == Lesson.teacher_id,
        Assignment.subject_id == Lesson.subject_id,
        Assignment.school_cycle == Lesson.school_cycle,
        Assignment.school_grade == Lesson.school_grade)
    return (select(Lesson)
            .where(Lesson.status == "published",
                   Lesson.school_cycle == child.school_cycle,
                   Lesson.school_grade == child.school_grade,
                   own_group_teacher, active_teacher, french, assigned)
            .order_by(Lesson.display_order, Lesson.id))


def available(record_id):
    return find(available_lessons(), Lesson, record_id)


def child_id():
    """Always from the signed-in account: no route accepts a child id."""
    return current_user.child_profile.id


def child_lesson_json(lesson, status):
    """Listed field by field: no teacher, hospital, status or management dates."""
    return {"id": lesson.id, "title": lesson.title, "description": lesson.description,
            "display_order": lesson.display_order, "progress_status": status}


def opened(record_id):
    """The available lesson and the child's status on it, recorded as opened."""
    lesson = available(record_id)  # 404 before anything is written
    record = mark_opened(child_id(), lesson.id)
    return lesson, record.status


@child_bp.get("/lessons")
@child_required
def list_lessons():
    known = statuses(child_id())
    return paginate(available_lessons(),
                    lambda lesson: child_lesson_json(lesson, known.get(lesson.id, NOT_STARTED)))


@child_bp.get(f"/lessons/{ID}")
@child_required
def lesson_details(record_id):
    return jsonify(child_lesson_json(*opened(record_id)))


@child_bp.get(f"/lessons/{ID}/content")
@child_required
def lesson_content(record_id):
    lesson, status = opened(record_id)
    return jsonify(lesson=child_lesson_json(lesson, status), blocks=lesson.content or [],
                   resources=[resource_json(r) for r in
                              db.session.scalars(resources_of(lesson.id))])


@child_bp.post(f"/lessons/{ID}/complete")
@child_required
def complete_lesson(record_id):
    lesson = available(record_id)
    return jsonify(progress_json(mark_completed(child_id(), lesson.id)))


# Progress on a lesson that is no longer available is kept, but not shown or counted.
def available_ids():
    return available_lessons().with_only_columns(Lesson.id).order_by(None)


@child_bp.get("/progress")
@child_required
def list_progress():
    query = (select(LessonProgress)
             .where(LessonProgress.child_id == child_id(),
                    LessonProgress.lesson_id.in_(available_ids()))
             .order_by(LessonProgress.updated_at.desc(), LessonProgress.id.desc()))
    return paginate(query, progress_json)


@child_bp.get("/progress/summary")
@child_required
def progress_summary():
    total = db.session.scalar(select(func.count()).select_from(available_ids().subquery()))
    counts = dict(db.session.execute(
        select(LessonProgress.status, func.count())
        .where(LessonProgress.child_id == child_id(),
               LessonProgress.lesson_id.in_(available_ids()))
        .group_by(LessonProgress.status)).all())
    completed, started = counts.get(COMPLETED, 0), counts.get(IN_PROGRESS, 0)
    # Rounded down: 100 only when every available lesson is completed.
    return jsonify(total=total, completed=completed, in_progress=started,
                   not_started=max(total - completed - started, 0),
                   percentage=completed * 100 // total if total else 0)


@child_bp.get(f"/lessons/{ID}/resources/{RESOURCE}/file")
@child_required
def resource_file(record_id, resource_id):
    # The resource must belong to this lesson, and the lesson to the child.
    return send_resource(available(record_id), resource_id)
