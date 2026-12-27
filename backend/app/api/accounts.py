"""Validation and account operations shared by the admin and hospital APIs."""
import re
from datetime import date

from flask import jsonify, request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import contains_eager

from ..extensions import db
from ..models import ChildProfile, Hospital, Role, TeacherProfile, User

MAX_ID = 2_147_483_647


class ApiError(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message


def register_errors(blueprint):
    @blueprint.errorhandler(ApiError)
    def handle(exc):
        return jsonify(error=exc.code, message=exc.message), exc.status

    @blueprint.after_request
    def no_store(response):
        response.headers["Cache-Control"] = "no-store"
        return response


def invalid(message):
    return ApiError(400, "invalid_request", message)


# --- input validation ---------------------------------------------------------

def text(maximum, required=True):
    def parse(name, value):
        if value is None and not required:
            return None
        if not isinstance(value, str):
            raise invalid(f"{name} must be a string")
        value = value.strip()
        if not value:
            if required:
                raise invalid(f"{name} is required")
            return None
        # Reject NUL and lone surrogates, which databases cannot store.
        if len(value) > maximum or re.search("[\x00\ud800-\udfff]", value):
            raise invalid(f"{name} is invalid or longer than {maximum} characters")
        return value
    return parse


def grade(name, value):
    if type(value) is not int or not 1 <= value <= 5:
        raise invalid(f"{name} must be an integer from 1 to 5")
    return value


def birth_date(name, value):
    if value is None:
        return None
    try:
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError
        parsed = date.fromisoformat(value)
    except ValueError:
        raise invalid(f"{name} must be a date written YYYY-MM-DD") from None
    if parsed > date.today():
        raise invalid(f"{name} cannot be in the future")
    return parsed


def password(name, value):
    if (not isinstance(value, str) or not 8 <= len(value) <= 1024
            or re.search("[\ud800-\udfff]", value)):
        raise invalid(f"{name} must be 8 to 1024 characters")
    return value


def json_body(fields):
    """Parse the body against {name: parser}. Unknown fields (role, hospital_id...) are refused."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise invalid("A JSON object is required")
    unknown = sorted(set(data) - set(fields))
    if unknown:
        raise invalid(f"Unknown or forbidden fields: {', '.join(unknown)}")
    return {name: parse(name, data.get(name)) for name, parse in fields.items()}


# --- account types ------------------------------------------------------------

USER_FIELDS = {"full_name": text(150), "email": text(254)}


class AccountType:
    def __init__(self, model, role, fields):
        self.model, self.role, self.fields = model, role, fields

    def query(self):
        return (select(self.model).join(self.model.user)
                .options(contains_eager(self.model.user)).order_by(self.model.id))


HOSPITALS = AccountType(Hospital, Role.HOSPITAL, {
    "institution_name": text(200), "address": text(300, False), "phone": text(30, False)})
TEACHERS = AccountType(TeacherProfile, Role.TEACHER, {"specialization": text(150, False)})
CHILDREN = AccountType(ChildProfile, Role.CHILD, {
    "school_grade": grade, "date_of_birth": birth_date})


def user_json(user):
    return {"id": user.id, "full_name": user.full_name, "email": user.email,
            "role": user.role.value, "is_active": user.is_active,
            "created_at": user.created_at.date().isoformat()}


def profile_json(kind, profile):
    data = {"id": profile.id, "user": user_json(profile.user)}
    for name in kind.fields:
        value = getattr(profile, name)
        data[name] = value.isoformat() if isinstance(value, date) else value
    if kind is CHILDREN:
        data["hospital_id"] = profile.hospital_id
    return data


# --- operations ---------------------------------------------------------------

def paginate(query, serialize):
    def number(name, default, maximum):
        raw = request.args.get(name, str(default))
        if not (raw.isascii() and raw.isdigit() and len(raw) < 10 and 1 <= int(raw) <= maximum):
            raise invalid(f"{name} must be between 1 and {maximum}")
        return int(raw)

    page, per_page = number("page", 1, 1_000_000), number("per_page", 20, 100)
    total = db.session.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = db.session.scalars(query.limit(per_page).offset((page - 1) * per_page)).all()
    return jsonify(items=[serialize(row) for row in rows], page=page,
                   per_page=per_page, total=total)


def find(query, model, record_id):
    """404 both for a missing record and for one outside the caller's scope."""
    record = db.session.scalars(query.where(model.id == record_id)).first()
    if record is None:
        raise ApiError(404, "not_found", "Resource not found")
    return record


def ensure_email_free(email, user_id=None):
    owner = db.session.scalar(select(User.id).where(User.email == email.lower()))
    if owner is not None and owner != user_id:
        raise ApiError(409, "email_taken", "An account with this email already exists")


def save(apply):
    """Run the changes and commit them as one transaction."""
    try:
        result = apply()
        db.session.commit()
        return result
    except ValueError as exc:  # raised by the model validators
        db.session.rollback()
        raise invalid(str(exc)) from None
    except IntegrityError:
        db.session.rollback()
        raise ApiError(409, "conflict", "The account conflicts with existing data") from None


def create_account(kind, **links):
    data = json_body({**USER_FIELDS, **kind.fields, "temporary_password": password})
    ensure_email_free(data["email"])

    def apply():
        # The role comes from the endpoint, never from the request.
        user = User(full_name=data["full_name"], email=data["email"], role=kind.role)
        user.set_password(data["temporary_password"])
        profile = kind.model(user=user, **links, **{n: data[n] for n in kind.fields})
        db.session.add_all([user, profile])
        return profile

    return jsonify(profile_json(kind, save(apply))), 201


def update_account(kind, profile):
    """PUT: replaces the editable fields; omitted optional fields are cleared."""
    data = json_body({**USER_FIELDS, **kind.fields})
    ensure_email_free(data["email"], profile.user_id)

    def apply():
        profile.user.full_name, profile.user.email = data["full_name"], data["email"]
        for name in kind.fields:
            setattr(profile, name, data[name])

    save(apply)
    return jsonify(profile_json(kind, profile))


def set_status(user):
    def boolean(name, value):
        if type(value) is not bool:
            raise invalid(f"{name} must be true or false")
        return value

    active = json_body({"is_active": boolean})["is_active"]
    save(lambda: setattr(user, "is_active", active))
