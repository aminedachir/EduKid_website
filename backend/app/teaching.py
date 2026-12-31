"""Who may teach what: the only definition, used for writing and for reading lessons.

- Primary (PRIMAIRE), GENERAL: every primary subject except French and English.
- Primary FRENCH or ENGLISH: that language only, from 3AP to 5AP.
- Middle (CEM) and secondary (LYCEE): one subject, at every grade of the cycle.

In every case the subject must be active and taught at the grade, and French and
English do not exist in 1AP and 2AP. Study groups and the older per-level
assignments play no part.
"""
from sqlalchemy import and_, or_, select

from .extensions import db
from .models import Subject, SubjectLevel, TeacherProfile

LANGUAGE_PRIMARY_GRADES = (3, 4, 5)


def permits():
    """Conditions: TeacherProfile may teach Subject at the level of SubjectLevel.

    Use them in a query or EXISTS over those three tables.
    """
    primary = SubjectLevel.school_cycle == "PRIMAIRE"
    return (
        Subject.is_active.is_(True),
        SubjectLevel.subject_id == Subject.id,
        SubjectLevel.school_cycle == TeacherProfile.teaching_cycle,
        or_(Subject.language.is_(None), SubjectLevel.school_cycle != "PRIMAIRE",
            SubjectLevel.school_grade.in_(LANGUAGE_PRIMARY_GRADES)),
        or_(and_(primary, TeacherProfile.teacher_category == "GENERAL",
                 Subject.language.is_(None)),
            and_(primary, Subject.language == TeacherProfile.teacher_category),
            and_(SubjectLevel.school_cycle != "PRIMAIRE",
                 TeacherProfile.teaching_subject_id == Subject.id)),
    )


def may_teach(teacher_id, subject_id, school_cycle, school_grade):
    return db.session.scalar(
        select(Subject.id).select_from(TeacherProfile, Subject, SubjectLevel)
        .where(TeacherProfile.id == teacher_id, Subject.id == subject_id,
               SubjectLevel.school_cycle == school_cycle,
               SubjectLevel.school_grade == school_grade, *permits())) is not None


def teaching_targets(teacher_id):
    """Every subject and grade this teacher may currently write lessons for.

    Empty when the teacher or their hospital is inactive.
    """
    teacher = db.session.get(TeacherProfile, teacher_id)
    if (teacher is None or not teacher.user.is_active or teacher.hospital is None
            or not teacher.hospital.user.is_active):
        return []
    rows = db.session.execute(
        select(Subject.id, Subject.name, SubjectLevel.school_cycle, SubjectLevel.school_grade)
        .select_from(TeacherProfile, Subject, SubjectLevel)
        .where(TeacherProfile.id == teacher_id, *permits())
        .order_by(Subject.name_key, Subject.id, SubjectLevel.school_grade))
    return [{"subject": {"id": subject_id, "name": name}, "school_cycle": cycle,
             "school_grade": grade} for subject_id, name, cycle, grade in rows]
