import enum
import re
from datetime import date, datetime, timezone

from sqlalchemy.orm import validates
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db

MIN_PASSWORD_LENGTH = 8


class Role(str, enum.Enum):
    ADMIN = "ADMIN"
    HOSPITAL = "HOSPITAL"
    TEACHER = "TEACHER"
    CHILD = "CHILD"


def role_type():
    return db.Enum(Role, native_enum=False, create_constraint=False, length=16)


def utcnow():
    return datetime.now(timezone.utc)


def timestamp(**kwargs):
    return db.Column(db.DateTime(timezone=True), nullable=False,
                     default=utcnow, server_default=db.func.now(), **kwargs)


class User(db.Model):
    __tablename__ = "users"
    __table_args__ = (
        # Target of the profiles' (user_id, role) foreign keys.
        db.UniqueConstraint("id", "role"),
        db.CheckConstraint("role IN ('ADMIN','HOSPITAL','TEACHER','CHILD')", name="role"),
        db.CheckConstraint("email = lower(email)", name="email_lowercase"),
    )

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(254), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(role_type(), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    created_at = timestamp()
    updated_at = timestamp(onupdate=utcnow)

    hospital = db.relationship("Hospital", back_populates="user", uselist=False, passive_deletes="all")
    child_profile = db.relationship("ChildProfile", back_populates="user", uselist=False, passive_deletes="all")
    teacher_profile = db.relationship("TeacherProfile", back_populates="user", uselist=False, passive_deletes="all")

    @validates("email")
    def normalize_email(self, _key, value):
        email = (value or "").strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ValueError("Invalid email address")
        return email

    @validates("role")
    def validate_role(self, _key, value):
        role = Role(value)  # raises ValueError for unknown roles
        if self.role is not None and role != self.role:
            raise ValueError("A user's role cannot be changed")
        return role

    def set_password(self, password: str) -> None:
        if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
            raise ValueError(f"Password needs at least {MIN_PASSWORD_LENGTH} characters")
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


def profile_constraints(role: Role):
    """The database itself refuses a profile whose user has another role."""
    return (
        db.ForeignKeyConstraint(["user_id", "role"], ["users.id", "users.role"]),
        db.CheckConstraint(f"role = '{role.value}'", name="role"),
    )


def require_role(user, role: Role):
    if user is not None and user.role != role:
        raise ValueError(f"This profile requires a {role.value} user")
    return user


class Hospital(db.Model):
    __tablename__ = "hospitals"
    __table_args__ = profile_constraints(Role.HOSPITAL)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, unique=True)
    role = db.Column(role_type(), nullable=False, default=Role.HOSPITAL)
    institution_name = db.Column(db.String(200), nullable=False)
    address = db.Column(db.String(300))
    phone = db.Column(db.String(30))
    created_at = timestamp()

    user = db.relationship("User", back_populates="hospital")
    children = db.relationship("ChildProfile", back_populates="hospital", passive_deletes="all")

    @validates("user")
    def validate_user(self, _key, user):
        return require_role(user, Role.HOSPITAL)


class ChildProfile(db.Model):
    __tablename__ = "child_profiles"
    __table_args__ = (
        *profile_constraints(Role.CHILD),
        db.CheckConstraint("school_grade BETWEEN 1 AND 5", name="school_grade"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, unique=True)
    role = db.Column(role_type(), nullable=False, default=Role.CHILD)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id"), nullable=False, index=True)
    school_grade = db.Column(db.Integer, nullable=False)
    date_of_birth = db.Column(db.Date)
    created_at = timestamp()

    user = db.relationship("User", back_populates="child_profile")
    hospital = db.relationship("Hospital", back_populates="children")

    @validates("user")
    def validate_user(self, _key, user):
        return require_role(user, Role.CHILD)

    @validates("school_grade")
    def validate_grade(self, _key, value):
        if type(value) is not int or not 1 <= value <= 5:
            raise ValueError("School grade must be an integer from 1 to 5")
        return value

    @validates("date_of_birth")
    def validate_birth_date(self, _key, value):
        if value is not None and value > date.today():
            raise ValueError("Date of birth cannot be in the future")
        return value


class TeacherProfile(db.Model):
    __tablename__ = "teacher_profiles"
    __table_args__ = profile_constraints(Role.TEACHER)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, unique=True)
    role = db.Column(role_type(), nullable=False, default=Role.TEACHER)
    specialization = db.Column(db.String(150))
    created_at = timestamp()

    user = db.relationship("User", back_populates="teacher_profile")

    @validates("user")
    def validate_user(self, _key, user):
        return require_role(user, Role.TEACHER)


class RevokedSession(db.Model):
    """A logged-out login session: all of its tokens are refused."""

    __tablename__ = "revoked_sessions"

    session_id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    # After this moment every token of the session has expired: the row can be purged.
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    revoked_at = timestamp()
