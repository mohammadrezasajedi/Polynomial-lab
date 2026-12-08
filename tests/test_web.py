import html
import sqlite3

import pytest

from app.ui.web import create_app


@pytest.fixture
def client(tmp_path):
    database = tmp_path / "web.db"
    app = create_app(database_path=database, testing=True)
    return app.test_client(), database


def register(browser, username="ada", password="correct-horse"):
    return browser.post(
        "/register",
        data={
            "username": username,
            "password": password,
            "confirm_password": password,
        },
    )


def test_public_home_page_has_account_actions(client):
    browser, _ = client
    response = browser.get("/")
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Turn polynomials into" in page
    assert "Create your workspace" in page
    assert "Sign in" in page
    assert "Divide" in page
    assert "Your symbolic workspace" in page
    assert "Your private symbolic workspace" not in page
    assert "Secure password hashing" not in page


def test_home_remains_landing_page_when_signed_in(client):
    browser, _ = client
    register(browser)
    response = browser.get("/")
    assert response.status_code == 200
    assert "Turn polynomials into" in response.get_data(as_text=True)


def test_auth_forms_offer_password_visibility_controls(client):
    browser, _ = client
    assert 'data-password-toggle' in browser.get("/login").get_data(as_text=True)
    assert browser.get("/register").get_data(as_text=True).count('data-password-toggle') == 2


@pytest.mark.parametrize("path", ["/workspace", "/history"])
def test_private_pages_redirect_to_login(client, path):
    browser, _ = client
    response = browser.get(path)
    assert response.status_code == 302
    assert "/login?next=" in response.headers["Location"]


def test_division_requires_login(client):
    browser, _ = client
    response = browser.post(
        "/divide",
        data={"dividend": "x^2-1", "divisor": "x-1", "division_variable": "x"},
    )
    assert response.status_code == 302
    assert "/login?next=/divide" in response.headers["Location"]


def test_registration_logs_user_in_and_hashes_password(client):
    browser, database = client
    response = register(browser)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/workspace")

    with sqlite3.connect(database) as connection:
        username, password_hash = connection.execute(
            "SELECT username, password_hash FROM users"
        ).fetchone()
    assert username == "ada"
    assert password_hash != "correct-horse"
    assert password_hash.startswith("scrypt:")

    workspace = browser.get("/workspace").get_data(as_text=True)
    assert "See the structure" in workspace
    assert "ada" in workspace


def test_registration_rejects_invalid_and_duplicate_accounts(client):
    browser, _ = client
    response = browser.post(
        "/register",
        data={"username": "ab", "password": "correct-horse", "confirm_password": "correct-horse"},
    )
    assert response.status_code == 400
    assert "Username must be" in response.get_data(as_text=True)

    register(browser)
    browser.post("/logout")
    duplicate = register(browser, username="ADA")
    assert duplicate.status_code == 400
    assert "already in use" in duplicate.get_data(as_text=True)


def test_login_and_logout_flow(client):
    browser, _ = client
    register(browser)
    browser.post("/logout")
    assert browser.get("/workspace").status_code == 302

    wrong = browser.post("/login", data={"username": "ada", "password": "wrong-pass"})
    assert wrong.status_code == 401
    assert "Invalid username or password" in wrong.get_data(as_text=True)

    signed_in = browser.post(
        "/login", data={"username": "ada", "password": "correct-horse"}
    )
    assert signed_in.status_code == 302
    assert signed_in.headers["Location"].endswith("/workspace")


def test_successful_analysis_is_rendered_and_saved_for_current_user(client):
    browser, database = client
    register(browser)
    response = browser.post("/analyze", data={"expression": "x^2+y^2"})
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Nonnegative" in page
    assert "Quadratic principal minors" in page
    assert "Partial derivatives" in page
    assert "Hessian matrix" in page
    assert "<msup>" in page
    assert "Roots and extrema" in page
    assert "Polynomial graph" in page
    assert "Copy full analysis" in page
    assert "Show detailed root steps" in page
    assert "Back to workspace" in page
    assert "Show certificate selection steps" not in page
    assert "Analyze one polynomial" not in page
    with sqlite3.connect(database) as connection:
        row = connection.execute("SELECT user_id FROM analyses").fetchone()
        user_id = connection.execute("SELECT id FROM users WHERE username = 'ada'").fetchone()[0]
    assert row[0] == user_id


def test_nonhomogeneous_expression_is_explained(client):
    browser, _ = client
    register(browser)
    response = browser.post("/analyze", data={"expression": "x^2+y+1"})
    assert response.status_code == 200
    assert "Nonnegativity is analyzed only for homogeneous" in response.get_data(as_text=True)


def test_invalid_expression_returns_visible_error_without_saving(client):
    browser, database = client
    register(browser)
    response = browser.post("/analyze", data={"expression": "sin(x)"})
    assert response.status_code == 400
    assert "We could not analyze this input" in response.get_data(as_text=True)
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM analyses").fetchone()[0] == 0


@pytest.mark.parametrize(
    "expression",
    [
        "x; y",
        "Mohammadreza Sajedi",
        "x = 2",
        "x[0]",
        "__import__('os')",
        "💥",
    ],
)
def test_bad_analysis_input_stays_on_workspace(client, expression):
    browser, database = client
    register(browser)
    response = browser.post("/analyze", data={"expression": expression})
    page = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "We could not analyze this input" in page
    assert "Polynomial expression" in page
    assert "Analysis complete" not in page
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM analyses").fetchone()[0] == 0


def test_oversized_analysis_request_stays_on_workspace(client):
    browser, database = client
    register(browser)
    response = browser.post("/analyze", data={"expression": "x+" * 40_000 + "1"})
    page = response.get_data(as_text=True)
    assert response.status_code == 413
    assert "The submitted input is too large" in page
    assert "Polynomial expression" in page
    assert "Analysis complete" not in page
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM analyses").fetchone()[0] == 0


def test_polynomial_division_is_rendered_and_saved(client):
    browser, database = client
    register(browser)
    response = browser.post(
        "/divide",
        data={
            "dividend": "x^3-1",
            "divisor": "x-1",
            "division_variable": "x",
        },
    )
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Division result in x" in page
    assert "Exact division" in page
    assert "Quotient" in page
    assert "<msup>" in page
    assert "Dividend" in page
    assert "Divisor" in page
    assert "Main variable" in page
    assert "Show detailed long-division steps" in page
    assert "Back to workspace" in page
    assert "Dividend = Divisor" not in page
    with sqlite3.connect(database) as connection:
        row = connection.execute(
            "SELECT quotient, remainder, user_id FROM polynomial_divisions"
        ).fetchone()
        user_id = connection.execute("SELECT id FROM users WHERE username = 'ada'").fetchone()[0]
    assert row == ("x**2 + x + 1", "0", user_id)


@pytest.mark.parametrize(
    ("dividend", "divisor", "variable", "message"),
    [
        ("x^2", "0", "x", "cannot be zero"),
        ("x^2", "x", "y", "does not appear"),
        ("sin(x)", "x", "x", "not a polynomial"),
    ],
)
def test_invalid_division_is_visible_and_not_saved(
    client, dividend, divisor, variable, message
):
    browser, database = client
    register(browser)
    response = browser.post(
        "/divide",
        data={"dividend": dividend, "divisor": divisor, "division_variable": variable},
    )
    assert response.status_code == 400
    page = response.get_data(as_text=True)
    assert "We could not divide these polynomials" in page
    assert message in page
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM polynomial_divisions").fetchone()[0] == 0


def test_bad_division_input_stays_on_workspace(client):
    browser, database = client
    register(browser)
    response = browser.post(
        "/divide",
        data={
            "dividend": "x^2; remove",
            "divisor": "x-1",
            "division_variable": "x",
        },
    )
    page = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "We could not divide these polynomials" in page
    assert "Dividend" in page
    assert "Polynomial division complete" not in page
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM polynomial_divisions").fetchone()[0] == 0


def test_history_is_isolated_between_accounts(client):
    browser, _ = client
    register(browser, "ada")
    browser.post("/analyze", data={"expression": "(x-y)^2"})
    browser.post("/logout")

    register(browser, "grace")
    grace_history = browser.get("/history/analysis").get_data(as_text=True)
    assert "(x-y)^2" not in grace_history
    assert "No saved analysis results" in grace_history

    browser.post("/analyze", data={"expression": "a^4+b^4"})
    browser.post("/logout")
    browser.post("/login", data={"username": "ada", "password": "correct-horse"})
    ada_history = browser.get("/history/analysis").get_data(as_text=True)
    assert "(x-y)^2" in ada_history
    assert "a^4+b^4" not in ada_history
    assert "<msup>" in ada_history


def test_division_history_is_isolated_between_accounts(client):
    browser, _ = client
    register(browser, "ada")
    browser.post(
        "/divide",
        data={"dividend": "x^3-1", "divisor": "x-1", "division_variable": "x"},
    )
    ada_history = browser.get("/history/division").get_data(as_text=True)
    assert "Two-polynomial operations" in ada_history
    assert "x^3-1" not in ada_history
    assert "Quotient" in ada_history
    assert "with respect to x" in ada_history

    browser.post("/logout")
    register(browser, "grace")
    grace_history = browser.get("/history/division").get_data(as_text=True)
    assert "Two-polynomial operations" not in grace_history
    assert "No saved division results" in grace_history


def test_interpolation_is_rendered_saved_and_reopenable(client):
    browser, database = client
    register(browser)
    points = '[{"x":"0","y":"1"},{"x":"1","y":"2"},{"x":"2","y":"5"}]'
    response = browser.post(
        "/interpolate",
        data={"points_json": points, "interpolation_variable": "x"},
    )
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Interpolating polynomial" in page
    assert "Show detailed Lagrange steps" in page
    assert "Copy report" in page
    assert "polynomial-plot" in page

    with sqlite3.connect(database) as connection:
        interpolation_id, polynomial = connection.execute(
            "SELECT id, polynomial FROM interpolations"
        ).fetchone()
    assert polynomial == "x**2 + 1"

    history = browser.get("/history/interpolation").get_data(as_text=True)
    assert "Polynomials constructed from points" in history
    assert f"/history/interpolation/{interpolation_id}" in history

    reopened = browser.get(f"/history/interpolation/{interpolation_id}")
    assert reopened.status_code == 200
    assert "Interpolating polynomial" in reopened.get_data(as_text=True)


def test_bad_interpolation_input_stays_on_workspace(client):
    browser, database = client
    register(browser)
    points = '[{"x":"0;1","y":"hello"},{"x":"2","y":"3"}]'
    response = browser.post(
        "/interpolate",
        data={"points_json": points, "interpolation_variable": "x"},
    )
    page = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "We could not build the interpolating polynomial" in page
    assert "X coordinate" in page
    assert "Interpolating polynomial ready" not in page
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM interpolations").fetchone()[0] == 0


def test_saved_analysis_can_be_reopened_without_creating_duplicate(client):
    browser, database = client
    register(browser)
    browser.post("/analyze", data={"expression": "x^2-1"})
    with sqlite3.connect(database) as connection:
        analysis_id = connection.execute("SELECT id FROM analyses").fetchone()[0]

    reopened = browser.get(f"/history/analysis/{analysis_id}")
    assert reopened.status_code == 200
    assert "Polynomial graph in x" in reopened.get_data(as_text=True)
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM analyses").fetchone()[0] == 1


def test_history_items_offer_edit_links_for_every_operation(client):
    browser, database = client
    register(browser)
    browser.post("/analyze", data={"expression": "(x-y)^2"})
    browser.post(
        "/divide",
        data={"dividend": "x^3-1", "divisor": "x-1", "division_variable": "x"},
    )
    browser.post(
        "/interpolate",
        data={
            "points_json": '[{"x":"0","y":"1"},{"x":"1","y":"2"}]',
            "interpolation_variable": "t",
        },
    )
    with sqlite3.connect(database) as connection:
        analysis_id = connection.execute("SELECT id FROM analyses").fetchone()[0]
        division_id = connection.execute("SELECT id FROM polynomial_divisions").fetchone()[0]
        interpolation_id = connection.execute("SELECT id FROM interpolations").fetchone()[0]

    analysis_history = browser.get("/history/analysis").get_data(as_text=True)
    division_history = browser.get("/history/division").get_data(as_text=True)
    interpolation_history = browser.get("/history/interpolation").get_data(as_text=True)
    assert f'/history/analysis/{analysis_id}/edit#analysis-tool' in analysis_history
    assert f'/history/division/{division_id}/edit#division-tool' in division_history
    assert f'/history/interpolation/{interpolation_id}/edit#interpolation-tool' in interpolation_history
    assert 'class="edit-result"' in analysis_history
    assert ">Edit</a>" in division_history
    assert ">Edit</a>" in interpolation_history


def test_edit_history_prefills_each_workspace_form_without_saving(client):
    browser, database = client
    register(browser)
    browser.post("/analyze", data={"expression": "(x-y)^2"})
    browser.post(
        "/divide",
        data={"dividend": "x^4-1", "divisor": "x^2+1", "division_variable": "x"},
    )
    points = '[{"x":"-1","y":"2"},{"x":"3","y":"5"}]'
    browser.post(
        "/interpolate",
        data={"points_json": points, "interpolation_variable": "z"},
    )
    with sqlite3.connect(database) as connection:
        analysis_id = connection.execute("SELECT id FROM analyses").fetchone()[0]
        division_id = connection.execute("SELECT id FROM polynomial_divisions").fetchone()[0]
        interpolation_id = connection.execute("SELECT id FROM interpolations").fetchone()[0]

    analysis_page = browser.get(f"/history/analysis/{analysis_id}/edit").get_data(as_text=True)
    assert 'name="expression" value="(x-y)^2"' in analysis_page
    assert 'id="analysis-tool" data-edit-target' in analysis_page

    division_page = browser.get(f"/history/division/{division_id}/edit").get_data(as_text=True)
    assert 'name="dividend" value="x^4-1"' in division_page
    assert 'name="divisor" value="x^2+1"' in division_page
    assert 'name="division_variable" value="x"' in division_page
    assert 'id="division-tool" data-edit-target' in division_page

    interpolation_page = html.unescape(
        browser.get(f"/history/interpolation/{interpolation_id}/edit").get_data(as_text=True)
    )
    assert 'name="interpolation_variable" value="z"' in interpolation_page
    assert '"x": "-1"' in interpolation_page
    assert '"y": "5"' in interpolation_page
    assert 'id="interpolation-tool" data-interpolation data-edit-target' in interpolation_page

    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM analyses").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM polynomial_divisions").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM interpolations").fetchone()[0] == 1


@pytest.mark.parametrize(
    ("create_path", "data", "table", "result_path", "history_path"),
    [
        ("/analyze", {"expression": "x^2-1"}, "analyses", "/history/analysis/{id}", "/history/analysis"),
        (
            "/divide",
            {"dividend": "x^2-1", "divisor": "x-1", "division_variable": "x"},
            "polynomial_divisions",
            "/history/division/{id}",
            "/history/division",
        ),
        (
            "/interpolate",
            {"points_json": '[{"x":"0","y":"1"},{"x":"1","y":"2"}]', "interpolation_variable": "x"},
            "interpolations",
            "/history/interpolation/{id}",
            "/history/interpolation",
        ),
    ],
)
def test_reopened_result_back_returns_to_its_history_category(
    client, create_path, data, table, result_path, history_path
):
    browser, database = client
    register(browser)
    browser.post(create_path, data=data)
    with sqlite3.connect(database) as connection:
        item_id = connection.execute(f"SELECT id FROM {table}").fetchone()[0]

    page = browser.get(result_path.format(id=item_id)).get_data(as_text=True)
    assert f'href="{history_path}" data-history-back' in page
    assert 'href="/workspace">← Back to workspace</a>' in page


@pytest.mark.parametrize(
    ("create_path", "data", "table", "edit_path"),
    [
        ("/analyze", {"expression": "x^2-1"}, "analyses", "/history/analysis/{id}/edit"),
        (
            "/divide",
            {"dividend": "x^2-1", "divisor": "x-1", "division_variable": "x"},
            "polynomial_divisions",
            "/history/division/{id}/edit",
        ),
        (
            "/interpolate",
            {"points_json": '[{"x":"0","y":"1"},{"x":"1","y":"2"}]', "interpolation_variable": "x"},
            "interpolations",
            "/history/interpolation/{id}/edit",
        ),
    ],
)
def test_user_cannot_edit_another_users_history_item(
    client, create_path, data, table, edit_path
):
    browser, database = client
    register(browser, "ada")
    browser.post(create_path, data=data)
    with sqlite3.connect(database) as connection:
        item_id = connection.execute(f"SELECT id FROM {table}").fetchone()[0]
    browser.post("/logout")
    register(browser, "grace")
    assert browser.get(edit_path.format(id=item_id)).status_code == 404


def test_back_to_workspace_starts_with_empty_inputs(client):
    browser, _ = client
    register(browser)
    result_page = browser.post("/analyze", data={"expression": "x^2-1"})
    assert "Back to workspace" in result_page.get_data(as_text=True)

    workspace = browser.get("/workspace").get_data(as_text=True)
    assert 'name="expression" value=""' in workspace
    assert 'name="dividend" value=""' in workspace
    assert 'name="divisor" value=""' in workspace
    assert 'name="points_json" value="[]"' in workspace


def test_user_cannot_reopen_another_users_result(client):
    browser, database = client
    register(browser, "ada")
    browser.post("/analyze", data={"expression": "x^2-1"})
    with sqlite3.connect(database) as connection:
        analysis_id = connection.execute("SELECT id FROM analyses").fetchone()[0]
    browser.post("/logout")
    register(browser, "grace")
    assert browser.get(f"/history/analysis/{analysis_id}").status_code == 404


def test_footer_credit_lines_are_removed(client):
    browser, _ = client
    response = browser.get("/")
    page = response.get_data(as_text=True)
    assert "Symbolic analysis powered by SymPy" not in page
    assert "Private account history · Exact when possible" not in page


def test_history_starts_with_three_operation_choices(client):
    browser, _ = client
    register(browser)
    page = browser.get("/history").get_data(as_text=True)
    assert "Choose a history" in page
    assert '/history/analysis' in page
    assert '/history/division' in page
    assert '/history/interpolation' in page


@pytest.mark.parametrize("unsafe_next", ["https://example.com", "//example.com", "/\\example.com"])
def test_external_next_url_is_not_used_after_login(client, unsafe_next):
    browser, _ = client
    register(browser)
    browser.post("/logout")
    response = browser.post(
        "/login",
        data={
            "username": "ada",
            "password": "correct-horse",
            "next": unsafe_next,
        },
    )
    assert response.headers["Location"].endswith("/workspace")


def test_csrf_is_required_when_security_is_enabled(tmp_path):
    app = create_app(database_path=tmp_path / "secure.db", testing=False)
    browser = app.test_client()
    response = browser.post(
        "/register",
        data={
            "username": "ada",
            "password": "correct-horse",
            "confirm_password": "correct-horse",
        },
    )
    assert response.status_code == 400
