"""Flask application for account-based polynomial analysis."""

from functools import wraps
import hmac
import json
import os
from pathlib import Path
import secrets
from urllib.parse import urlsplit

from flask import Flask, abort, g, redirect, render_template, request, session, url_for
from werkzeug.exceptions import RequestEntityTooLarge

from app.analysis.division import divide_polynomials
from app.analysis.interpolation import interpolate_points
from app.reports.report_generator import (
    generate_division_report,
    generate_interpolation_report,
    generate_report,
    history_status_label,
    math_from_stored_expression,
)
from app.services.analyzer import analyze_expression
from app.services.authentication import authenticate_user, register_user
from app.storage.division_repository import DivisionRepository
from app.storage.interpolation_repository import InterpolationRepository
from app.storage.repository import AnalysisRepository
from app.storage.users import UserRepository, UsernameAlreadyExists


def _secret_key(database_path: Path, testing: bool) -> str:
    if testing:
        return "polynomial-lab-test-secret"
    configured = os.environ.get("POLYNOMIAL_LAB_SECRET_KEY")
    if configured:
        return configured
    secret_path = database_path.with_name(".secret_key")
    try:
        return secret_path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        secret = secrets.token_hex(32)
        secret_path.write_text(secret, encoding="utf-8")
        secret_path.chmod(0o600)
        return secret


def create_app(*, database_path: str | Path | None = None, testing: bool = False) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    path = Path(database_path) if database_path else Path("instance/analyses.db")
    path.parent.mkdir(parents=True, exist_ok=True)
    app.config.update(
        TESTING=testing,
        SECRET_KEY=_secret_key(path, testing),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        CSRF_ENABLED=not testing,
        MAX_CONTENT_LENGTH=64 * 1024,
        MAX_FORM_MEMORY_SIZE=64 * 1024,
    )

    users = UserRepository(path)
    analyses = AnalysisRepository(path)
    divisions = DivisionRepository(path)
    interpolations = InterpolationRepository(path)

    def csrf_token() -> str:
        token = session.get("_csrf_token")
        if token is None:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return token

    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def load_user_and_check_csrf():
        user_id = session.get("user_id")
        g.user = users.get(user_id) if isinstance(user_id, int) else None
        if user_id is not None and g.user is None:
            session.clear()
        if request.method == "POST" and app.config["CSRF_ENABLED"]:
            expected = session.get("_csrf_token", "")
            supplied = request.form.get("csrf_token", "")
            if not expected or not hmac.compare_digest(expected, supplied):
                abort(400, description="The form expired. Refresh the page and try again.")

    @app.context_processor
    def inject_current_user():
        return {"current_user": g.get("user")}

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("login", next=request.path))
            return view(*args, **kwargs)

        return wrapped

    def safe_destination(candidate: str | None) -> str:
        if candidate:
            parsed = urlsplit(candidate)
            if (
                not parsed.netloc
                and not parsed.scheme
                and candidate.startswith("/")
                and not candidate.startswith("//")
                and "\\" not in candidate
            ):
                return candidate
        return url_for("workspace")

    def render_workspace(*, status: int = 200, **values):
        defaults = {
            "expression": "",
            "report": None,
            "error": None,
            "dividend": "",
            "divisor": "",
            "division_variable": "",
            "division_report": None,
            "division_error": None,
            "interpolation_variable": "x",
            "interpolation_points_json": "[]",
            "interpolation_report": None,
            "interpolation_error": None,
            "edit_kind": None,
        }
        defaults.update(values)
        return render_template("index.html", **defaults), status

    def render_result(result_kind: str, result_title: str, **values):
        defaults = {
            "report": None,
            "division_report": None,
            "interpolation_report": None,
            "back_url": url_for("workspace"),
            "use_browser_back": False,
        }
        defaults.update(values)
        return render_template(
            "result.html",
            result_kind=result_kind,
            result_title=result_title,
            **defaults,
        )

    @app.errorhandler(RequestEntityTooLarge)
    def input_too_large(_error):
        message = "The submitted input is too large. Shorten it and try again."
        if request.path == "/divide":
            return render_workspace(division_error=message, status=413)
        if request.path == "/interpolate":
            return render_workspace(interpolation_error=message, status=413)
        return render_workspace(error=message, status=413)

    @app.get("/")
    def landing():
        return render_template("landing.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if g.user is not None:
            return redirect(url_for("workspace"))
        username = request.form.get("username", "")
        error = None
        if request.method == "POST":
            try:
                user = register_user(
                    users,
                    username,
                    request.form.get("password", ""),
                    request.form.get("confirm_password", ""),
                )
                session.clear()
                session["user_id"] = user.id
                return redirect(url_for("workspace"))
            except (ValueError, UsernameAlreadyExists) as exc:
                error = str(exc)
        return render_template("register.html", username=username, error=error), 400 if error else 200

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user is not None:
            return redirect(url_for("workspace"))
        username = request.form.get("username", "")
        next_url = request.values.get("next", "")
        error = None
        if request.method == "POST":
            try:
                user = authenticate_user(users, username, request.form.get("password", ""))
                session.clear()
                session["user_id"] = user.id
                return redirect(safe_destination(next_url))
            except ValueError as exc:
                error = str(exc)
        return render_template(
            "login.html", username=username, next_url=next_url, error=error
        ), 401 if error else 200

    @app.post("/logout")
    @login_required
    def logout():
        session.clear()
        return redirect(url_for("landing"))

    @app.get("/workspace")
    @login_required
    def workspace():
        return render_workspace()

    @app.post("/analyze")
    @login_required
    def analyze():
        expression = request.form.get("expression", "")
        try:
            outcome = analyze_expression(expression)
            analyses.save(outcome, g.user.id)
            return render_result(
                "Analysis", "Analysis complete", report=generate_report(outcome)
            )
        except (TypeError, ValueError, NotImplementedError) as exc:
            return render_workspace(expression=expression, error=str(exc), status=400)

    @app.post("/divide")
    @login_required
    def divide():
        dividend = request.form.get("dividend", "")
        divisor = request.form.get("divisor", "")
        division_variable = request.form.get("division_variable", "")
        try:
            result = divide_polynomials(dividend, divisor, division_variable)
            divisions.save(result, g.user.id)
            return render_result(
                "Division",
                "Polynomial division complete",
                division_report=generate_division_report(result),
            )
        except (TypeError, ValueError) as exc:
            return render_workspace(
                dividend=dividend,
                divisor=divisor,
                division_variable=division_variable,
                division_error=str(exc),
                status=400,
            )

    @app.post("/interpolate")
    @login_required
    def interpolate():
        points_json = request.form.get("points_json", "[]")
        variable = request.form.get("interpolation_variable", "x")
        try:
            result = interpolate_points(points_json, variable)
            interpolations.save(result, g.user.id)
            return render_result(
                "Interpolation",
                "Interpolating polynomial ready",
                interpolation_report=generate_interpolation_report(result),
            )
        except (TypeError, ValueError) as exc:
            return render_workspace(
                interpolation_variable=variable,
                interpolation_points_json=points_json,
                interpolation_error=str(exc),
                status=400,
            )

    @app.get("/history/analysis/<int:analysis_id>")
    @login_required
    def reopen_analysis(analysis_id: int):
        item = analyses.get_for_user(analysis_id, g.user.id)
        if item is None:
            abort(404)
        outcome = analyze_expression(str(item["input_expression"]))
        return render_result(
            "Analysis",
            "Saved analysis",
            report=generate_report(outcome),
            back_url=url_for("history_category", history_kind="analysis"),
            use_browser_back=True,
        )

    @app.get("/history/analysis/<int:analysis_id>/edit")
    @login_required
    def edit_analysis(analysis_id: int):
        item = analyses.get_for_user(analysis_id, g.user.id)
        if item is None:
            abort(404)
        return render_workspace(
            expression=str(item["input_expression"]),
            edit_kind="analysis",
        )

    @app.get("/history/division/<int:division_id>")
    @login_required
    def reopen_division(division_id: int):
        item = divisions.get_for_user(division_id, g.user.id)
        if item is None:
            abort(404)
        result = divide_polynomials(
            str(item["dividend_input"]), str(item["divisor_input"]), str(item["variable"])
        )
        return render_result(
            "Division",
            "Saved polynomial division",
            division_report=generate_division_report(result),
            back_url=url_for("history_category", history_kind="division"),
            use_browser_back=True,
        )

    @app.get("/history/division/<int:division_id>/edit")
    @login_required
    def edit_division(division_id: int):
        item = divisions.get_for_user(division_id, g.user.id)
        if item is None:
            abort(404)
        return render_workspace(
            dividend=str(item["dividend_input"]),
            divisor=str(item["divisor_input"]),
            division_variable=str(item["variable"]),
            edit_kind="division",
        )

    @app.get("/history/interpolation/<int:interpolation_id>")
    @login_required
    def reopen_interpolation(interpolation_id: int):
        item = interpolations.get_for_user(interpolation_id, g.user.id)
        if item is None:
            abort(404)
        points_json = str(item["points_json"])
        result = interpolate_points(points_json, str(item["variable"]))
        return render_result(
            "Interpolation",
            "Saved interpolation",
            interpolation_report=generate_interpolation_report(result),
            back_url=url_for("history_category", history_kind="interpolation"),
            use_browser_back=True,
        )

    @app.get("/history/interpolation/<int:interpolation_id>/edit")
    @login_required
    def edit_interpolation(interpolation_id: int):
        item = interpolations.get_for_user(interpolation_id, g.user.id)
        if item is None:
            abort(404)
        return render_workspace(
            interpolation_variable=str(item["variable"]),
            interpolation_points_json=str(item["points_json"]),
            edit_kind="interpolation",
        )

    @app.get("/history")
    @login_required
    def history():
        return render_template(
            "history_menu.html",
            analysis_count=len(analyses.list_recent(g.user.id)),
            division_count=len(divisions.list_recent(g.user.id)),
            interpolation_count=len(interpolations.list_recent(g.user.id)),
        )

    @app.get("/history/<history_kind>")
    @login_required
    def history_category(history_kind: str):
        if history_kind not in {"analysis", "division", "interpolation"}:
            abort(404)

        saved_analyses = analyses.list_recent(g.user.id) if history_kind == "analysis" else []
        for item in saved_analyses:
            item["status_label"] = history_status_label(item["positivity_status"])
            item["normalized_math"] = math_from_stored_expression(item["normalized_expression"])
        saved_divisions = divisions.list_recent(g.user.id) if history_kind == "division" else []
        for item in saved_divisions:
            item["dividend_math"] = math_from_stored_expression(item["normalized_dividend"])
            item["divisor_math"] = math_from_stored_expression(item["normalized_divisor"])
            item["quotient_math"] = math_from_stored_expression(item["quotient"])
            item["remainder_math"] = math_from_stored_expression(item["remainder"])
        saved_interpolations = interpolations.list_recent(g.user.id) if history_kind == "interpolation" else []
        for item in saved_interpolations:
            item["polynomial_math"] = math_from_stored_expression(item["polynomial"])
            item["point_count"] = len(json.loads(str(item["points_json"])))
        return render_template(
            "history.html",
            analyses=saved_analyses,
            divisions=saved_divisions,
            interpolations=saved_interpolations,
            history_kind=history_kind,
        )

    return app
