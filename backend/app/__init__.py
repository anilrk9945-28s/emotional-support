import logging
from flask import Flask, jsonify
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
        return jsonify({
            "status": "ok",
            "service": "CareBridge AI API",
            "integrations": get_integrations_status(),
        }), 200

    # Global JSON error handlers
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(413)
    def payload_too_large(e):
        return jsonify({"error": "Uploaded file exceeds maximum allowed size (50 MB)."}), 413

    @app.errorhandler(500)
    def internal_error(e):
        db.session.rollback()
        return jsonify({"error": "Internal server error."}), 500

    # Auto-create tables only in testing or when explicitly requested (dev/prod use Flask-Migrate)
    import os
    if app.config.get("TESTING") or os.getenv("AUTO_CREATE_TABLES", "false").lower() == "true":
        with app.app_context():
            db.create_all()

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
