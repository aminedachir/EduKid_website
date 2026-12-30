"""The administrator's own profile, platform information and display preference."""
import re

from flask import Blueprint, jsonify
from flask_jwt_extended import current_user

from ..authz import Permission, permission_required
from ..extensions import db
from ..models import PlatformSettings, UserPreference
from .accounts import invalid, json_body, register_errors, save, text, user_json

settings_bp = Blueprint("settings", __name__)
register_errors(settings_bp)

admin_only = permission_required(Permission.MANAGE_SYSTEM)


def contact_email(name, value):
    value = text(254, required=False)(name, value)
    if value is None:
        return None
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
        raise invalid(f"{name} must be an email address")
    return value.lower()


def contact_phone(name, value):
    value = text(30, required=False)(name, value)
    if value is not None and not (re.fullmatch(r"[0-9+() .-]+", value)
                                  and len(re.findall("[0-9]", value)) >= 6):
        raise invalid(f"{name} must be a phone number")
    return value


PLATFORM = {"platform_name": text(100), "description": text(500, False),
            "contact_email": contact_email, "contact_phone": contact_phone}


@settings_bp.get("/profile")
@admin_only
def get_profile():
    return jsonify(user_json(current_user))


@settings_bp.put("/profile")
@admin_only
def update_profile():
    # Only the name: role, status, email and password are refused as unknown fields.
    data = json_body({"full_name": text(150)})
    save(lambda: setattr(current_user, "full_name", data["full_name"]))
    return jsonify(user_json(current_user))


def platform_json(row):
    if row is None:  # nothing saved yet
        return {"platform_name": "EduKid", "description": None,
                "contact_email": None, "contact_phone": None}
    return {name: getattr(row, name) for name in PLATFORM}


@settings_bp.get("/settings/platform")
@admin_only
def get_platform():
    return jsonify(platform_json(db.session.get(PlatformSettings, 1)))


@settings_bp.put("/settings/platform")
@admin_only
def update_platform():
    data = json_body(PLATFORM)

    def apply():
        row = db.session.get(PlatformSettings, 1) or PlatformSettings(id=1)
        for name, value in data.items():
            setattr(row, name, value)
        db.session.add(row)
        return row

    return jsonify(platform_json(save(apply)))


def appearance_json():
    row = db.session.get(UserPreference, current_user.id)
    return {"reduce_motion": bool(row and row.reduce_motion)}


@settings_bp.get("/settings/appearance")
@admin_only
def get_appearance():
    return jsonify(appearance_json())


@settings_bp.put("/settings/appearance")
@admin_only
def update_appearance():
    def boolean(name, value):
        if type(value) is not bool:
            raise invalid(f"{name} must be true or false")
        return value

    data = json_body({"reduce_motion": boolean})

    def apply():
        row = db.session.get(UserPreference, current_user.id) or UserPreference(user_id=current_user.id)
        row.reduce_motion = data["reduce_motion"]
        db.session.add(row)

    save(apply)
    return jsonify(appearance_json())
