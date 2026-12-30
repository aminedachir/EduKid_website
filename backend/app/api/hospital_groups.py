"""The signed-in hospital's groups and the children's assignment to them.

Every query is limited to that hospital; a record of another one answers 404.
"""
from flask import Blueprint, jsonify, request
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from ..extensions import db
from ..models import SCHOOL_CYCLES, ChildProfile, StudyGroup, TeacherProfile, User
from .accounts import (MAX_ID, ApiError, check_level, cycle, find, grade, invalid,
                       json_body, paginate, positive, register_errors, save, searchable, text)
from .hospital import (ID, hospital_only, own_children, own_hospital, own_teachers,
                       serialize)

hospital_groups_bp = Blueprint("hospital_groups", __name__)
register_errors(hospital_groups_bp)


def name_key(name):
    """Equal for names that differ only by case, accents or spacing."""
    return " ".join(searchable(name).split())


def group_name(name, value):
    value = " ".join(text(100)(name, value).split())
    if not name_key(value):
        raise invalid(f"{name} is required")
    return value


def reference(name, value):
    if type(value) is not int or not 1 <= value <= MAX_ID:
        raise invalid(f"{name} must be an id")
    return value


FIELDS = {"name": group_name, "teacher_id": reference, "school_cycle": cycle,
          "school_grade": grade}


def own_groups():
    return (select(StudyGroup).where(StudyGroup.hospital_id == own_hospital().id)
            .options(selectinload(StudyGroup.teacher).selectinload(TeacherProfile.user))
            .order_by(StudyGroup.name_key, StudyGroup.id))


def group_json(group):
    teacher = group.teacher
    return {"id": group.id, "name": group.name, "school_cycle": group.school_cycle,
            "school_grade": group.school_grade, "children_count": group.children_count,
            "teacher": {"id": teacher.id, "full_name": teacher.user.full_name,
                        "is_active": teacher.user.is_active}}


def check_new_teacher(teacher_id):
    """A new assignment needs an active teacher of this hospital."""
    teacher = db.session.scalars(
        own_teachers().where(TeacherProfile.id == teacher_id)).first()
    if teacher is None or not teacher.user.is_active:
        raise invalid_teacher()


# Concurrency. The checks above and in the views read without locks, so anything
# that gives a teacher a group or a child repeats them inside its transaction,
# on locked rows. Lock order: the group first, then the teacher's user account.
# Deactivating a teacher updates that account row, so the two cannot overlap.

def lock_row(model, *conditions):
    """Lock the matching row until commit or rollback; False if none matches.

    An UPDATE that changes nothing, because SQLite ignores SELECT ... FOR UPDATE.
    PostgreSQL re-checks the conditions after waiting for a concurrent change.
    """
    result = db.session.execute(
        update(model).where(*conditions).values(updated_at=model.updated_at)
        .execution_options(synchronize_session=False))
    return result.rowcount == 1


def lock_group(group):
    """Lock the group, then reload it: its teacher may just have changed."""
    if not lock_row(StudyGroup, StudyGroup.id == group.id):
        raise ApiError(404, "not_found", "Resource not found")
    db.session.refresh(group)


def lock_active_teacher(teacher_id):
    """False if the teacher is inactive. Otherwise it stays active until commit."""
    user_id = (select(TeacherProfile.user_id)
               .where(TeacherProfile.id == teacher_id).scalar_subquery())
    return lock_row(User, User.id == user_id, User.is_active.is_(True))


def invalid_teacher():
    return ApiError(400, "invalid_teacher", "Choose an active teacher of your establishment")


def check_name_free(key, group_id=None):
    owner = db.session.scalar(select(StudyGroup.id).where(
        StudyGroup.hospital_id == own_hospital().id, StudyGroup.name_key == key))
    if owner is not None and owner != group_id:
        raise ApiError(409, "group_name_taken", "A group with this name already exists")


@hospital_groups_bp.get("/groups")
@hospital_only
def list_groups():
    """?q=, ?cycle=, ?grade= and ?teacher_id=, all combinable."""
    query = own_groups()
    term = request.args.get("q", "").strip()
    if len(term) > 200:
        raise invalid("q is longer than 200 characters")
    if term:
        query = query.where(StudyGroup.name_key.contains(name_key(term), autoescape=True))
    wanted_cycle = request.args.get("cycle")
    if wanted_cycle is not None:
        query = query.where(StudyGroup.school_cycle == cycle("cycle", wanted_cycle))
    wanted = positive("grade", SCHOOL_CYCLES.get(wanted_cycle, max(SCHOOL_CYCLES.values())))
    if wanted is not None:
        query = query.where(StudyGroup.school_grade == wanted)
    teacher_id = positive("teacher_id", MAX_ID)
    if teacher_id is not None:
        query = query.where(StudyGroup.teacher_id == teacher_id)
    return paginate(query, group_json)


@hospital_groups_bp.post("/groups")
@hospital_only
def create_group():
    hospital = own_hospital()
    data = json_body(FIELDS)
    check_level(data)
    check_new_teacher(data["teacher_id"])
    key = name_key(data["name"])
    check_name_free(key)

    def apply():
        if not lock_active_teacher(data["teacher_id"]):
            raise invalid_teacher()
        group = StudyGroup(hospital_id=hospital.id, name_key=key, **data)
        db.session.add(group)
        return group

    return jsonify(group_json(save(apply))), 201


@hospital_groups_bp.get(f"/groups/{ID}")
@hospital_only
def get_group(record_id):
    return jsonify(group_json(find(own_groups(), StudyGroup, record_id)))


@hospital_groups_bp.put(f"/groups/{ID}")
@hospital_only
def update_group(record_id):
    group = find(own_groups(), StudyGroup, record_id)
    data = json_body(FIELDS)
    check_level(data)
    # Keeping the current teacher is allowed, even one deactivated since.
    if data["teacher_id"] != group.teacher_id:
        check_new_teacher(data["teacher_id"])
    key = name_key(data["name"])
    check_name_free(key, group.id)

    def apply():
        lock_group(group)
        if (data["teacher_id"] != group.teacher_id
                and not lock_active_teacher(data["teacher_id"])):
            raise invalid_teacher()
        level = (data["school_cycle"], data["school_grade"])
        if group.children_count and level != (group.school_cycle, group.school_grade):
            raise ApiError(409, "group_not_empty",
                           "The level can only change while the group is empty")
        group.name_key = key
        for name, value in data.items():
            setattr(group, name, value)

    save(apply)
    return jsonify(group_json(group))


@hospital_groups_bp.delete(f"/groups/{ID}")
@hospital_only
def delete_group(record_id):
    group = find(own_groups(), StudyGroup, record_id)
    if group.children_count:
        raise ApiError(409, "group_not_empty", "Only an empty group can be deleted")
    save(lambda: db.session.delete(group))
    return "", 204


@hospital_groups_bp.put(f"/children/{ID}/group")
@hospital_only
def assign_child(record_id):
    """{"group_id": id} adds or moves the child; {"group_id": null} removes it."""
    child = find(own_children(), ChildProfile, record_id)
    body = request.get_json(silent=True)
    # A missing key must not be read as "remove".
    if isinstance(body, dict) and "group_id" not in body:
        raise invalid("group_id is required")
    group_id = json_body({"group_id": lambda name, value:
                          None if value is None else reference(name, value)})["group_id"]
    group = None
    if group_id is not None and group_id != child.group_id:
        group = find(own_groups(), StudyGroup, group_id)

    def apply():
        if group is not None:
            lock_group(group)
            if not lock_active_teacher(group.teacher_id):
                raise ApiError(409, "teacher_inactive",
                               "Assign an active teacher to this group first")
            if ((child.school_cycle, child.school_grade)
                    != (group.school_cycle, group.school_grade)):
                raise ApiError(409, "level_mismatch",
                               "The child and the group have different school levels")
        child.group_id = group_id

    save(apply)
    return jsonify(serialize(child))
