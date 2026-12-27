"""Role-based authorization, layered on top of JWT authentication.

The role always comes from `current_user`, which is loaded from the database on
every request. Nothing sent by the client (body, query, headers, token claims)
can influence it.

These checks answer "may this role do this kind of thing?". They do not check
ownership: a hospital endpoint must still limit its queries to that hospital.
"""
import enum
from functools import wraps

from flask_jwt_extended import current_user, jwt_required

from .auth_callbacks import error
from .models import Role


class Permission(enum.Enum):
    MANAGE_USERS = "manage_users"
    MANAGE_HOSPITALS = "manage_hospitals"
    MANAGE_TEACHERS = "manage_teachers"
    MANAGE_SYSTEM = "manage_system"
    MANAGE_CHILDREN = "manage_children"
    MANAGE_CONTENT = "manage_content"
    ACCESS_LEARNING = "access_learning"


# The single place where the role policy is defined.
ROLE_POLICY = {
    Permission.MANAGE_USERS: frozenset({Role.ADMIN}),
    Permission.MANAGE_HOSPITALS: frozenset({Role.ADMIN}),
    Permission.MANAGE_TEACHERS: frozenset({Role.ADMIN}),
    Permission.MANAGE_SYSTEM: frozenset({Role.ADMIN}),
    Permission.MANAGE_CHILDREN: frozenset({Role.ADMIN, Role.HOSPITAL}),
    Permission.MANAGE_CONTENT: frozenset({Role.ADMIN, Role.TEACHER}),
    Permission.ACCESS_LEARNING: frozenset({Role.CHILD}),
}


def roles_required(*roles: Role):
    """Require a valid access token and one of the given roles.

    ADMIN is not added implicitly: list it wherever it should have access.
    """
    if not roles or not all(isinstance(role, Role) for role in roles):
        raise TypeError("roles_required() needs one or more Role members")
    allowed = frozenset(roles)

    def decorator(view):
        @jwt_required()  # answers 401 before any role check
        @wraps(view)
        def wrapper(*args, **kwargs):
            if current_user.role not in allowed:
                return error(403, "forbidden", "You do not have access to this resource")
            return view(*args, **kwargs)

        return wrapper

    return decorator


def permission_required(permission: Permission):
    """Require one of the roles that ROLE_POLICY grants this permission."""
    return roles_required(*ROLE_POLICY[permission])
