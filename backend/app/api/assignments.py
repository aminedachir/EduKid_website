"""Which subjects and school levels each teacher may teach. Read only.

Nothing is assigned directly: a teacher may teach the levels of the groups the
hospital gave them, in every active subject taught at those levels. The list is
computed on each request. The old teacher_subject_assignments table is kept for
its data but no longer grants anything.
"""
from typing import NamedTuple

from flask import Blueprint, g, jsonify, request
from flask_jwt_extended import current_user
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ..authz import Permission, permission_required
from ..extensions import db
from ..models import (SCHOOL_CYCLES, Hospital, Lesson, StudyGroup, Subject, SubjectLevel,
                      TeacherProfile, User)
from ..teacher_access import active_hospital_teacher_required
from .accounts import (MAX_ID, ApiError, cycle, invalid, page_args, positive,
                       register_errors, searchable)
from .hospital import hospital_only, own_hospital
from .hospital_groups import lock_active_teacher, lock_row

admin_assignments_bp = Blueprint("admin_assignments", __name__)
hospital_assignments_bp = Blueprint("hospital_assignments", __name__)
teacher_assignments_bp = Blueprint("teacher_assignments", __name__)
for blueprint in (admin_assignments_bp, hospital_assignments_bp, teacher_assignments_bp):
    register_errors(blueprint)

admin_only = permission_required(Permission.MANAGE_TEACHERS)

CYCLE_ORDER = list(SCHOOL_CYCLES)


class Target(NamedTuple):
    teacher: TeacherProfile
    subject: Subject
    school_cycle: str
    school_grade: int


# --- reading ------------------------------------------------------------------

def group_levels(teacher_ids):
    """{teacher_id: {(cycle, grade)}} from the groups of the teacher's own hospital."""
    rows = db.session.execute(
        select(StudyGroup.teacher_id, StudyGroup.school_cycle, StudyGroup.school_grade)
        .join(TeacherProfile, (TeacherProfile.id == StudyGroup.teacher_id)
              & (TeacherProfile.hospital_id == StudyGroup.hospital_id))
        .where(StudyGroup.teacher_id.in_(teacher_ids))
        .distinct())
    found = {}
    for teacher_id, school_cycle, school_grade in rows:
        found.setdefault(teacher_id, set()).add((school_cycle, school_grade))
    return found


def targets(*conditions):
    """What the matching teachers may teach, ordered by teacher, subject and level.

    Besides the active subjects of each level, a subject that has since been
    deactivated or has lost the level is listed while the teacher still has
    lessons there, with the reason in its issues.
    """
    teachers = {teacher.id: teacher for teacher in db.session.scalars(
        select(TeacherProfile).where(*conditions)
        .options(selectinload(TeacherProfile.user),
                 selectinload(TeacherProfile.hospital).selectinload(Hospital.user)))}
    levels = group_levels(list(teachers))
    if not levels:
        return []
    subjects = {subject.id: subject for subject in db.session.scalars(select(Subject))}
    taught = [(subject.id, (x.school_cycle, x.school_grade))
              for subject in subjects.values() if subject.is_active for x in subject.levels]
    found = {(teacher_id, subject_id, *level)
             for teacher_id, allowed in levels.items()
             for subject_id, level in taught if level in allowed}
    written = db.session.execute(
        select(Lesson.teacher_id, Lesson.subject_id, Lesson.school_cycle, Lesson.school_grade)
        .where(Lesson.teacher_id.in_(list(levels)), Lesson.status != "archived")
        .distinct())
    found.update(tuple(row) for row in written if (row[2], row[3]) in levels[row[0]])
    ordered = sorted(found, key=lambda x: (x[0], subjects[x[1]].name_key, x[1],
                                           CYCLE_ORDER.index(x[2]), x[3]))
    return [Target(teachers[teacher_id], subjects[subject_id], school_cycle, school_grade)
            for teacher_id, subject_id, school_cycle, school_grade in ordered]


def issues(item):
    """Why the target is not usable now; empty when it is."""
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
    """What a teacher sees of what they may teach."""
    return {"id": f"{item.teacher.id}:{item.subject.id}:{item.school_cycle}:{item.school_grade}",
            "subject": {"id": item.subject.id, "name": item.subject.name,
                        "is_active": item.subject.is_active},
            "school_cycle": item.school_cycle, "school_grade": item.school_grade,
            "issues": issues(item)}


def assignment_json(item):
    """Adds who teaches: for the administrator and the teacher's hospital."""
    teacher, hospital = item.teacher, item.teacher.hospital
    return {**own_json(item),
            "teacher": {"id": teacher.id, "full_name": teacher.user.full_name,
                        "is_active": teacher.user.is_active},
            "hospital": None if hospital is None else {
                "id": hospital.id, "institution_name": hospital.institution_name,
                "is_active": hospital.user.is_active}}


def page_of(*scope):
    """One page of targets, filtered by ?q= (teacher's name or email), ?teacher_id=,
    ?subject_id=, ?cycle= and ?grade=. scope limits the teachers."""
    term = request.args.get("q", "").strip()
    if len(term) > 200:
        raise invalid("q is longer than 200 characters")
    wanted_teacher = positive("teacher_id", MAX_ID)
    wanted_subject = positive("subject_id", MAX_ID)
    wanted_cycle = request.args.get("cycle")
    if wanted_cycle is not None:
        cycle("cycle", wanted_cycle)
    wanted_grade = positive("grade", SCHOOL_CYCLES.get(wanted_cycle, max(SCHOOL_CYCLES.values())))
    page, per_page = page_args()

    conditions = list(scope)
    if wanted_teacher is not None:
        conditions.append(TeacherProfile.id == wanted_teacher)
    if term:
        wanted = searchable(term)
        rows = db.session.execute(select(TeacherProfile.id, User.full_name, User.email)
                                  .join(TeacherProfile.user).where(*scope))
        conditions.append(TeacherProfile.id.in_(
            [row[0] for row in rows if any(wanted in searchable(v or "") for v in row[1:])]))
    found = [item for item in targets(*conditions)
             if (wanted_subject is None or item.subject.id == wanted_subject)
             and (wanted_cycle is None or item.school_cycle == wanted_cycle)
             and (wanted_grade is None or item.school_grade == wanted_grade)]
    start = (page - 1) * per_page
    return jsonify(items=[assignment_json(item) for item in found[start:start + per_page]],
                   page=page, per_page=per_page, total=len(found))


# --- checks for writing lessons -----------------------------------------------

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


# --- routes, all read only ----------------------------------------------------

@admin_assignments_bp.get("/assignments")
@admin_only
def list_all():
    return page_of()


@hospital_assignments_bp.get("/assignments")
@hospital_only
def list_hospital():
    # Scoped by the teacher's current hospital, taken from the signed-in account.
    return page_of(TeacherProfile.hospital_id == own_hospital().id)


@teacher_assignments_bp.get("/assignments")
@active_hospital_teacher_required
def list_own():
    # No parameters: the teacher comes from the signed-in account.
    rows = targets(TeacherProfile.id == current_user.teacher_profile.id,
                   TeacherProfile.hospital_id == g.teacher_hospital_id)
    return jsonify(items=[own_json(item) for item in rows])
