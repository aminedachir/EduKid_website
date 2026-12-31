"""Validation and account operations shared by the admin and hospital APIs."""
import re
import unicodedata
from datetime import date

from flask import jsonify, request
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import contains_eager, selectinload

from ..extensions import db
from ..models import (SCHOOL_CYCLES, TEACHER_CATEGORIES, USERNAME_PATTERN, ChildProfile,
                      Hospital, Role, StudyGroup, Subject, TeacherProfile, User, utcnow)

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


def username(name, value):
    value = value.strip().lower() if isinstance(value, str) else ""
    if not USERNAME_PATTERN.fullmatch(value):
        raise invalid(f"{name} must be 3 to 32 characters: a-z, 0-9, dot, underscore, hyphen")
    return value


def grade(name, value):
    if type(value) is not int or not 1 <= value <= 5:
        raise invalid(f"{name} must be an integer from 1 to 5")
    return value


def cycle(name, value):
    if not isinstance(value, str) or value not in SCHOOL_CYCLES:
        raise invalid(f"{name} must be one of: {', '.join(SCHOOL_CYCLES)}")
    return value


def hospital_reference(name, value):
    if type(value) is not int or not 1 <= value <= MAX_ID:
        raise invalid(f"{name} is required and must be a hospital id")
    return value


def optional(parse):
    return lambda name, value: None if value is None else parse(name, value)


def category(name, value):
    if not isinstance(value, str) or value not in TEACHER_CATEGORIES:
        raise invalid(f"{name} must be one of: {', '.join(TEACHER_CATEGORIES)}")
    return value


def subject_reference(name, value):
    if type(value) is not int or not 1 <= value <= MAX_ID:
        raise invalid(f"{name} must be a subject id")
    return value


def check_teaching(data, current=None):
    """A primary teacher has a category; a middle or secondary teacher has one subject."""
    chosen, kind = data["teaching_cycle"], data["teacher_category"]
    subject_id = data["teaching_subject_id"]
    if chosen is None:
        raise invalid("teaching_cycle is required")
    if chosen == "PRIMAIRE":
        if kind is None or subject_id is not None:
            raise invalid("A primary teacher needs teacher_category and no teaching subject")
        return
    if kind is not None or subject_id is None:
        raise invalid("A middle or secondary teacher needs teaching_subject_id and no category")
    # Keeping the current subject is allowed, even one deactivated since.
    if current and (chosen, subject_id) == (current.teaching_cycle, current.teaching_subject_id):
        return
    subject = db.session.get(Subject, subject_id)
    if subject is None or not subject.is_active:
        raise ApiError(400, "invalid_subject", "This subject does not exist or is inactive")
    if not any(level.school_cycle == chosen for level in subject.levels):
        raise ApiError(400, "level_unsupported", "The subject is not taught in this cycle")


def teaching_json(teacher):
    subject = teacher.teaching_subject
    return {"teaching_cycle": teacher.teaching_cycle,
            "teacher_category": teacher.teacher_category,
            "teaching_subject_id": teacher.teaching_subject_id,
            "teaching_subject": subject and {"id": subject.id, "name": subject.name}}


def check_hospital(data, current=None):
    """A new assignment needs an existing, active hospital. Keeping one is always allowed."""
    if "hospital_id" not in data or data["hospital_id"] == current:
        return
    hospital = db.session.get(Hospital, data["hospital_id"])
    if hospital is None or not hospital.user.is_active:
        raise ApiError(400, "invalid_hospital", "This hospital does not exist or is inactive")


def check_level(data):
    """The year must exist in the cycle: there is no 5AM or 4AS."""
    if "school_cycle" in data and data["school_grade"] > SCHOOL_CYCLES[data["school_cycle"]]:
        raise invalid(f"school_grade does not exist in the {data['school_cycle']} cycle")


def check_groups(kind, data, profile):
    """A grouped child keeps its level; a teacher with groups keeps the hospital."""
    if (kind is CHILDREN and profile.group_id is not None
            and (data["school_cycle"], data["school_grade"])
            != (profile.school_cycle, profile.school_grade)):
        raise ApiError(409, "child_in_group",
                       "Remove the child from the group before changing the school level")
    if (kind is TEACHERS and data["hospital_id"] != profile.hospital_id
            and db.session.scalar(select(StudyGroup.id)
                                  .where(StudyGroup.teacher_id == profile.id).limit(1))):
        raise ApiError(409, "teacher_has_groups",
                       "Reassign or delete this teacher's groups before changing hospital")


def consent(name, value):
    if value is not True:
        raise invalid(f"{name} must be true: parental consent is required")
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

class AccountType:
    def __init__(self, model, role, fields):
        self.model, self.role, self.fields = model, role, fields
        # What the account signs in with.
        self.identity = "username" if role is Role.CHILD else "email"

    @property
    def user_fields(self):
        parser = username if self.identity == "username" else text(254)
        return {"full_name": text(150), self.identity: parser}

    def query(self):
        query = (select(self.model).join(self.model.user)
                 .options(contains_eager(self.model.user)).order_by(self.model.id))
        if self.role is Role.TEACHER:
            query = query.options(selectinload(TeacherProfile.hospital)
                                  .selectinload(Hospital.user),
                                  selectinload(TeacherProfile.teaching_subject))
        return query


HOSPITALS = AccountType(Hospital, Role.HOSPITAL, {
    "institution_name": text(200), "address": text(300, False), "phone": text(30, False)})
TEACHERS = AccountType(TeacherProfile, Role.TEACHER, {
    "specialization": text(150, False), "hospital_id": hospital_reference,
    "teaching_cycle": optional(cycle), "teacher_category": optional(category),
    "teaching_subject_id": optional(subject_reference)})
CHILDREN = AccountType(ChildProfile, Role.CHILD, {
    "school_cycle": cycle, "school_grade": grade, "date_of_birth": birth_date})


def user_json(user):
    return {"id": user.id, "full_name": user.full_name, "email": user.email,
            "username": user.username, "role": user.role.value, "is_active": user.is_active,
            "created_at": user.created_at.date().isoformat()}


def assigned_hospital_json(hospital):
    if hospital is None:
        return None
    return {"id": hospital.id, "institution_name": hospital.institution_name,
            "is_active": hospital.user.is_active}


def profile_json(kind, profile):
    data = {"id": profile.id, "user": user_json(profile.user)}
    for name in kind.fields:
        value = getattr(profile, name)
        data[name] = value.isoformat() if isinstance(value, date) else value
    if kind is TEACHERS:
        data["hospital"] = assigned_hospital_json(profile.hospital)
        data.update(teaching_json(profile))
    if kind is CHILDREN:
        data["hospital_id"] = profile.hospital_id
        given = profile.guardian_consent_at
        data["guardian_consent_at"] = given.date().isoformat() if given else None
    return data


# --- list filters -------------------------------------------------------------

def searchable(value):
    """Lower case without accents, identical on SQLite and PostgreSQL."""
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def filter_accounts(query, model, columns, scope=None):
    """Optional ?q=<part of any of the columns> and ?status=active|inactive.

    scope is a condition on the rows that may be searched.
    """
    status = request.args.get("status")
    if status is not None:
        if status not in ("active", "inactive"):
            raise invalid("status must be active or inactive")
        query = query.where(User.is_active.is_(status == "active"))

    term = request.args.get("q", "").strip()
    if len(term) > 200:
        raise invalid("q is longer than 200 characters")
    if term:
        # Matched here because SQLite cannot ignore the case of accented letters.
        # There are few enough accounts for this to stay cheap.
        wanted = searchable(term)
        rows = select(model.id, *columns)
        if model is not User:
            rows = rows.join(model.user)
        if scope is not None:
            rows = rows.where(scope)
        query = query.where(model.id.in_(
            [row[0] for row in db.session.execute(rows)
             if any(wanted in searchable(v or "") for v in row[1:])]))
    return query


def positive(name, maximum):
    """An optional whole number from the query string, from 1 to maximum."""
    raw = request.args.get(name)
    if raw is None:
        return None
    if not (raw.isascii() and raw.isdigit() and len(raw) <= 10 and 1 <= int(raw) <= maximum):
        raise invalid(f"{name} must be between 1 and {maximum}")
    return int(raw)


def filter_child_fields(query, scope=None):
    """?q= (name or username), ?status=, ?cycle= and ?grade=, all combinable."""
    query = filter_accounts(query, ChildProfile, [User.full_name, User.username], scope)
    wanted_cycle = request.args.get("cycle")
    if wanted_cycle is not None:
        query = query.where(ChildProfile.school_cycle == cycle("cycle", wanted_cycle))
    wanted = positive("grade", SCHOOL_CYCLES.get(wanted_cycle, max(SCHOOL_CYCLES.values())))
    if wanted is not None:
        query = query.where(ChildProfile.school_grade == wanted)
    return query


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


def ensure_identity_free(field, value, user_id=None):
    column = getattr(User, field)
    owner = db.session.scalar(select(User.id).where(column == value.lower()))
    if owner is not None and owner != user_id:
        raise ApiError(409, f"{field}_taken", f"An account with this {field} already exists")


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


def create_account(kind, serialize=None, **links):
    extra = {"temporary_password": password}
    if kind is CHILDREN:
        extra["guardian_consent"] = consent
    data = json_body({**kind.user_fields, **kind.fields, **extra})
    check_level(data)
    check_hospital(data)
    if kind is TEACHERS:
        check_teaching(data)
    ensure_identity_free(kind.identity, data[kind.identity])

    def apply():
        # The role comes from the endpoint, never from the request.
        user = User(full_name=data["full_name"], role=kind.role,
                    **{kind.identity: data[kind.identity]})
        user.set_password(data["temporary_password"])
        profile = kind.model(user=user, **links, **{n: data[n] for n in kind.fields})
        if kind is CHILDREN:
            profile.guardian_consent_at = utcnow()  # server time, never the client's
        db.session.add_all([user, profile])
        return profile

    profile = save(apply)
    return jsonify(serialize(profile) if serialize else profile_json(kind, profile)), 201


def update_account(kind, profile, serialize=None):
    """PUT: replaces the editable fields; omitted optional fields are cleared."""
    data = json_body({**kind.user_fields, **kind.fields})
    check_level(data)
    if kind is TEACHERS:
        check_hospital(data, current=profile.hospital_id)
        check_teaching(data, current=profile)
    check_groups(kind, data, profile)
    ensure_identity_free(kind.identity, data[kind.identity], profile.user_id)

    def apply():
        if kind is TEACHERS:  # a lesson being written by this teacher waits, or we do
            db.session.execute(update(User).where(User.id == profile.user_id)
                               .values(updated_at=User.updated_at)
                               .execution_options(synchronize_session=False))
        profile.user.full_name = data["full_name"]
        setattr(profile.user, kind.identity, data[kind.identity])
        for name in kind.fields:
            setattr(profile, name, data[name])

    save(apply)
    if kind is TEACHERS:
        db.session.expire(profile, ["teaching_subject"])
    return jsonify(serialize(profile) if serialize else profile_json(kind, profile))


def set_status(user):
    def boolean(name, value):
        if type(value) is not bool:
            raise invalid(f"{name} must be true or false")
        return value

    active = json_body({"is_active": boolean})["is_active"]
    save(lambda: setattr(user, "is_active", active))
