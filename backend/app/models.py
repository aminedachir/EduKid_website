import enum
import re
from datetime import date, datetime, timezone

from sqlalchemy.orm import validates
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db

MIN_PASSWORD_LENGTH = 8
USERNAME_PATTERN = re.compile(r"[a-z0-9._-]{3,32}")
# Years in each school cycle: 1AP-5AP, 1AM-4AM and 1AS-3AS.
SCHOOL_CYCLES = {"PRIMAIRE": 5, "CEM": 4, "LYCEE": 3}
SCHOOL_LEVEL_CHECK = " OR ".join(
    f"(school_cycle = '{cycle}' AND school_grade BETWEEN 1 AND {years})"
    for cycle, years in SCHOOL_CYCLES.items())


# Primary teacher categories. MIDDLE and SECONDARY teachers have a subject instead.
TEACHER_CATEGORIES = ("GENERAL", "FRENCH", "ENGLISH")
# Normalized subject names (accents removed) that make a subject French or English.
LANGUAGE_KEYS = {
    **dict.fromkeys(("french", "francais", "langue francaise", "الفرنسية", "اللغة الفرنسية"),
                    "FRENCH"),
    **dict.fromkeys(("english", "anglais", "langue anglaise", "الانجليزية",
                     "اللغة الانجليزية"), "ENGLISH"),
}
LESSON_FORMATS = ("text", "pdf", "video")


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
        # Children sign in with a username; every other role needs an email.
        db.CheckConstraint(
            "(role = 'CHILD' AND username IS NOT NULL) OR "
            "(role <> 'CHILD' AND username IS NULL AND email IS NOT NULL)", name="identity"),
        db.CheckConstraint(
            "username = lower(username) AND length(username) BETWEEN 3 AND 32",
            name="username_format"),
    )

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(254), unique=True)
    # Stored in lower case, which makes uniqueness case-insensitive.
    username = db.Column(db.String(32), unique=True)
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
        if value is None:
            return None
        email = (value or "").strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ValueError("Invalid email address")
        return email

    @validates("username")
    def normalize_username(self, _key, value):
        if value is None:
            return None
        username = value.strip().lower()
        if not USERNAME_PATTERN.fullmatch(username):
            raise ValueError("Username needs 3 to 32 characters: a-z, 0-9, dot, underscore, hyphen")
        return username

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
    teachers = db.relationship("TeacherProfile", back_populates="hospital", passive_deletes="all")

    @validates("user")
    def validate_user(self, _key, user):
        return require_role(user, Role.HOSPITAL)


class ChildProfile(db.Model):
    __tablename__ = "child_profiles"
    __table_args__ = (
        *profile_constraints(Role.CHILD),
        db.CheckConstraint(SCHOOL_LEVEL_CHECK, name="school_grade"),
        # A grouped child has the group's hospital and level (not checked while
        # group_id is empty). It also prevents deleting a group that has members.
        db.ForeignKeyConstraint(
            ["group_id", "hospital_id", "school_cycle", "school_grade"],
            ["study_groups.id", "study_groups.hospital_id",
             "study_groups.school_cycle", "study_groups.school_grade"]),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, unique=True)
    role = db.Column(role_type(), nullable=False, default=Role.CHILD)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id"), nullable=False, index=True)
    school_cycle = db.Column(db.String(10), nullable=False, default="PRIMAIRE",
                             server_default="PRIMAIRE")
    # The year inside the cycle.
    school_grade = db.Column(db.Integer, nullable=False)
    # When the hospital confirmed parental consent; empty for earlier accounts.
    guardian_consent_at = db.Column(db.DateTime(timezone=True))
    date_of_birth = db.Column(db.Date)
    # One group at most; empty means "Non affecté".
    group_id = db.Column(db.Integer, index=True)
    created_at = timestamp()

    user = db.relationship("User", back_populates="child_profile")
    hospital = db.relationship("Hospital", back_populates="children")
    # Read-only: assign group_id. A writable relationship over the composite key
    # could clear hospital_id or the level.
    group = db.relationship("StudyGroup", viewonly=True, foreign_keys=[group_id],
                            primaryjoin="ChildProfile.group_id == StudyGroup.id")

    @validates("user")
    def validate_user(self, _key, user):
        return require_role(user, Role.CHILD)

    @validates("school_grade")
    def validate_grade(self, _key, value):
        if type(value) is not int or not 1 <= value <= 5:
            raise ValueError("School grade must be an integer from 1 to 5")
        return value

    @validates("school_cycle")
    def validate_cycle(self, _key, value):
        if value not in SCHOOL_CYCLES:
            raise ValueError("Unknown school cycle")
        return value

    @validates("date_of_birth")
    def validate_birth_date(self, _key, value):
        if value is not None and value > date.today():
            raise ValueError("Date of birth cannot be in the future")
        return value


class TeacherProfile(db.Model):
    __tablename__ = "teacher_profiles"
    __table_args__ = (
        *profile_constraints(Role.TEACHER),
        # Target of the groups' foreign key: a teacher with groups cannot change hospital.
        db.UniqueConstraint("id", "hospital_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, unique=True)
    role = db.Column(role_type(), nullable=False, default=Role.TEACHER)
    specialization = db.Column(db.String(150))
    # Exactly one hospital per teacher. Empty only for accounts created before
    # this column existed, until the administrator assigns one.
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id"), index=True)
    # What the teacher may teach (see teaching.py). The cycle uses the same codes as
    # children: PRIMAIRE (primary), CEM (middle) and LYCEE (secondary). Empty only for
    # earlier accounts, which may not write lessons until the administrator fills it.
    teaching_cycle = db.Column(db.String(10))
    teacher_category = db.Column(db.String(10))  # PRIMAIRE only
    teaching_subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id"))  # CEM, LYCEE
    created_at = timestamp()

    user = db.relationship("User", back_populates="teacher_profile")
    teaching_subject = db.relationship("Subject", viewonly=True)
    hospital = db.relationship("Hospital", back_populates="teachers")

    @validates("user")
    def validate_user(self, _key, user):
        return require_role(user, Role.TEACHER)


class StudyGroup(db.Model):
    """A hospital's educational group: one teacher, children of one school level."""

    __tablename__ = "study_groups"
    __table_args__ = (
        db.UniqueConstraint("hospital_id", "name_key"),
        # Target of the children's foreign key.
        db.UniqueConstraint("id", "hospital_id", "school_cycle", "school_grade"),
        # The teacher belongs to the group's hospital.
        db.ForeignKeyConstraint(["teacher_id", "hospital_id"],
                                ["teacher_profiles.id", "teacher_profiles.hospital_id"]),
        db.CheckConstraint(SCHOOL_LEVEL_CHECK, name="school_grade"),
    )

    id = db.Column(db.Integer, primary_key=True)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id"), nullable=False)
    teacher_id = db.Column(db.Integer, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    # The name without case, accents or extra spaces: what must be unique.
    name_key = db.Column(db.Text, nullable=False)
    school_cycle = db.Column(db.String(10), nullable=False)
    school_grade = db.Column(db.Integer, nullable=False)
    created_at = timestamp()
    updated_at = timestamp(onupdate=utcnow)

    teacher = db.relationship("TeacherProfile", viewonly=True, foreign_keys=[teacher_id],
                              primaryjoin="StudyGroup.teacher_id == TeacherProfile.id")


StudyGroup.children_count = db.column_property(
    db.select(db.func.count(ChildProfile.id))
    .where(ChildProfile.group_id == StudyGroup.id)
    .correlate_except(ChildProfile).scalar_subquery())


class RevokedSession(db.Model):
    """A logged-out login session: all of its tokens are refused."""

    __tablename__ = "revoked_sessions"

    session_id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    # After this moment every token of the session has expired: the row can be purged.
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    revoked_at = timestamp()


class PlatformSettings(db.Model):
    """A single row (id 1) describing the platform."""

    __tablename__ = "platform_settings"
    __table_args__ = (db.CheckConstraint("id = 1", name="single_row"),)

    id = db.Column(db.Integer, primary_key=True, autoincrement=False, default=1)
    platform_name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(500))
    contact_email = db.Column(db.String(254))
    contact_phone = db.Column(db.String(30))
    updated_at = timestamp(onupdate=utcnow)


class UserPreference(db.Model):
    """Display preferences of one account."""

    __tablename__ = "user_preferences"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                        primary_key=True, autoincrement=False)
    reduce_motion = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())


class Subject(db.Model):
    """A school subject managed by the administrator. Deactivated, never deleted."""

    __tablename__ = "subjects"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    # The name without case, accents or extra spaces: what must be unique.
    name_key = db.Column(db.Text, nullable=False, unique=True)
    # "FRENCH" or "ENGLISH" for those languages, else empty. Set from the name and
    # never cleared, so that renaming French does not open it to other teachers.
    language = db.Column(db.String(10))
    description = db.Column(db.String(500))
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    created_at = timestamp()
    updated_at = timestamp(onupdate=utcnow)

    levels = db.relationship("SubjectLevel", cascade="all, delete-orphan", lazy="selectin")

    @validates("name_key")
    def mark_language(self, _key, value):
        if value in LANGUAGE_KEYS:
            self.language = LANGUAGE_KEYS[value]
        return value


class SubjectLevel(db.Model):
    """One school level a subject is taught at, written like a child's level."""

    __tablename__ = "subject_levels"
    __table_args__ = (db.CheckConstraint(SCHOOL_LEVEL_CHECK, name="school_grade"),)

    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id"), primary_key=True)
    school_cycle = db.Column(db.String(10), primary_key=True)
    school_grade = db.Column(db.Integer, primary_key=True, autoincrement=False)


class TeacherSubjectAssignment(db.Model):
    """Before Phase 9.2: one subject at one level. Kept so no data is lost.

    It no longer grants or restricts anything: see teaching.py.

    Independent of study groups. Kept when the teacher, the hospital or the
    subject is deactivated, or the subject loses the level: whether it is usable
    is computed when it is read, never stored. There is deliberately no foreign
    key to subject_levels, so that the administrator can still edit levels.
    """

    __tablename__ = "teacher_subject_assignments"
    __table_args__ = (
        db.UniqueConstraint("teacher_id", "subject_id", "school_cycle", "school_grade",
                            name="uq_teacher_subject_assignments_target"),
        db.CheckConstraint(SCHOOL_LEVEL_CHECK, name="school_grade"),
    )

    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teacher_profiles.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id"), nullable=False, index=True)
    school_cycle = db.Column(db.String(10), nullable=False)
    school_grade = db.Column(db.Integer, nullable=False)
    created_at = timestamp()
    updated_at = timestamp(onupdate=utcnow)

    teacher = db.relationship("TeacherProfile", viewonly=True)
    subject = db.relationship("Subject", viewonly=True)


LESSON_STATUSES = ("draft", "published", "archived")


class Lesson(db.Model):
    """A lesson written by one teacher for one subject at one school level.

    No hospital column: a lesson follows its teacher. Archived, never deleted.
    """

    __tablename__ = "lessons"
    __table_args__ = (
        db.CheckConstraint(SCHOOL_LEVEL_CHECK, name="school_grade"),
        db.CheckConstraint("status IN ('draft','published','archived')", name="status"),
        db.CheckConstraint("display_order >= 0", name="display_order"),
        db.Index("ix_lessons_teacher_target", "teacher_id", "subject_id", "school_cycle",
                 "school_grade"),
    )

    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teacher_profiles.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id"), nullable=False, index=True)
    school_cycle = db.Column(db.String(10), nullable=False)
    school_grade = db.Column(db.Integer, nullable=False)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.String(2000))
    status = db.Column(db.String(10), nullable=False, default="draft", server_default="draft")
    display_order = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    created_at = timestamp()
    updated_at = timestamp(onupdate=utcnow)
    # One of LESSON_FORMATS; empty for lessons without a chosen format.
    content_format = db.Column(db.String(10))

    # Validated blocks (see api/lesson_content.py). Deferred: lists never load it.
    content = db.deferred(db.Column(db.JSON(none_as_null=True)))

    teacher = db.relationship("TeacherProfile", viewonly=True)
    subject = db.relationship("Subject", viewonly=True)


RESOURCE_FILE_KINDS = ("pdf", "image")
RESOURCE_LINK_KINDS = ("video", "link")


class LessonResource(db.Model):
    """A file (kept in the database) or an external link attached to a lesson."""

    __tablename__ = "lesson_resources"
    __table_args__ = (db.CheckConstraint(
        "(kind IN ('pdf','image') AND url IS NULL AND data IS NOT NULL "
        "AND mime_type IS NOT NULL AND size IS NOT NULL) OR "
        "(kind IN ('video','link') AND url IS NOT NULL AND data IS NULL "
        "AND mime_type IS NULL AND size IS NULL)", name="source"),)

    id = db.Column(db.Integer, primary_key=True)
    lesson_id = db.Column(db.Integer, db.ForeignKey("lessons.id"), nullable=False, index=True)
    kind = db.Column(db.String(10), nullable=False)
    name = db.Column(db.String(150), nullable=False)
    url = db.Column(db.String(2000))
    mime_type = db.Column(db.String(50))
    size = db.Column(db.Integer)
    data = db.deferred(db.Column(db.LargeBinary))
    created_at = timestamp()


IN_PROGRESS, COMPLETED = "IN_PROGRESS", "COMPLETED"


class LessonProgress(db.Model):
    """One child's progress on one lesson. No row means the lesson is not started.

    Kept when the lesson is no longer available to the child; it is only hidden.
    """

    __tablename__ = "lesson_progress"
    __table_args__ = (
        db.UniqueConstraint("child_id", "lesson_id"),
        db.CheckConstraint(
            "(status = 'IN_PROGRESS' AND completed_at IS NULL) OR "
            "(status = 'COMPLETED' AND completed_at IS NOT NULL)", name="state"),
    )

    id = db.Column(db.Integer, primary_key=True)
    child_id = db.Column(db.Integer, db.ForeignKey("child_profiles.id"), nullable=False)
    lesson_id = db.Column(db.Integer, db.ForeignKey("lessons.id"), nullable=False)
    status = db.Column(db.String(11), nullable=False)
    first_opened_at = timestamp()
    completed_at = db.Column(db.DateTime(timezone=True))
    updated_at = timestamp(onupdate=utcnow)
