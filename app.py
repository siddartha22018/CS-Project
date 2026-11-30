"""NetGuard - Cloud-Based Network Traffic Monitoring & Security Dashboard (Flask app factory)."""
import hmac
import logging
import secrets

from flask import Flask, abort, jsonify, render_template, request, session

from config import get_config
from database import db


def create_app(config_name=None):
    app = Flask(__name__)
    app.config.from_object(get_config(config_name))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    db.init_app(app)
    from routes import register_blueprints
    register_blueprints(app)
    _register_security(app)
    _register_errors(app)

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok")

    with app.app_context():
        db.create_all()  # tables are created automatically

    from monitoring.service import MonitoringService
    service = MonitoringService(app)
    app.extensions["monitor_service"] = service
    service.bootstrap()
    return app


def _register_security(app):
    @app.before_request
    def csrf_protect():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(16)
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            sent = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token") or ""
            if not hmac.compare_digest(sent, session["csrf_token"]):
                if request.path.startswith("/api/"):
                    return jsonify(success=False, error={"code": "csrf", "message": "Missing or invalid CSRF token."}), 400
                abort(400)

    @app.after_request
    def headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.context_processor
    def inject():
        from routes.auth import current_user
        return {"csrf_token": session.get("csrf_token", ""), "current_user": current_user()}


def _register_errors(app):
    def handler(code, message):
        def _h(err):
            if request.path.startswith("/api/"):
                return jsonify(success=False, error={"code": code, "message": message}), code
            return render_template("error.html", code=code, message=message), code
        return _h

    for code, msg in {400: "Bad request.", 403: "You do not have permission to do that.", 404: "Not found.",
                      405: "Method not allowed.", 500: "Internal server error."}.items():
        app.register_error_handler(code, handler(code, msg))


app = create_app()
