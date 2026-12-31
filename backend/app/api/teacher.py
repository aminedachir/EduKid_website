"""The signed-in teacher's own profile. The assignment is changed by the administrator only.

GET /profile is the only route open to a teacher without an active hospital.
"""
from flask import Blueprint, g, jsonify
from flask_jwt_extended import current_user
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from ..authz import roles_required
from ..extensions import db
from ..models import ChildProfile, Role, StudyGroup
from ..teacher_access import active_hospital_teacher_required
from ..teaching import teaching_targets
from .accounts import (MAX_ID, ApiError, assigned_hospital_json, find, json_body,
                       register_errors, save, teaching_json, text, user_json)

teacher_bp = Blueprint("teacher", __name__)
register_errors(teacher_bp)

teacher_only = roles_required(Role.TEACHER)


def profile_json():
    teacher = current_user.teacher_profile
    if teacher is None:
        raise ApiError(403, "forbidden", "This account has no teacher profile")
    user = user_json(current_user)
    return jsonify(**{name: user[name] for name in
                      ("full_name", "email", "is_active", "created_at")},
                   specialization=teacher.specialization, **teaching_json(teacher),
                   hospital=assigned_hospital_json(teacher.hospital))


@teacher_bp.get("/profile")
@teacher_only
def profile():
    # No parameters: the teacher and the hospital come from the signed-in account.
    return profile_json()


@teacher_bp.put("/settings")
@active_hospital_teacher_required
def update_settings():
    """Replaces the two personal fields; an omitted specialization is cleared."""
    # Everything else (email, role, is_active, hospital_id...) is refused as unknown.
    data = json_body({"full_name": text(150), "specialization": text(150, False)})

    def apply():
        current_user.full_name = data["full_name"]
        current_user.teacher_profile.specialization = data["specialization"]

    save(apply)
    return profile_json()


@teacher_bp.get("/teaching-targets")
@active_hospital_teacher_required
def list_targets():
    # No parameters: the teacher comes from the signed-in account.
    return jsonify(items=teaching_targets(current_user.teacher_profile.id))


# Groups are read-only: the hospital manages them.
def own_groups():
    return (select(StudyGroup)
            .where(StudyGroup.teacher_id == current_user.teacher_profile.id,
                   StudyGroup.hospital_id == g.teacher_hospital_id)
            .order_by(StudyGroup.name_key, StudyGroup.id))


def group_json(group):
    return {"id": group.id, "name": group.name, "school_cycle": group.school_cycle,
            "school_grade": group.school_grade, "children_count": group.children_count}


def child_json(child):
    """Listed field by field: no username, email, birth date or consent."""
    return {"id": child.id, "full_name": child.user.full_name,
            "school_cycle": child.school_cycle, "school_grade": child.school_grade,
            "is_active": child.user.is_active}


@teacher_bp.get("/groups")
@active_hospital_teacher_required
def list_groups():
    return jsonify(items=[group_json(group) for group in db.session.scalars(own_groups())])


@teacher_bp.get(f"/groups/<int(max={MAX_ID}):record_id>")
@active_hospital_teacher_required
def get_group(record_id):
    group = find(own_groups(), StudyGroup, record_id)
    children = db.session.scalars(
        select(ChildProfile).options(joinedload(ChildProfile.user))
        .where(ChildProfile.group_id == group.id,
               ChildProfile.hospital_id == g.teacher_hospital_id))
    ordered = sorted(children, key=lambda c: (c.user.full_name.casefold(), c.id))
    return jsonify(**group_json(group), children=[child_json(c) for c in ordered])
