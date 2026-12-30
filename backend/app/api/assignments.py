"""Which subjects and school levels each teacher teaches.

The administrator manages assignments. A hospital reads those of its own
teachers and a teacher reads their own; those two routes are GET only.
Assignments have no link with study groups.
"""
from flask import Blueprint, g, jsonify, request
from flask_jwt_extended import current_user
from sqlalchemy import case, delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from ..authz import Permission, permission_required
from ..extensions import db
from ..models import (SCHOOL_CYCLES, Hospital, Subject, SubjectLevel, TeacherProfile,
                      TeacherSubjectAssignment as Assignment, User)
from ..teacher_access import active_hospital_teacher_required
from .accounts import (MAX_ID, ApiError, cycle, find, invalid, json_body, paginate,
                       positive, register_errors, searchable)
from .hospital import hospital_only, own_hospital
from .hospital_groups import lock_active_teacher, lock_row, reference
from .subjects import levels as level_list

admin_assignments_bp = Blueprint("admin_assignments", __name__)
hospital_assignments_bp = Blueprint("hospital_assignments", __name__)
teacher_assignments_bp = Blueprint("teacher_assignments", __name__)
for blueprint in (admin_assignments_bp, hospital_assignments_bp, teacher_assignments_bp):
    register_errors(blueprint)

# ADMIN only, the same permission that manages the teachers themselves.
admin_only = permission_required(Permission.MANAGE_TEACHERS)

ID = f"<int(max={MAX_ID}):record_id>"
CYCLE_ORDER = case({name: order for order, name in enumerate(SCHOOL_CYCLES)},
                   value=Assignment.school_cycle)


# --- reading ------------------------------------------------------------------

def assignments():
    return (select(Assignment).join(Assignment.subject)
            .options(selectinload(Assignment.teacher).selectinload(TeacherProfile.user),
                     selectinload(Assignment.teacher).selectinload(TeacherProfile.hospital)
                     .selectinload(Hospital.user),
                     selectinload(Assignment.subject))
            .order_by(Assignment.teacher_id, Subject.name_key, CYCLE_ORDER,
                      Assignment.school_grade, Assignment.id))


def issues(item):
    """Why the assignment is not usable now; empty when it is."""
    found = []
    if not item.teacher.user.is_active:
        found.append("teacher_inactive")
    hospital = item.teacher.hospital
    if hospital is None:
        found.append("no_hospital")
    elif not hospital.user.is_active:
        found.append("hospital_inactive")
    if not item.subject.is_active:
        found.append("subject_inactive")
    if not any((x.school_cycle, x.school_grade) == (item.school_cycle, item.school_grade)
               for x in item.subject.levels):
        found.append("level_unsupported")
    return found


def own_json(item):
    """What a teacher sees of their own assignment."""
    return {"id": item.id,
            "subject": {"id": item.subject.id, "name": item.subject.name,
                        "is_active": item.subject.is_active},
            "school_cycle": item.school_cycle, "school_grade": item.school_grade,
            "created_at": item.created_at.date().isoformat(), "issues": issues(item)}


def assignment_json(item):
    """Adds who teaches: for the administrator and the teacher's hospital."""
    teacher, hospital = item.teacher, item.teacher.hospital
    return {**own_json(item),
            "teacher": {"id": teacher.id, "full_name": teacher.user.full_name,
                        "is_active": teacher.user.is_active},
            "hospital": None if hospital is None else {
                "id": hospital.id, "institution_name": hospital.institution_name,
                "is_active": hospital.user.is_active}}


def filtered(query, scope=None):
    """?q= (teacher's name or email), ?teacher_id=, ?subject_id=, ?cycle=, ?grade=.

    scope limits the teachers that may be searched.
    """
    term = request.args.get("q", "").strip()
    if len(term) > 200:
        raise invalid("q is longer than 200 characters")
    if term:
        wanted = searchable(term)
        rows = select(TeacherProfile.id, User.full_name, User.email).join(TeacherProfile.user)
        if scope is not None:
            rows = rows.where(scope)
        query = query.where(Assignment.teacher_id.in_(
            [row[0] for row in db.session.execute(rows)
             if any(wanted in searchable(value or "") for value in row[1:])]))
    for name, column in (("teacher_id", Assignment.teacher_id),
                         ("subject_id", Assignment.subject_id)):
        value = positive(name, MAX_ID)
        if value is not None:
            query = query.where(column == value)
    wanted_cycle = request.args.get("cycle")
    if wanted_cycle is not None:
        query = query.where(Assignment.school_cycle == cycle("cycle", wanted_cycle))
    wanted_grade = positive("grade", SCHOOL_CYCLES.get(wanted_cycle, max(SCHOOL_CYCLES.values())))
    if wanted_grade is not None:
        query = query.where(Assignment.school_grade == wanted_grade)
    return query


# --- rules of a new or changed assignment -------------------------------------

# Concurrency: each check is an update of the row it depends on, so it holds
# until commit. A deactivation or a change of levels waits, or is seen here.

def lock_teacher(teacher_id):
    """An existing, active teacher of an active hospital."""
    if db.session.get(TeacherProfile, teacher_id) is None:
        raise ApiError(400, "invalid_teacher", "This teacher does not exist")
    if not lock_active_teacher(teacher_id):
        raise ApiError(400, "teacher_inactive", "This teacher's account is inactive")
    hospital_user = (select(Hospital.user_id)
                     .join(TeacherProfile, TeacherProfile.hospital_id == Hospital.id)
                     .where(TeacherProfile.id == teacher_id).scalar_subquery())
    if not lock_row(User, User.id == hospital_user, User.is_active.is_(True)):
        raise ApiError(400, "hospital_inactive",
                       "The teacher needs an assigned and active hospital")


def lock_subject(subject_id, wanted):
    """An active subject that is taught at every wanted (cycle, grade)."""
    if not lock_row(Subject, Subject.id == subject_id, Subject.is_active.is_(True)):
        raise ApiError(400, "invalid_subject", "This subject does not exist or is inactive")
    rows = db.session.execute(select(SubjectLevel.school_cycle, SubjectLevel.school_grade)
                              .where(SubjectLevel.subject_id == subject_id))
    if set(wanted) - {tuple(row) for row in rows}:
        raise ApiError(400, "level_unsupported", "The subject is not taught at this level")


def duplicate():
    return ApiError(409, "assignment_exists", "The teacher already has this assignment")


def taken(teacher_id, subject_id, wanted, ignore=None):
    rows = db.session.execute(
        select(Assignment.id, Assignment.school_cycle, Assignment.school_grade)
        .where(Assignment.teacher_id == teacher_id, Assignment.subject_id == subject_id))
    return any((row[1], row[2]) in wanted and row[0] != ignore for row in rows)


def transaction(apply):
    """All of it is committed, or nothing."""
    try:
        result = apply()
        db.session.commit()
        return result
    except ApiError:
        db.session.rollback()
        raise
    except IntegrityError:  # for example the same assignment saved concurrently
        db.session.rollback()
        raise duplicate() from None


def one_or_many_levels(name, value):
    found = level_list(name, value)
    if not found:
        raise invalid(f"{name} needs at least one level")
    return sorted(found)


# --- administrator ------------------------------------------------------------

@admin_assignments_bp.get("/assignments")
@admin_only
def list_all():
    return paginate(filtered(assignments()), assignment_json)


@admin_assignments_bp.post("/assignments")
@admin_only
def create():
    """One teacher, one subject, one or more levels."""
    data = json_body({"teacher_id": reference, "subject_id": reference,
                      "levels": one_or_many_levels})
    teacher_id, subject_id, wanted = data["teacher_id"], data["subject_id"], data["levels"]

    def apply():
        lock_teacher(teacher_id)
        lock_subject(subject_id, wanted)
        if taken(teacher_id, subject_id, wanted):
            raise duplicate()
        made = [Assignment(teacher_id=teacher_id, subject_id=subject_id,
                           school_cycle=level[0], school_grade=level[1]) for level in wanted]
        db.session.add_all(made)
        return made

    ids = [item.id for item in transaction(apply)]
    rows = db.session.scalars(assignments().where(Assignment.id.in_(ids)))
    return jsonify(items=[assignment_json(item) for item in rows]), 201


def level_reference(name, value):
    if type(value) is not int or not 1 <= value <= max(SCHOOL_CYCLES.values()):
        raise invalid(f"{name} is not a school grade")
    return value


@admin_assignments_bp.put(f"/assignments/{ID}")
@admin_only
def update(record_id):
    """Changes the subject or level. To change the teacher, delete and create."""
    item = find(assignments(), Assignment, record_id)
    data = json_body({"subject_id": reference, "school_cycle": cycle,
                      "school_grade": level_reference})
    level = (data["school_cycle"], data["school_grade"])
    teacher_id = item.teacher_id
    # Saving without a change is allowed even if the assignment became unusable.
    if (data["subject_id"], *level) != (item.subject_id, item.school_cycle, item.school_grade):
        def apply():
            lock_teacher(teacher_id)
            lock_subject(data["subject_id"], [level])
            if not lock_row(Assignment, Assignment.id == record_id):
                raise ApiError(404, "not_found", "Resource not found")
            if taken(teacher_id, data["subject_id"], [level], ignore=record_id):
                raise duplicate()
            for name, value in data.items():
                setattr(item, name, value)

        transaction(apply)
        db.session.expire(item)  # reload the subject relationship
    return jsonify(assignment_json(find(assignments(), Assignment, record_id)))


@admin_assignments_bp.delete(f"/assignments/{ID}")
@admin_only
def remove(record_id):
    """Removing is always allowed, whatever the state of the teacher or subject."""
    result = db.session.execute(delete(Assignment).where(Assignment.id == record_id))
    if not result.rowcount:
        db.session.rollback()
        raise ApiError(404, "not_found", "Resource not found")
    db.session.commit()
    return "", 204


# --- hospital and teacher, read only ------------------------------------------

@hospital_assignments_bp.get("/assignments")
@hospital_only
def list_hospital():
    # Scoped by the teacher's current hospital, taken from the signed-in account.
    scope = TeacherProfile.hospital_id == own_hospital().id
    query = assignments().where(
        Assignment.teacher_id.in_(select(TeacherProfile.id).where(scope)))
    return paginate(filtered(query, scope), assignment_json)


@teacher_assignments_bp.get("/assignments")
@active_hospital_teacher_required
def list_own():
    # No parameters: the teacher comes from the signed-in account.
    rows = db.session.scalars(assignments().where(
        Assignment.teacher_id == current_user.teacher_profile.id,
        Assignment.teacher.has(TeacherProfile.hospital_id == g.teacher_hospital_id)))
    return jsonify(items=[own_json(item) for item in rows])
