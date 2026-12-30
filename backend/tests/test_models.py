import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import ChildProfile, Hospital, Role, TeacherProfile, User

PASSWORD = "test-only-password"


def make_user(role, email=None):
    if role is Role.CHILD:  # for children, the optional argument is the username
        identity = {"username": email or "child"}
    else:
        identity = {"email": email or f"{role.value}@example.test"}
    user = User(full_name="Test", role=role, **identity)
    user.set_password(PASSWORD)
    db.session.add(user)
    return user


def make_hospital(email="h@example.test"):
    hospital = Hospital(user=make_user(Role.HOSPITAL, email), institution_name="CHU")
    db.session.add(hospital)
    return hospital


def commit_fails():
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


@pytest.mark.parametrize("role", list(Role))
def test_create_each_role(app, role):
    user = make_user(role)
    db.session.commit()
    assert user.role is role and user.is_active and user.created_at and user.updated_at


def test_password_is_hashed(app):
    user = make_user(Role.ADMIN)
    db.session.commit()
    assert PASSWORD not in user.password_hash
    assert user.check_password(PASSWORD) and not user.check_password("wrong-password")
    with pytest.raises(ValueError):
        user.set_password("short")


def test_email_is_normalized_and_unique(app):
    assert make_user(Role.ADMIN, "  A@Example.TEST ").email == "a@example.test"
    db.session.commit()
    make_user(Role.TEACHER, "a@example.test")
    commit_fails()


def test_invalid_or_changed_role_is_rejected(app):
    with pytest.raises(ValueError):
        User(role="SUPERUSER")
    with pytest.raises(ValueError):
        make_user(Role.CHILD).role = Role.ADMIN


@pytest.mark.parametrize("grade", [1, 5])
def test_valid_grades(app, grade):
    db.session.add(ChildProfile(user=make_user(Role.CHILD), hospital=make_hospital(), school_grade=grade))
    db.session.commit()


@pytest.mark.parametrize("grade", [0, 6, 2.5, "3", True, None])
def test_invalid_grades(app, grade):
    with pytest.raises(ValueError):
        ChildProfile(school_grade=grade)


def test_database_enforces_grade(app):
    db.session.add(ChildProfile(user=make_user(Role.CHILD), hospital=make_hospital(), school_grade=2))
    db.session.commit()
    with pytest.raises(IntegrityError):
        db.session.execute(text("UPDATE child_profiles SET school_grade = 9"))


def test_hospital_children_and_profiles(app):
    hospital = make_hospital()
    for n in (1, 2):
        db.session.add(ChildProfile(user=make_user(Role.CHILD, f"child{n}"),
                                    hospital=hospital, school_grade=n))
    teacher = TeacherProfile(user=make_user(Role.TEACHER))
    db.session.add(teacher)
    db.session.commit()
    assert len(hospital.children) == 2
    assert all(c.hospital is hospital and c.user.child_profile is c for c in hospital.children)
    assert hospital.user.hospital is hospital
    assert teacher.user.teacher_profile is teacher


def test_child_requires_a_hospital(app):
    db.session.add(ChildProfile(user=make_user(Role.CHILD), school_grade=1))
    commit_fails()


def test_one_profile_per_user(app):
    user = make_hospital().user
    db.session.commit()
    db.session.add(Hospital(user_id=user.id, institution_name="Other"))
    commit_fails()


@pytest.mark.parametrize("model", [Hospital, ChildProfile, TeacherProfile])
def test_wrong_role_is_rejected(app, model):
    with pytest.raises(ValueError):
        model(user=User(role=Role.ADMIN))


def test_database_rejects_wrong_role_by_id(app):
    admin = make_user(Role.ADMIN)
    db.session.commit()
    db.session.add(TeacherProfile(user_id=admin.id))
    commit_fails()
