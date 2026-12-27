from flask import Blueprint, jsonify, request
from flask_jwt_extended import current_user
from sqlalchemy import select

from ..authz import Permission, permission_required, roles_required
from ..models import Role, User
from .accounts import (CHILDREN, HOSPITALS, MAX_ID, TEACHERS, ApiError, create_account,
                       find, invalid, paginate, profile_json, register_errors,
                       set_status, update_account, user_json)

admin_bp = Blueprint("admin", __name__)
register_errors(admin_bp)

ID = f"<int(max={MAX_ID}):record_id>"


def register(name, kind, guard, can_create=True):
    def collection():
        if request.method == "POST":
            return create_account(kind)
        return paginate(kind.query(), lambda p: profile_json(kind, p))

    def item(record_id):
        profile = find(kind.query(), kind.model, record_id)
        if request.method == "PUT":
            return update_account(kind, profile)
        return jsonify(profile_json(kind, profile))

    def status(record_id):
        profile = find(kind.query(), kind.model, record_id)
        set_status(profile.user)
        return jsonify(profile_json(kind, profile))

    methods = ["GET", "POST"] if can_create else ["GET"]
    admin_bp.add_url_rule(f"/{name}", name, guard(collection), methods=methods)
    admin_bp.add_url_rule(f"/{name}/{ID}", f"{name}_item", guard(item), methods=["GET", "PUT"])
    admin_bp.add_url_rule(f"/{name}/{ID}/status", f"{name}_status", guard(status),
                          methods=["PATCH"])


register("hospitals", HOSPITALS, permission_required(Permission.MANAGE_HOSPITALS))
register("teachers", TEACHERS, permission_required(Permission.MANAGE_TEACHERS))
# Children are registered by their hospital, so the admin cannot create them.
register("children", CHILDREN, roles_required(Role.ADMIN), can_create=False)


@admin_bp.get("/users")
@permission_required(Permission.MANAGE_USERS)
def list_users():
    query = select(User).order_by(User.id)
    role = request.args.get("role")
    if role is not None:
        if role not in Role.__members__:
            raise invalid("Unknown role filter")
        query = query.where(User.role == Role[role])
    return paginate(query, user_json)


@admin_bp.get(f"/users/{ID}")
@permission_required(Permission.MANAGE_USERS)
def get_user(record_id):
    return jsonify(user_json(find(select(User), User, record_id)))


@admin_bp.patch(f"/users/{ID}/status")
@permission_required(Permission.MANAGE_USERS)
def user_status(record_id):
    user = find(select(User), User, record_id)
    if user.id == current_user.id:
        raise ApiError(409, "own_account", "You cannot change the status of your own account")
    set_status(user)
    return jsonify(user_json(user))
