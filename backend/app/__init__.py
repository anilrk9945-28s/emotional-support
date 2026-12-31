import logging
import os
from flask import Flask, jsonify
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError
from app.config import config_by_name
from app.extensions import db, migrate, jwt, cors, limiter
from app.models import RevokedToken


def create_app(config_name: str = "development") -> Flask:
    app = Flask(__name__)
    cfg = config_by_name.get(config_name, config_by_name["development"])
    app.config.from_object(cfg)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # Validate production security & DB configuration (never prints secret values!)
    if config_name == "production" and not app.config.get("TESTING"):
        from app.config import validate_production_config
        cfg_errors, cfg_warnings = validate_production_config(app.config)
        for w in cfg_warnings:
            app.logger.warning("Production config warning: %s", w)
        for e in cfg_errors:
            app.logger.error("Production config ERROR: %s", e)
        import os as _os
        if cfg_errors and _os.getenv("STRICT_PROD_CONFIG", "false").lower() == "true":
            raise RuntimeError("Invalid production configuration: " + " | ".join(cfg_errors))

    # Extensions
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    limiter.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
    )

    # JWT Revocation callback
    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        jti = jwt_payload.get("jti")
        if not jti:
            return True
        return RevokedToken.query.filter_by(jti=jti).first() is not None

    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        return jsonify({"error": "Session expired. Please sign in again."}), 401

    @jwt.invalid_token_loader
    def invalid_token_callback(reason):
        return jsonify({"error": "Invalid authentication token."}), 401

    @jwt.unauthorized_loader
    def missing_token_callback(reason):
        return jsonify({"error": "Authentication required."}), 401

    # Security headers
    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    # Register blueprints
    from app.routes.auth import auth_bp
    from app.routes.guardians import guardians_bp
    from app.routes.patients import patients_bp
    from app.routes.medications import medications_bp
    from app.routes.reminders import reminders_bp
    from app.routes.voices import voices_bp
    from app.routes.webhooks import webhooks_bp
    from app.routes.notifications import notifications_bp
    from app.routes.memories import memories_bp
    from app.routes.reports import reports_bp
    from app.routes.emergency import emergency_bp
    from app.routes.i18n_routes import i18n_bp
    from app.routes.push import push_bp

    for bp in (
        auth_bp,
        guardians_bp,
        patients_bp,
        medications_bp,
        reminders_bp,
        voices_bp,
        webhooks_bp,
        notifications_bp,
        memories_bp,
        reports_bp,
        emergency_bp,
        i18n_bp,
        push_bp,
    ):
        app.register_blueprint(bp)

    # Health check endpoint
    @app.route("/api/health", methods=["GET"])
    def health():
        from app.providers import get_integrations_status
        db_uri = str(app.config.get("SQLALCHEMY_DATABASE_URI") or "")
        engine_name = "postgresql" if db_uri.startswith("postgresql") else ("sqlite" if db_uri.startswith("sqlite") else "other")
        db_status = {
            "engine": engine_name,
            "persistent": engine_name != "sqlite",
            "connected": False,
            "tables_ready": False,
        }
        try:
            db.session.execute(text("SELECT 1"))
            db_status["connected"] = True
            db_status["tables_ready"] = inspect(db.engine).has_table("users")
        except Exception as exc:
            db.session.rollback()
            db_status["error"] = exc.__class__.__name__
        return jsonify({
            "status": "ok" if db_status["connected"] and db_status["tables_ready"] else "degraded",
            "service": "CareBridge AI API",
            "database": db_status,
            "integrations": get_integrations_status(),
        }), 200

    # Global JSON error handlers
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(413)
    def payload_too_large(e):
        return jsonify({"error": "Uploaded file exceeds maximum allowed size (50 MB)."}), 413

    @app.errorhandler(SQLAlchemyError)
    def handle_db_error(e):
        app.logger.exception("Database error: %s", e)
        try:
            db.session.rollback()
        except Exception:
            pass
        msg = str(e).lower()
        if "no such table" in msg or "does not exist" in msg:
            return jsonify({
                "error": "Database tables are not initialized. Please configure DATABASE_URL and run migrations."
            }), 500
        return jsonify({"error": "Database service error. Please verify DATABASE_URL configuration."}), 500

    @app.errorhandler(500)
    def internal_error(e):
        app.logger.exception("Unhandled server error: %s", e)
        try:
            db.session.rollback()
        except Exception:
            pass
        return jsonify({"error": "Internal server error."}), 500

    # Auto-create tables in testing, when explicitly requested, or on Vercel serverless cold start
    # (unless AUTO_CREATE_TABLES=false is explicitly set).
    auto_create_env = os.getenv("AUTO_CREATE_TABLES")
    should_auto_create = (
        app.config.get("TESTING")
        or (auto_create_env is not None and auto_create_env.lower() == "true")
        or (auto_create_env is None and bool(os.getenv("VERCEL")))
    )
    if should_auto_create:
        with app.app_context():
            try:
                db.create_all()
            except Exception as exc:
                app.logger.exception("Could not initialize database tables automatically: %s", exc)

    # Optional in-process scheduler ONLY when explicitly enabled (single-instance dev)
    if app.config.get("ENABLE_IN_PROCESS_SCHEDULER") and not app.config.get("TESTING"):
        _start_in_process_scheduler(app)

    return app


def _start_in_process_scheduler(app: Flask):
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from app.services.scheduler_service import process_due_and_escalations

        scheduler = BackgroundScheduler(daemon=True)

        def _job():
            with app.app_context():
                try:
                    stats = process_due_and_escalations()
                    if any(stats.values()):
                        app.logger.info("Scheduler tick: %s", stats)
                except Exception as exc:
                    app.logger.exception("Scheduler tick error: %s", exc)

        scheduler.add_job(
            _job,
            "interval",
            seconds=app.config.get("SCHEDULER_INTERVAL_SECONDS", 30),
            id="carebridge_reminder_tick",
            replace_existing=True,
        )
        scheduler.start()
        app.logger.info("In-process APScheduler started (single-instance dev mode).")
    except Exception as exc:
        app.logger.warning("Could not start in-process scheduler: %s", exc)
