from flask import Blueprint, jsonify, request
from flask_jwt_extended import current_user
from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from ..authz import Permission, permission_required, roles_required
from ..extensions import db
from ..models import ChildProfile, Hospital, Role, TeacherProfile, User
from ..statistics import dashboard_statistics
from ..teaching import teaching_targets
from .accounts import (CHILDREN, HOSPITALS, MAX_ID, TEACHERS, ApiError, create_account,
                       filter_accounts, filter_child_fields, find, invalid, paginate,
                       positive, profile_json, register_errors,
                       set_status, update_account, user_json)

admin_bp = Blueprint("admin", __name__)
register_errors(admin_bp)

ID = f"<int(max={MAX_ID}):record_id>"


def filter_hospitals(query):
    return filter_accounts(query, Hospital, [Hospital.institution_name])


def filter_teachers(query):
    return filter_accounts(query, TeacherProfile, [User.full_name, User.email])


def filter_children(query):
    """The shared child filters plus ?hospital_id=, for the admin only."""
    query = filter_child_fields(query)
    hospital_id = positive("hospital_id", MAX_ID)
    if hospital_id is not None:
        query = query.where(ChildProfile.hospital_id == hospital_id)
    return query.options(selectinload(ChildProfile.hospital))


def admin_child_json(child):
    """The shared child fields plus the hospital's name, for global oversight."""
    return {**profile_json(CHILDREN, child), "hospital": {
        "id": child.hospital.id, "institution_name": child.hospital.institution_name}}


def register(name, kind, guard, can_create=True, filters=None, serialize=None):
    serialize = serialize or (lambda profile: profile_json(kind, profile))

    def collection():
        if request.method == "POST":
            return create_account(kind)
        query = filters(kind.query()) if filters else kind.query()
        return paginate(query, serialize)

    def item(record_id):
        profile = find(kind.query(), kind.model, record_id)
        if request.method == "PUT":
            return update_account(kind, profile)
        return jsonify(serialize(profile))

    def status(record_id):
        profile = find(kind.query(), kind.model, record_id)
        set_status(profile.user)
        return jsonify(serialize(profile))

    methods = ["GET", "POST"] if can_create else ["GET"]
    admin_bp.add_url_rule(f"/{name}", name, guard(collection), methods=methods)
    admin_bp.add_url_rule(f"/{name}/{ID}", f"{name}_item", guard(item), methods=["GET", "PUT"])
    admin_bp.add_url_rule(f"/{name}/{ID}/status", f"{name}_status", guard(status),
                          methods=["PATCH"])


register("hospitals", HOSPITALS, permission_required(Permission.MANAGE_HOSPITALS),
         filters=filter_hospitals)
register("teachers", TEACHERS, permission_required(Permission.MANAGE_TEACHERS),
         filters=filter_teachers)
# Children are registered by their hospital, so the admin cannot create them.
register("children", CHILDREN, roles_required(Role.ADMIN), can_create=False,
         filters=filter_children, serialize=admin_child_json)


@admin_bp.get(f"/teachers/{ID}/teaching-targets")
@permission_required(Permission.MANAGE_TEACHERS)
def teacher_targets(record_id):
    find(TEACHERS.query(), TeacherProfile, record_id)
    return jsonify(items=teaching_targets(record_id))


@admin_bp.get("/statistics")
@permission_required(Permission.MANAGE_SYSTEM)
def statistics():
    return jsonify(dashboard_statistics())


def profile_details(user):
    """Role-specific fields, listed one by one so nothing else can leak."""
    if user.role is Role.HOSPITAL and user.hospital:
        h = user.hospital
        return {"institution_name": h.institution_name, "address": h.address, "phone": h.phone}
    if user.role is Role.TEACHER and user.teacher_profile:
        return {"specialization": user.teacher_profile.specialization}
    if user.role is Role.CHILD and user.child_profile:
        child = user.child_profile
        born = child.date_of_birth
        return {"school_cycle": child.school_cycle, "school_grade": child.school_grade,
                "date_of_birth": born.isoformat() if born else None,
                "hospital": {"id": child.hospital.id,
                             "institution_name": child.hospital.institution_name}}
    return None


@admin_bp.get("/users")
@permission_required(Permission.MANAGE_USERS)
def list_users():
    """?q= (name, email or username), ?role= and ?status=, all combinable."""
    query = filter_accounts(select(User).order_by(User.id), User,
                            [User.full_name, User.email, User.username])
    role = request.args.get("role")
    if role is not None:
        if role not in Role.__members__:
            raise invalid("Unknown role filter")
        query = query.where(User.role == Role[role])
    return paginate(query, user_json)


@admin_bp.get(f"/users/{ID}")
@permission_required(Permission.MANAGE_USERS)
def get_user(record_id):
    # One query: the account joined to whichever profile it has.
    query = select(User).options(
        joinedload(User.hospital), joinedload(User.teacher_profile),
        joinedload(User.child_profile).joinedload(ChildProfile.hospital))
    user = find(query, User, record_id)
    return jsonify({**user_json(user), "profile": profile_details(user)})


@admin_bp.patch(f"/users/{ID}/status")
@permission_required(Permission.MANAGE_USERS)
def user_status(record_id):
    user = find(select(User), User, record_id)
    if user.id == current_user.id:
        raise ApiError(409, "own_account", "You cannot change the status of your own account")
    set_status(user)
    return jsonify(user_json(user))
