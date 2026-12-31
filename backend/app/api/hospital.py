from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import current_user
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import selectinload

from ..authz import roles_required
from ..extensions import db
from ..models import ChildProfile, Role, TeacherProfile, User
from ..statistics import hospital_statistics
from .accounts import (CHILDREN, MAX_ID, TEACHERS, ApiError, create_account,
                       filter_accounts, filter_child_fields, find, invalid, json_body,
                       paginate, positive, profile_json, register_errors, save, set_status, teaching_json, text,
                       update_account, user_json)
from .settings import contact_phone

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
    return (CHILDREN.query().where(ChildProfile.hospital_id == own_hospital().id)
            .options(selectinload(ChildProfile.group)))


def serialize(child):
    group = child.group
    return {**profile_json(CHILDREN, child),
            "group": {"id": group.id, "name": group.name} if group else None}


@hospital_bp.get("/profile")
@hospital_only
def profile():
    hospital = own_hospital()
    return jsonify(id=hospital.id, institution_name=hospital.institution_name)


def settings_json(hospital):
    """What a hospital may see about its own account, listed field by field."""
    user = user_json(hospital.user)
    return {"id": hospital.id, "institution_name": hospital.institution_name,
            "address": hospital.address, "phone": hospital.phone,
            **{name: user[name] for name in
               ("full_name", "email", "role", "is_active", "created_at")}}


@hospital_bp.get("/settings")
@hospital_only
def get_settings():
    return jsonify(settings_json(own_hospital()))


@hospital_bp.put("/settings")
@hospital_only
def update_settings():
    """Replaces the four editable fields; an omitted address or phone is cleared."""
    hospital = own_hospital()

    def phone(name, value):
        # A number stored earlier (the admin form accepts any text) stays valid,
        # so that it cannot block a change to another field.
        if hospital.phone is not None and value == hospital.phone:
            return value
        return contact_phone(name, value)

    # Everything else (email, role, is_active, ids, password...) is refused as unknown.
    data = json_body({"institution_name": text(200), "full_name": text(150),
                      "address": text(300, False), "phone": phone})

    def apply():
        hospital.user.full_name = data.pop("full_name")
        for name, value in data.items():
            setattr(hospital, name, value)

    save(apply)
    db.session.refresh(hospital)  # answer with what the database actually stored
    return jsonify(settings_json(hospital))


@hospital_bp.get("/statistics")
@hospital_only
def statistics():
    # No parameters: the hospital comes from the signed-in account only.
    try:
        return jsonify(hospital_statistics(own_hospital().id))
    except SQLAlchemyError:
        current_app.logger.exception("Hospital statistics failed")
        raise ApiError(503, "database_unavailable", "Statistics are temporarily unavailable")


@hospital_bp.post("/children")
@hospital_only
def create_child():
    return create_account(CHILDREN, serialize, hospital=own_hospital())


@hospital_bp.get("/children")
@hospital_only
def list_children():
    # No hospital_id filter here: the scope is always the signed-in hospital.
    scope = ChildProfile.hospital_id == own_hospital().id
    query = filter_child_fields(own_children(), scope)
    group_id = positive("group_id", MAX_ID)
    if group_id is not None:
        query = query.where(ChildProfile.group_id == group_id)
    group = request.args.get("group")
    if group is not None:
        if group != "none":
            raise invalid("group must be none")
        query = query.where(ChildProfile.group_id.is_(None))
    return paginate(query, serialize)


@hospital_bp.get(f"/children/{ID}")
@hospital_only
def get_child(record_id):
    return jsonify(serialize(find(own_children(), ChildProfile, record_id)))


@hospital_bp.put(f"/children/{ID}")
@hospital_only
def update_child(record_id):
    return update_account(CHILDREN, find(own_children(), ChildProfile, record_id), serialize)


@hospital_bp.patch(f"/children/{ID}/status")
@hospital_only
def child_status(record_id):
    child = find(own_children(), ChildProfile, record_id)
    set_status(child.user)
    return jsonify(serialize(child))


# Teachers are assigned by the administrator: a hospital can only read its own.
def own_teachers():
    return TEACHERS.query().where(TeacherProfile.hospital_id == own_hospital().id)


def teacher_json(teacher):
    return {"id": teacher.id, "full_name": teacher.user.full_name,
            "email": teacher.user.email, "specialization": teacher.specialization,
            "is_active": teacher.user.is_active, **teaching_json(teacher)}


@hospital_bp.get("/teachers")
@hospital_only
def list_teachers():
    scope = TeacherProfile.hospital_id == own_hospital().id
    query = filter_accounts(own_teachers(), TeacherProfile, [User.full_name, User.email], scope)
    return paginate(query, teacher_json)


@hospital_bp.get(f"/teachers/{ID}")
@hospital_only
def get_teacher(record_id):
    return jsonify(teacher_json(find(own_teachers(), TeacherProfile, record_id)))
