import pytest
import sympy as sp
import subprocess

import app.analysis.positivity as positivity
from app.analysis.positivity import (
    NonnegativityStatus,
    check_nonnegativity,
    find_z3_executable,
)
from app.core.parser import parse_polynomial
from app.core.validator import validate_polynomial


def analyze(expression):
    expr, variables = parse_polynomial(expression)
    return check_nonnegativity(validate_polynomial(expr, variables))


def test_bundled_z3_is_detected_without_system_path(tmp_path, monkeypatch):
    module_path = tmp_path / "app" / "analysis" / "positivity.py"
    bundled_z3 = tmp_path / "bin" / "z3.exe"
    bundled_z3.parent.mkdir()
    bundled_z3.touch()

    monkeypatch.setattr(positivity, "__file__", str(module_path))
    monkeypatch.setattr(positivity.sys, "platform", "win32")
    monkeypatch.setattr(positivity.shutil, "which", lambda _: None)

    assert positivity.find_z3_executable() == str(bundled_z3)


@pytest.mark.parametrize("z3_directory_name", ["Scripts", "bin"])
def test_virtual_environment_z3_is_detected_without_system_path(
    tmp_path, monkeypatch, z3_directory_name
):
    module_path = tmp_path / "project" / "app" / "analysis" / "positivity.py"
    interpreter = tmp_path / "project" / ".venv" / "Scripts" / "python.exe"
    environment_z3 = interpreter.parent.parent / z3_directory_name / "z3.exe"
    interpreter.parent.mkdir(parents=True)
    interpreter.touch()
    environment_z3.parent.mkdir(parents=True, exist_ok=True)
    environment_z3.touch()

    monkeypatch.setattr(positivity, "__file__", str(module_path))
    monkeypatch.setattr(positivity.sys, "executable", str(interpreter))
    monkeypatch.setattr(positivity.sys, "platform", "win32")
    monkeypatch.setattr(positivity.shutil, "which", lambda _: None)

    assert positivity.find_z3_executable() == str(environment_z3)


@pytest.mark.parametrize("expression", [
    "0", "5", "x^2", "(x-y)^2", "x^2+2xy+y^2",
    "x^2+y^2+z^2", "x^4+2x^2y^2+y^4", "x^2+0y^2",
])
def test_proven_nonnegative(expression):
    assert analyze(expression).status is NonnegativityStatus.NONNEGATIVE


@pytest.mark.parametrize("expression", [
    "-5", "x", "x^3+y^3", "-x^2", "x^2-y^2", "x^2+3xy+y^2",
    "-x^2-2xy-y^2",
])
def test_proven_not_nonnegative(expression):
    assert analyze(expression).status is NonnegativityStatus.NOT_NONNEGATIVE


@pytest.mark.skipif(find_z3_executable() is None, reason="Z3 executable is unavailable")
def test_motzkin_form_proven_with_general_solver():
    result = analyze("x^4y^2+x^2y^4+z^6-3x^2y^2z^2")
    assert result.status is NonnegativityStatus.NONNEGATIVE
    assert result.method == "z3_qfnra"


def test_rejects_nonhomogeneous_input():
    with pytest.raises(ValueError, match="homogeneous"):
        analyze("x^2+1")


def test_rejects_non_polynomial_object():
    with pytest.raises(TypeError):
        check_nonnegativity(sp.Symbol("x")**2)


def test_rejects_nonreal_coefficient():
    x = sp.Symbol("x")
    with pytest.raises(ValueError, match="real"):
        check_nonnegativity(sp.Poly(sp.I*x**2, x))


def test_quadratic_boundary_is_semidefinite():
    result = analyze("x^2-2xy+y^2")
    assert result.status is NonnegativityStatus.NONNEGATIVE
    assert result.method == "quadratic_principal_minors"


def test_higher_degree_negative_witness():
    result = analyze("x^4-3x^2y^2+y^4")
    assert result.status is NonnegativityStatus.NOT_NONNEGATIVE
    assert result.method == "binary_real_roots"


@pytest.mark.parametrize("expression", [
    "x^4-x^2y^2+y^4", "(x-y)^4", "x^6-x^3y^3+y^6",
    "x^8+y^8", "x^2y^4", "x^4y^2+y^6",
])
def test_exact_high_degree_binary_nonnegative(expression):
    result = analyze(expression)
    assert result.status is NonnegativityStatus.NONNEGATIVE
    assert result.method == "binary_real_roots"


@pytest.mark.parametrize("expression", [
    "-x^4-y^4", "x^4-y^4", "x^6-3x^4y^2+x^2y^4",
])
def test_exact_high_degree_binary_negative(expression):
    result = analyze(expression)
    assert result.status is NonnegativityStatus.NOT_NONNEGATIVE
    assert result.method == "binary_real_roots"


def test_exact_binary_form_with_algebraic_coefficients():
    x, y = sp.symbols("x y")
    positive = sp.Poly(x**4 - sp.sqrt(2)*x**2*y**2 + y**4, x, y)
    negative = sp.Poly(x**4 - 3*sp.sqrt(2)*x**2*y**2 + y**4, x, y)
    assert check_nonnegativity(positive).status is NonnegativityStatus.NONNEGATIVE
    assert check_nonnegativity(negative).status is NonnegativityStatus.NOT_NONNEGATIVE


def test_multivariable_even_factor_proof():
    result = analyze("(x-y+z)^4")
    assert result.status is NonnegativityStatus.NONNEGATIVE
    assert result.method == "even_factors"


def test_multivariable_negative_witness():
    result = analyze("x^4+y^4+z^4-4x^2y^2")
    assert result.status is NonnegativityStatus.NOT_NONNEGATIVE
    assert result.method == "negative_witness"


@pytest.mark.skipif(find_z3_executable() is None, reason="Z3 executable is unavailable")
def test_general_solver_finds_non_grid_counterexample():
    result = analyze("(x-3y)^2*(x^2+y^2+z^2)-y^4")
    assert result.status is NonnegativityStatus.NOT_NONNEGATIVE
    assert result.method == "z3_qfnra"


@pytest.mark.skipif(find_z3_executable() is None, reason="Z3 executable is unavailable")
@pytest.mark.parametrize("expression, expected", [
    ("x^4+y^4+z^4-2x^2y^2", NonnegativityStatus.NONNEGATIVE),
    ("x^4y^2+x^2y^4+z^6-3x^2y^2z^2+w^6", NonnegativityStatus.NONNEGATIVE),
    ("(x-3y)^2*(x^2+y^2+z^2+w^2)-y^4", NonnegativityStatus.NOT_NONNEGATIVE),
])
def test_general_solver_across_degrees_and_dimensions(expression, expected):
    result = analyze(expression)
    assert result.status is expected
    assert result.method == "z3_qfnra"


@pytest.mark.skipif(find_z3_executable() is None, reason="Z3 executable is unavailable")
def test_general_solver_with_exact_fractional_coefficients():
    x, y, z = sp.symbols("x y z")
    poly = sp.Poly(x**4 + y**4 + z**4 - sp.Rational(3, 2)*x**2*y**2, x, y, z)
    result = check_nonnegativity(poly)
    assert result.status is NonnegativityStatus.NONNEGATIVE
    assert result.method == "z3_qfnra"


def test_missing_general_solver_returns_undetermined(monkeypatch):
    monkeypatch.setattr("app.analysis.positivity.find_z3_executable", lambda: None)
    result = analyze("x^4y^2+x^2y^4+z^6-3x^2y^2z^2")
    assert result.status is NonnegativityStatus.UNDETERMINED


def test_general_solver_timeout_returns_undetermined(monkeypatch):
    monkeypatch.setattr("app.analysis.positivity.find_z3_executable", lambda: "z3")

    def time_out(*args, **kwargs):
        raise subprocess.TimeoutExpired("z3", 1)

    monkeypatch.setattr("app.analysis.positivity.subprocess.run", time_out)
    result = analyze("x^4y^2+x^2y^4+z^6-3x^2y^2z^2")
    assert result.status is NonnegativityStatus.UNDETERMINED


def test_general_solver_unknown_returns_undetermined(monkeypatch):
    monkeypatch.setattr("app.analysis.positivity.find_z3_executable", lambda: "z3")
    monkeypatch.setattr(
        "app.analysis.positivity.subprocess.run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args, 0, "unknown\n", ""),
    )
    result = analyze("x^4y^2+x^2y^4+z^6-3x^2y^2z^2")
    assert result.status is NonnegativityStatus.UNDETERMINED


@pytest.mark.skipif(find_z3_executable() is None, reason="Z3 executable is unavailable")
def test_homogeneous_scaling_and_variable_order_do_not_change_verdict():
    x, y, z = sp.symbols("x y z")
    base = x**4 + y**4 + z**4 - 2*x**2*y**2
    for expression in (base, 7*base, base.xreplace({x: z, z: x})):
        result = check_nonnegativity(sp.Poly(expression, x, y, z))
        assert result.status is NonnegativityStatus.NONNEGATIVE


def test_invalid_solver_timeout_rejected_even_for_easy_input():
    x = sp.Symbol("x")
    with pytest.raises(ValueError, match="positive integer"):
        check_nonnegativity(sp.Poly(x**2, x), solver_timeout_seconds=0)
