"""Lessons: written by teachers for what they are assigned, supervised by the administrator.

Hospitals have no lesson route. Children read published lessons through
child_lessons.py.

A teacher reads all of their own lessons, but changes one only while assigned to
its subject and level. The administrator manages every lesson; creating, moving
and publishing one still need a usable assignment. For a teacher, status only
moves forward: draft -> published -> archived (a draft may be archived directly).
Only the administrator may return a published lesson to draft, or restore an
archived one, which always comes back as a draft.
"""
from flask import Blueprint, jsonify, request
from flask_jwt_extended import current_user
from sqlalchemy import case, func, select
from sqlalchemy.orm import selectinload

from ..authz import Permission, permission_required
from ..extensions import db
from ..models import (LESSON_STATUSES, SCHOOL_CYCLES, Lesson, Subject, TeacherProfile,
                      TeacherSubjectAssignment as Assignment)
from ..teacher_access import active_hospital_teacher_required
from .accounts import (MAX_ID, ApiError, check_level, cycle, find, grade, invalid, json_body,
                       paginate, positive, register_errors, searchable, text)
from .assignments import lock_subject, lock_teacher
from .hospital_groups import lock_row, reference

admin_lessons_bp = Blueprint("admin_lessons", __name__)
teacher_lessons_bp = Blueprint("teacher_lessons", __name__)
for blueprint in (admin_lessons_bp, teacher_lessons_bp):
    register_errors(blueprint)

# Not MANAGE_CONTENT: teachers have it too, and these routes show every lesson.
admin_only = permission_required(Permission.MANAGE_SYSTEM)

ID = f"<int(max={MAX_ID}):record_id>"
CYCLE_ORDER = case({name: order for order, name in enumerate(SCHOOL_CYCLES)},
                   value=Lesson.school_cycle)


# --- input --------------------------------------------------------------------

def position(name, value):
    if type(value) is not int or not 0 <= value <= MAX_ID:
        raise invalid(f"{name} must be a whole number, 0 or more")
    return value


def optional_position(name, value):
    return None if value is None else position(name, value)


FIELDS = {"subject_id": reference, "school_cycle": cycle, "school_grade": grade,
          "title": text(150), "description": text(2000, required=False),
          "display_order": position}
NEW_FIELDS = {**FIELDS, "display_order": optional_position}


def target(data):
    return data["subject_id"], data["school_cycle"], data["school_grade"]


def current_target(lesson):
    return lesson.subject_id, lesson.school_cycle, lesson.school_grade


# --- reading ------------------------------------------------------------------

def lessons():
    return (select(Lesson)
            .options(selectinload(Lesson.teacher).selectinload(TeacherProfile.user),
                     selectinload(Lesson.teacher).selectinload(TeacherProfile.hospital),
                     selectinload(Lesson.subject))
            .order_by(Lesson.teacher_id, Lesson.subject_id, CYCLE_ORDER, Lesson.school_grade,
                      Lesson.display_order, Lesson.id))


def own_lessons():
    """Scoped by the signed-in account: another teacher's lesson does not exist."""
    return lessons().where(Lesson.teacher_id == current_user.teacher_profile.id)


def hospital_json(hospital):
    # The teacher's current hospital: a lesson has none of its own.
    return hospital and {"id": hospital.id, "institution_name": hospital.institution_name}


def lesson_json(lesson):
    return {"hospital": hospital_json(lesson.teacher.hospital),
            "id": lesson.id, "title": lesson.title, "description": lesson.description,
            "status": lesson.status, "display_order": lesson.display_order,
            "subject": {"id": lesson.subject.id, "name": lesson.subject.name},
            "school_cycle": lesson.school_cycle, "school_grade": lesson.school_grade,
            "teacher": {"id": lesson.teacher.id, "full_name": lesson.teacher.user.full_name},
            # SQLite returns no time zone; both databases store UTC here.
            "created_at": lesson.created_at.replace(tzinfo=None).isoformat() + "Z",
            "updated_at": lesson.updated_at.replace(tzinfo=None).isoformat() + "Z"}


def filtered(query):
    """?q= (title), ?status=, ?subject_id=, ?cycle= and ?grade=, all combinable."""
    status = request.args.get("status")
    if status is not None:
        if status not in LESSON_STATUSES:
            raise invalid(f"status must be one of: {', '.join(LESSON_STATUSES)}")
        query = query.where(Lesson.status == status)
    subject_id = positive("subject_id", MAX_ID)
    if subject_id is not None:
        query = query.where(Lesson.subject_id == subject_id)
    wanted_cycle = request.args.get("cycle")
    if wanted_cycle is not None:
        query = query.where(Lesson.school_cycle == cycle("cycle", wanted_cycle))
    wanted_grade = positive("grade", SCHOOL_CYCLES.get(wanted_cycle, max(SCHOOL_CYCLES.values())))
    if wanted_grade is not None:
        query = query.where(Lesson.school_grade == wanted_grade)
    term = request.args.get("q", "").strip()
    if len(term) > 200:
        raise invalid("q is longer than 200 characters")
    if term:
        rows = db.session.execute(query.with_only_columns(Lesson.id, Lesson.title).order_by(None))
        query = query.where(Lesson.id.in_(
            [row.id for row in rows if searchable(term) in searchable(row.title)]))
    return query


def show(record_id, status=200):
    return jsonify(lesson_json(find(lessons(), Lesson, record_id))), status


# --- writing ------------------------------------------------------------------

# Concurrency: the lesson is locked first, then what authorizes the change, in the
# same order as the assignment routes. All held until commit.

def lock_assignment(teacher_id, wanted):
    """A usable assignment of this teacher to (subject_id, cycle, grade)."""
    subject_id, school_cycle, school_grade = wanted
    lock_teacher(teacher_id)
    lock_subject(subject_id, [(school_cycle, school_grade)])
    if not lock_row(Assignment, Assignment.teacher_id == teacher_id,
                    Assignment.subject_id == subject_id,
                    Assignment.school_cycle == school_cycle,
                    Assignment.school_grade == school_grade):
        raise ApiError(403, "not_assigned",
                       "The teacher is not assigned to this subject and level")


def is_assigned(teacher_id, wanted):
    """For changes by the teacher that withdraw or keep content as it is."""
    subject_id, school_cycle, school_grade = wanted
    if not lock_row(Assignment, Assignment.teacher_id == teacher_id,
                    Assignment.subject_id == subject_id,
                    Assignment.school_cycle == school_cycle,
                    Assignment.school_grade == school_grade):
        raise ApiError(403, "not_assigned",
                       "The teacher is not assigned to this subject and level")


def transaction(apply):
    """All of it is committed, or nothing."""
    try:
        result = apply()
        db.session.commit()
        return result
    except ApiError:
        db.session.rollback()
        raise


def locked(lesson):
    """Lock the lesson and reload it: it may just have changed."""
    if not lock_row(Lesson, Lesson.id == lesson.id):
        raise ApiError(404, "not_found", "Resource not found")
    db.session.refresh(lesson)
    return lesson


def create(teacher_id, data):
    check_level(data)
    wanted = target(data)

    def apply():
        lock_assignment(teacher_id, wanted)
        if data["display_order"] is None:  # after the last one of the same target
            last = db.session.scalar(select(func.max(Lesson.display_order)).where(
                Lesson.teacher_id == teacher_id, Lesson.subject_id == data["subject_id"],
                Lesson.school_cycle == data["school_cycle"],
                Lesson.school_grade == data["school_grade"]))
            data["display_order"] = 0 if last is None else min(last + 1, MAX_ID)
        lesson = Lesson(teacher_id=teacher_id, **data)
        db.session.add(lesson)
        return lesson

    return show(transaction(apply).id, 201)


def update(lesson, by_teacher):
    data = json_body(FIELDS)
    check_level(data)

    def apply():
        locked(lesson)
        if lesson.status == "archived":
            raise ApiError(409, "lesson_archived", "An archived lesson cannot be changed")
        old, new = current_target(lesson), target(data)
        if by_teacher:
            # A teacher must still hold the assignment to edit the lesson at all.
            lock_assignment(lesson.teacher_id, old)
        if new != old:
            lock_assignment(lesson.teacher_id, new)
        for name, value in data.items():
            setattr(lesson, name, value)

    transaction(apply)
    db.session.expire(lesson)  # reload the subject relationship
    return show(lesson.id)


def publish(lesson):
    def apply():
        locked(lesson)
        if lesson.status == "archived":
            raise ApiError(409, "lesson_archived", "An archived lesson cannot be published")
        # Needed from everyone, also when it is already published.
        lock_assignment(lesson.teacher_id, current_target(lesson))
        lesson.status = "published"

    transaction(apply)
    return show(lesson.id)


def unpublish(lesson):
    """Published -> draft. It only withdraws content, so no assignment is needed."""
    def apply():
        locked(lesson)
        if lesson.status == "archived":
            raise ApiError(409, "lesson_archived", "An archived lesson must be restored first")
        lesson.status = "draft"

    transaction(apply)
    return show(lesson.id)


def restore(lesson):
    """Archived -> draft. Publishing it again still needs a usable assignment."""
    def apply():
        locked(lesson)
        if lesson.status == "published":
            raise ApiError(409, "lesson_not_archived", "This lesson is not archived")
        lesson.status = "draft"

    transaction(apply)
    return show(lesson.id)


def archive(lesson, by_teacher):
    def apply():
        locked(lesson)
        if by_teacher:
            is_assigned(lesson.teacher_id, current_target(lesson))
        lesson.status = "archived"

    transaction(apply)
    return show(lesson.id)


# --- administrator ------------------------------------------------------------

@admin_lessons_bp.get("/lessons")
@admin_only
def list_all():
    query = filtered(lessons())
    teacher_id = positive("teacher_id", MAX_ID)
    if teacher_id is not None:
        query = query.where(Lesson.teacher_id == teacher_id)
    hospital_id = positive("hospital_id", MAX_ID)
    if hospital_id is not None:
        query = query.where(Lesson.teacher_id.in_(
            select(TeacherProfile.id).where(TeacherProfile.hospital_id == hospital_id)))
    return paginate(query, lesson_json)


@admin_lessons_bp.get("/lessons/statistics")
@admin_only
def statistics():
    """Counts per status, overall and for every subject and level that has lessons."""
    rows = db.session.execute(
        select(Subject.id, Subject.name, Lesson.school_cycle, Lesson.school_grade,
               Lesson.status, func.count())
        .select_from(Lesson)
        .join(Subject, Subject.id == Lesson.subject_id)
        .group_by(Subject.id, Subject.name, Lesson.school_cycle, Lesson.school_grade,
                  Lesson.status)
        .order_by(Subject.name, Subject.id, CYCLE_ORDER, Lesson.school_grade))
    totals = dict.fromkeys(("total", *LESSON_STATUSES), 0)
    groups = {}
    for subject_id, name, school_cycle, school_grade, status, count in rows:
        group = groups.setdefault((subject_id, school_cycle, school_grade), {
            "subject": {"id": subject_id, "name": name}, "school_cycle": school_cycle,
            "school_grade": school_grade, **dict.fromkeys(totals, 0)})
        for counts in (totals, group):
            counts[status] += count
            counts["total"] += count
    return jsonify(totals=totals, groups=list(groups.values()))


@admin_lessons_bp.post("/lessons")
@admin_only
def create_for_teacher():
    data = json_body({"teacher_id": reference, **NEW_FIELDS})
    return create(data.pop("teacher_id"), data)


@admin_lessons_bp.get(f"/lessons/{ID}")
@admin_only
def details(record_id):
    return show(record_id)


@admin_lessons_bp.put(f"/lessons/{ID}")
@admin_only
def change(record_id):
    return update(find(lessons(), Lesson, record_id), by_teacher=False)


@admin_lessons_bp.post(f"/lessons/{ID}/publish")
@admin_only
def publish_any(record_id):
    return publish(find(lessons(), Lesson, record_id))


@admin_lessons_bp.post(f"/lessons/{ID}/archive")
@admin_only
def archive_any(record_id):
    return archive(find(lessons(), Lesson, record_id), by_teacher=False)


@admin_lessons_bp.post(f"/lessons/{ID}/unpublish")
@admin_only
def unpublish_any(record_id):
    return unpublish(find(lessons(), Lesson, record_id))


@admin_lessons_bp.post(f"/lessons/{ID}/restore")
@admin_only
def restore_any(record_id):
    return restore(find(lessons(), Lesson, record_id))


# --- teacher ------------------------------------------------------------------

@teacher_lessons_bp.get("/lessons")
@active_hospital_teacher_required
def list_own():
    return paginate(filtered(own_lessons()), lesson_json)


@teacher_lessons_bp.post("/lessons")
@active_hospital_teacher_required
def create_own():
    # No teacher_id: it is refused as an unknown field.
    return create(current_user.teacher_profile.id, json_body(NEW_FIELDS))


@teacher_lessons_bp.get(f"/lessons/{ID}")
@active_hospital_teacher_required
def own_details(record_id):
    return jsonify(lesson_json(find(own_lessons(), Lesson, record_id)))


@teacher_lessons_bp.put(f"/lessons/{ID}")
@active_hospital_teacher_required
def change_own(record_id):
    return update(find(own_lessons(), Lesson, record_id), by_teacher=True)


@teacher_lessons_bp.post(f"/lessons/{ID}/publish")
@active_hospital_teacher_required
def publish_own(record_id):
    return publish(find(own_lessons(), Lesson, record_id))


@teacher_lessons_bp.post(f"/lessons/{ID}/archive")
@active_hospital_teacher_required
def archive_own(record_id):
    return archive(find(own_lessons(), Lesson, record_id), by_teacher=True)
