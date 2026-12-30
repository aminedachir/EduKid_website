"""An inactive teacher never receives a child, even under concurrent requests.

Each test stops one real request at a chosen point of its transaction, sends a
competing request from another thread, then lets the first one continue. The
interleaving is therefore the same on every run, on SQLite and PostgreSQL.
"""
import threading
from contextlib import contextmanager

import pytest
from sqlalchemy import event, select

from app.extensions import db
from app.models import ChildProfile, StudyGroup, TeacherProfile, User
from test_groups import (API, GROUPS, assign, body, client, code, make,  # noqa: F401
                         world)

# How long a request must stay blocked; below SQLite's 5 s busy timeout.
BLOCKED = 1.0
LIMIT = 15


class Request(threading.Thread):
    def __init__(self, app, send, name="competing"):
        super().__init__(name=name, daemon=True)
        self.app, self.send, self.response, self.error = app, send, None, None
        self.start()

    def run(self):
        try:
            self.response = self.send(self.app.test_client())
        except BaseException as exc:  # reported by result()
            self.error = exc

    def result(self):
        self.join(LIMIT)
        assert not self.is_alive(), "the request never finished"
        assert self.error is None, repr(self.error)
        return self.response


@contextmanager
def paused(app, send, at):
    """Run send() in a thread and hold it at one point of its transaction.

    "first_write": before its first UPDATE or INSERT; "commit": before commit,
    after its checks; "flushed": after its changes were written, not committed.
    """
    reached, release = threading.Event(), threading.Event()

    def stop(*_args):
        if threading.current_thread().name == "paused" and not reached.is_set():
            reached.set()
            release.wait(LIMIT)

    def on_sql(_conn, _cursor, statement, *_args):
        if statement.lstrip().upper().startswith(("UPDATE", "INSERT")):
            stop()

    target, name, hook = {
        "first_write": (db.engine, "before_cursor_execute", on_sql),
        "commit": (db.session, "before_commit", stop),
        "flushed": (db.session, "after_flush", stop),
    }[at]
    event.listen(target, name, hook)
    request = None
    try:
        request = Request(app, send, name="paused")
        assert reached.wait(LIMIT), "the request never reached the pause point"
        yield request, release
    finally:
        release.set()
        if request is not None:
            request.join(LIMIT)
        event.remove(target, name, hook)


def teacher_status(world, user_id, active):
    return lambda c: c.patch(f"{API}/admin/users/{user_id}/status",
                             headers=world["as_admin"], json={"is_active": active})


def user_id_of(world, teacher):
    user_id = db.session.get(TeacherProfile, world[teacher]).user_id
    db.session.rollback()  # keep no transaction open in the test's own session
    return user_id


def writes(world, group):
    """The three requests that can give a teacher a child or a group."""
    return {
        "assign": lambda c: assign(c, world, "amine", group),
        "create": lambda c: c.post(GROUPS, headers=world["as_north"],
                                   json=body(world, name="Nouveau")),
        "reassign": lambda c: c.put(f"{GROUPS}/{group}", headers=world["as_north"],
                                    json=body(world)),
    }


def prepare(client, world, kind):
    """A group that the request of this kind will give to "ali"."""
    group = make(client, world, teacher="bea" if kind == "reassign" else "ali")
    if kind == "reassign":
        assert assign(client, world, "amine", group).status_code == 200
    return group


def state(group):
    db.session.rollback()
    teacher_id = db.session.scalar(select(StudyGroup.teacher_id).where(StudyGroup.id == group))
    active = db.session.scalar(select(User.is_active).join(TeacherProfile.user)
                               .where(TeacherProfile.id == teacher_id))
    members = db.session.scalars(select(ChildProfile.id)
                                 .where(ChildProfile.group_id == group)).all()
    db.session.rollback()
    return teacher_id, active, members


KINDS = ["assign", "create", "reassign"]
REFUSAL = {"assign": (409, "teacher_inactive"), "create": (400, "invalid_teacher"),
           "reassign": (400, "invalid_teacher")}


@pytest.mark.parametrize("kind", KINDS)
def test_deactivation_first_refuses_the_waiting_write(app, client, world, kind):
    group = prepare(client, world, kind)
    off = teacher_status(world, user_id_of(world, "ali"), False)
    with paused(app, off, "flushed") as (deactivation, release):
        write = Request(app, writes(world, group)[kind])
        write.join(BLOCKED)
        assert write.is_alive(), "the write did not wait for the deactivation"
        release.set()
        assert deactivation.result().status_code == 200
        assert code(write.result()) == REFUSAL[kind]
    teacher_id, _, members = state(group)
    if kind == "assign":
        assert members == []
    if kind == "reassign":
        assert teacher_id == world["bea"]
    if kind == "create":
        assert client.get(GROUPS, headers=world["as_north"]).json["total"] == 1


@pytest.mark.parametrize("kind", KINDS)
def test_write_first_makes_the_deactivation_wait(app, client, world, kind):
    group = prepare(client, world, kind)
    off = teacher_status(world, user_id_of(world, "ali"), False)
    with paused(app, writes(world, group)[kind], "commit") as (write, release):
        deactivation = Request(app, off)
        deactivation.join(BLOCKED)
        assert deactivation.is_alive(), "the teacher was deactivated during the write"
        release.set()
        assert write.result().status_code == (201 if kind == "create" else 200)
        assert deactivation.result().status_code == 200


@pytest.mark.parametrize("kind", KINDS)
def test_deactivation_between_the_first_read_and_the_write(app, client, world, kind):
    group = prepare(client, world, kind)
    off = teacher_status(world, user_id_of(world, "ali"), False)
    with paused(app, writes(world, group)[kind], "first_write") as (write, release):
        assert Request(app, off).result().status_code == 200
        release.set()
        assert code(write.result()) == REFUSAL[kind]


def test_group_moved_to_a_teacher_who_is_then_deactivated(app, client, world):
    """The assignment first saw "ali"; the group's teacher is what counts."""
    group = make(client, world)
    off = teacher_status(world, user_id_of(world, "bea"), False)
    move = lambda c: c.put(f"{GROUPS}/{group}", headers=world["as_north"],
                           json=body(world, teacher="bea"))
    with paused(app, writes(world, group)["assign"], "first_write") as (write, release):
        assert Request(app, move).result().status_code == 200
        assert Request(app, off).result().status_code == 200
        release.set()
        assert code(write.result()) == REFUSAL["assign"]
    assert state(group) == (world["bea"], False, [])


def test_stale_edit_cannot_restore_an_inactive_teacher(app, client, world):
    """A rename that still names the old teacher must not hand the group back."""
    group = make(client, world)
    assert assign(client, world, "amine", group).status_code == 200
    off = teacher_status(world, user_id_of(world, "ali"), False)
    move = lambda c: c.put(f"{GROUPS}/{group}", headers=world["as_north"],
                           json=body(world, teacher="bea"))
    rename = lambda c: c.put(f"{GROUPS}/{group}", headers=world["as_north"],
                             json=body(world, name="Soleils"))
    with paused(app, rename, "first_write") as (stale, release):
        assert Request(app, move).result().status_code == 200
        assert Request(app, off).result().status_code == 200
        release.set()
        assert code(stale.result()) == (400, "invalid_teacher")
    teacher_id, active, _ = state(group)
    assert (teacher_id, active) == (world["bea"], True)
