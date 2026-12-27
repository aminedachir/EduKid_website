"""Flask-JWT-Extended hooks: token validation and uniform JSON errors."""
from flask import jsonify

from .extensions import db, jwt
from .models import RevokedSession, User


def error(status: int, code: str, message: str):
    return jsonify(error=code, message=message), status


@jwt.token_in_blocklist_loader
def is_revoked(_header, payload):
    session_id = payload.get("sid")
    return not session_id or db.session.get(RevokedSession, session_id) is not None


@jwt.user_lookup_loader
def load_user(_header, payload):
    # Runs on every protected request, so deactivation takes effect at once.
    user = db.session.get(User, int(payload["sub"]))
    return user if user and user.is_active else None


@jwt.unauthorized_loader
def missing_token(_reason):
    return error(401, "token_missing", "Authentication token is required")


@jwt.invalid_token_loader
def invalid_token(_reason):
    return error(401, "token_invalid", "Invalid authentication token")


@jwt.expired_token_loader
def expired_token(_header, _payload):
    return error(401, "token_expired", "Authentication token has expired")


@jwt.revoked_token_loader
def revoked_token(_header, _payload):
    return error(401, "token_revoked", "Authentication token has been revoked")


@jwt.user_lookup_error_loader
def unavailable_user(_header, _payload):
    return error(401, "account_unavailable", "This account is not available")
