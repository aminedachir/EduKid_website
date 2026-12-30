from pathlib import Path

from flask import Flask
from flask_cors import CORS

from . import models  # noqa: F401  (registers the tables)
from .api.admin import admin_bp
from .api.assignments import (admin_assignments_bp, hospital_assignments_bp,
                              teacher_assignments_bp)
from .api.auth import auth_bp
from .api.child_lessons import child_bp
from .api import lesson_content  # noqa: F401  (adds routes to the lesson blueprints)
from .api.health import health_bp
from .api.hospital import hospital_bp
from .api.hospital_groups import hospital_groups_bp
from .api.lessons import admin_lessons_bp, teacher_lessons_bp
from .api.settings import settings_bp
from .api.subjects import subjects_bp
from .api.teacher import teacher_bp
from .config import load_config
from .extensions import db, jwt, migrate


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(load_config())
    if overrides:
        app.config.update(overrides)
    if len(app.config["JWT_SECRET_KEY"]) < 32:
        raise RuntimeError("Set JWT_SECRET_KEY (at least 32 characters); see .env.example")

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    app.register_blueprint(health_bp, url_prefix="/api/v1")
    app.register_blueprint(auth_bp, url_prefix="/api/v1/auth")
    app.register_blueprint(admin_bp, url_prefix="/api/v1/admin")
    app.register_blueprint(settings_bp, url_prefix="/api/v1/admin")
    app.register_blueprint(subjects_bp, url_prefix="/api/v1/admin")
    app.register_blueprint(hospital_bp, url_prefix="/api/v1/hospital")
    app.register_blueprint(hospital_groups_bp, url_prefix="/api/v1/hospital")
    app.register_blueprint(teacher_bp, url_prefix="/api/v1/teacher")
    app.register_blueprint(admin_assignments_bp, url_prefix="/api/v1/admin")
    app.register_blueprint(hospital_assignments_bp, url_prefix="/api/v1/hospital")
    app.register_blueprint(teacher_assignments_bp, url_prefix="/api/v1/teacher")
    app.register_blueprint(admin_lessons_bp, url_prefix="/api/v1/admin")
    app.register_blueprint(teacher_lessons_bp, url_prefix="/api/v1/teacher")
    app.register_blueprint(child_bp, url_prefix="/api/v1/child")
    return app
