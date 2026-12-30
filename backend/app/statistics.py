"""Aggregate figures for the admin dashboard: counts and institution names only."""
from sqlalchemy import func, select

from .extensions import db
from .models import SCHOOL_CYCLES, ChildProfile, Hospital, TeacherProfile, User

LEVELS = [(cycle, year) for cycle, years in SCHOOL_CYCLES.items()
          for year in range(1, years + 1)]


def by_level(counts):
    return [{"school_cycle": cycle, "grade": year, "children": counts.get((cycle, year), 0)}
            for cycle, year in LEVELS]


def dashboard_statistics() -> dict:
    """Four aggregate queries, however many records there are."""
    by_status = dict(db.session.execute(
        select(User.is_active, func.count()).group_by(User.is_active)).all())
    teachers = db.session.scalar(select(func.count()).select_from(TeacherProfile))

    # Outer join: hospitals without children are listed with zero.
    children = func.count(ChildProfile.id)
    hospitals = db.session.execute(
        select(Hospital.id, Hospital.institution_name, children)
        .outerjoin(ChildProfile, ChildProfile.hospital_id == Hospital.id)
        .group_by(Hospital.id, Hospital.institution_name)
        .order_by(children.desc(), Hospital.institution_name, Hospital.id)).all()

    levels = {(cycle, grade): count for cycle, grade, count in db.session.execute(
        select(ChildProfile.school_cycle, ChildProfile.school_grade, func.count())
        .group_by(ChildProfile.school_cycle, ChildProfile.school_grade))}

    active, inactive = by_status.get(True, 0), by_status.get(False, 0)
    return {
        "totals": {
            "hospitals": len(hospitals),
            # Every child belongs to a hospital (the column is required).
            "children": sum(count for _, _, count in hospitals),
            "teachers": teachers,
            "users": active + inactive,
        },
        "accounts": {"active": active, "inactive": inactive},
        "children_by_hospital": [
            {"hospital_id": hospital_id, "institution_name": name, "children": count}
            for hospital_id, name, count in hospitals],
        "children_by_grade": by_level(levels),
    }


def hospital_statistics(hospital_id: int) -> dict:
    """One aggregate query, limited to the children of one hospital."""
    rows = db.session.execute(
        select(ChildProfile.school_cycle, ChildProfile.school_grade, User.is_active,
               func.count())
        .join(ChildProfile.user)
        .where(ChildProfile.hospital_id == hospital_id)
        .group_by(ChildProfile.school_cycle, ChildProfile.school_grade, User.is_active)).all()

    levels = dict.fromkeys(LEVELS, 0)
    accounts = {"active": 0, "inactive": 0}
    for cycle, grade, is_active, count in rows:
        levels[cycle, grade] += count
        accounts["active" if is_active else "inactive"] += count
    return {
        "total_children": sum(levels.values()),
        "accounts": accounts,
        "children_by_grade": by_level(levels),
    }
