from flask import Blueprint, jsonify
from flask_jwt_extended import current_user

from ..authz import roles_required
from ..models import ChildProfile, Role
from .accounts import (CHILDREN, MAX_ID, ApiError, create_account, find, paginate,
                       profile_json, register_errors, set_status, update_account)

hospital_bp = Blueprint("hospital", __name__)
register_errors(hospital_bp)

hospital_only = roles_required(Role.HOSPITAL)
ID = f"<int(max={MAX_ID}):record_id>"


def own_hospital():
    """The hospital is always derived from the signed-in user."""
    if current_user.hospital is None:
        raise ApiError(403, "forbidden", "This account has no hospital profile")
    return current_user.hospital


def own_children():
    # Every read and write goes through this filter.
    return CHILDREN.query().where(ChildProfile.hospital_id == own_hospital().id)


def serialize(child):
    return profile_json(CHILDREN, child)


@hospital_bp.post("/children")
@hospital_only
def create_child():
    return create_account(CHILDREN, hospital=own_hospital())


@hospital_bp.get("/children")
@hospital_only
def list_children():
    return paginate(own_children(), serialize)


@hospital_bp.get(f"/children/{ID}")
@hospital_only
def get_child(record_id):
    return jsonify(serialize(find(own_children(), ChildProfile, record_id)))


@hospital_bp.put(f"/children/{ID}")
@hospital_only
def update_child(record_id):
    return update_account(CHILDREN, find(own_children(), ChildProfile, record_id))


@hospital_bp.patch(f"/children/{ID}/status")
@hospital_only
def child_status(record_id):
    child = find(own_children(), ChildProfile, record_id)
    set_status(child.user)
    return jsonify(serialize(child))
