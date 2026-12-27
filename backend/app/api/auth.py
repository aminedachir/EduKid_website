import secrets
import uuid
from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import (create_access_token, create_refresh_token,
                                current_user, get_jwt, jwt_required)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from ..auth_callbacks import error
from ..extensions import db
from ..models import RevokedSession, User

auth_bp = Blueprint("auth", __name__)

# Checked when the email is unknown, so both failures take similar time.
DUMMY_HASH = generate_password_hash(secrets.token_urlsafe(32))


@auth_bp.after_request
def no_store(response):
    response.headers["Cache-Control"] = "no-store"
    return response


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    email, password = data.get("email"), data.get("password")
    if not (isinstance(email, str) and isinstance(password, str)
            and email.strip() and password and len(password) <= 1024):
        return error(400, "invalid_request", "Email and password are required")

    user = db.session.scalar(select(User).where(User.email == email.strip().lower()))
    if user:
        valid = user.check_password(password)
    else:
        check_password_hash(DUMMY_HASH, password)
        valid = False
    # One answer for unknown email, wrong password and inactive account.
    if not valid or not user.is_active:
        return error(401, "invalid_credentials", "Incorrect email or password")

    claims = {"sid": str(uuid.uuid4())}
    identity = str(user.id)
    return jsonify(
        access_token=create_access_token(identity=identity, additional_claims=claims),
        refresh_token=create_refresh_token(identity=identity, additional_claims=claims),
        token_type="Bearer",
    )


@auth_bp.post("/refresh")
@jwt_required(refresh=True)
def refresh():
    token = create_access_token(identity=str(current_user.id),
                                additional_claims={"sid": get_jwt()["sid"]})
    return jsonify(access_token=token, token_type="Bearer")


@auth_bp.post("/logout")
@jwt_required(verify_type=False)  # an access or a refresh token ends the session
def logout():
    # Latest possible expiry of any token belonging to this session.
    expires_at = (datetime.now(timezone.utc)
                  + current_app.config["JWT_REFRESH_TOKEN_EXPIRES"]
                  + current_app.config["JWT_ACCESS_TOKEN_EXPIRES"])
    db.session.add(RevokedSession(session_id=get_jwt()["sid"],
                                  user_id=current_user.id, expires_at=expires_at))
    try:
        db.session.commit()
    except IntegrityError:  # a simultaneous logout already stored it
        db.session.rollback()
    return jsonify(message="Logged out")


@auth_bp.get("/me")
@jwt_required()
def me():
    return jsonify(id=current_user.id, full_name=current_user.full_name,
                   email=current_user.email, role=current_user.role.value,
                   is_active=current_user.is_active)
