"""A child's progress on lessons. Callers check first that the child may read the lesson.

No row means NOT_STARTED. A row is created when the lesson is first opened, and
only an explicit action of the child completes it: a status never goes back.
"""
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import COMPLETED, IN_PROGRESS, LessonProgress, utcnow

NOT_STARTED = "NOT_STARTED"


def find_progress(child_id, lesson_id):
    return db.session.scalars(
        select(LessonProgress)
        .where(LessonProgress.child_id == child_id, LessonProgress.lesson_id == lesson_id)
        .execution_options(populate_existing=True)).first()


def statuses(child_id):
    """{lesson_id: status} for the lessons this child has opened."""
    return dict(db.session.execute(
        select(LessonProgress.lesson_id, LessonProgress.status)
        .where(LessonProgress.child_id == child_id)).all())


def mark_opened(child_id, lesson_id):
    """Create the record once; opening again changes nothing."""
    record = find_progress(child_id, lesson_id)
    if record is not None:
        return record
    now = utcnow()
    db.session.add(LessonProgress(child_id=child_id, lesson_id=lesson_id, status=IN_PROGRESS,
                                  first_opened_at=now, updated_at=now))
    try:
        db.session.commit()
    except IntegrityError:
        # Another request created it first: the unique constraint keeps one record.
        db.session.rollback()
        record = find_progress(child_id, lesson_id)
        if record is None:
            raise
        return record
    return find_progress(child_id, lesson_id)


def mark_completed(child_id, lesson_id):
    """Repeating it keeps the first completion date."""
    record = mark_opened(child_id, lesson_id)
    now = utcnow()
    db.session.execute(
        update(LessonProgress)
        .where(LessonProgress.id == record.id, LessonProgress.status != COMPLETED)
        .values(status=COMPLETED, completed_at=now, updated_at=now)
        .execution_options(synchronize_session=False))
    db.session.commit()
    return find_progress(child_id, lesson_id)


def stamp(value):
    # SQLite returns no time zone; both databases store UTC here.
    return value and value.replace(tzinfo=None).isoformat() + "Z"


def progress_json(record):
    return {"lesson_id": record.lesson_id, "status": record.status,
            "first_opened_at": stamp(record.first_opened_at),
            "completed_at": stamp(record.completed_at),
            "updated_at": stamp(record.updated_at)}
