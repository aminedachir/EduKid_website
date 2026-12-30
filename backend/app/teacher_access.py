"""The one check every teacher resource endpoint must use.

A teacher without a hospital, or whose hospital is deactivated, may only sign in
and read their basic profile (GET /teacher/profile). Everything else, including
platform-wide lessons, is refused until the hospital is active again.

For every new teacher endpoint:

* decorate it with @active_hospital_teacher_required (a role or permission check
  alone, such as MANAGE_CONTENT, does not look at the hospital);
* limit its queries to g.teacher_hospital_id, never to an id sent by the client.

An endpoint shared with other roles must apply hospital_refusal() to teachers.
"""
from functools import wraps

from flask import g
from flask_jwt_extended import current_user

from .auth_callbacks import error
from .authz import roles_required
from .models import Role


def hospital_refusal(user):
    """None if this teacher may use resources, otherwise the 403 to return.

    Read from the database on every request, so a deactivation applies at once,
    even to tokens issued before it.
    """
    teacher = user.teacher_profile
    if teacher is None:
        return error(403, "forbidden", "This account has no teacher profile")
    if teacher.hospital is None:
        return error(403, "no_hospital", "No hospital is assigned to this account")
    if not teacher.hospital.user.is_active:
        return error(403, "hospital_inactive", "The assigned hospital is inactive")
    return None


def active_hospital_teacher_required(view):
    """TEACHER only, with an assigned and active hospital."""
    @roles_required(Role.TEACHER)
    @wraps(view)
    def wrapper(*args, **kwargs):
        refusal = hospital_refusal(current_user)
        if refusal is not None:
            return refusal
        g.teacher_hospital_id = current_user.teacher_profile.hospital_id
        return view(*args, **kwargs)

    return wrapper
