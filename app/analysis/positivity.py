"""Sound nonnegativity checks for homogeneous polynomials on R^n."""

from dataclasses import dataclass
from enum import Enum
from itertools import combinations, product
from pathlib import Path
import shutil
import subprocess
import sys

import sympy as sp

from app.core.homogeneity import check_homogeneity


class NonnegativityStatus(str, Enum):
    NONNEGATIVE = "nonnegative"
    NOT_NONNEGATIVE = "not_nonnegative"
    UNDETERMINED = "undetermined"


@dataclass(frozen=True)
class NonnegativityResult:
    status: NonnegativityStatus
    method: str
    explanation: str


def check_nonnegativity(poly: sp.Poly, *, solver_timeout_seconds: int = 15) -> NonnegativityResult:
    """Check p(x) >= 0 for every real x, without guessing on hard cases.

    Fast methods handle common forms. For rational coefficients, an optional
    Z3 nonlinear-real-arithmetic query decides whether p(x) < 0 is possible.
    A solver timeout or unavailable solver returns UNDETERMINED.
    """
    if not isinstance(poly, sp.Poly):
        raise TypeError("Expected a SymPy Poly object.")
    if not isinstance(solver_timeout_seconds, int) or solver_timeout_seconds <= 0:
        raise ValueError("solver_timeout_seconds must be a positive integer.")
    homogeneity = check_homogeneity(poly)
    if not homogeneity.is_homogeneous:
        raise ValueError("Expected a homogeneous polynomial.")
    if any(coefficient.is_real is not True for coefficient in poly.coeffs()):
        raise ValueError("Coefficients must be known real numbers.")

    if poly.is_zero:
        return NonnegativityResult(
            NonnegativityStatus.NONNEGATIVE, "zero", "The zero polynomial is nonnegative."
        )

    degree = homogeneity.degree
    if degree == 0:
        sign = _sign(poly.coeffs()[0])
        if sign is None:
            return _undetermined("The sign of the constant is not known.")
        return NonnegativityResult(
            NonnegativityStatus.NONNEGATIVE if sign >= 0 else NonnegativityStatus.NOT_NONNEGATIVE,
            "constant", "The constant has a known sign."
        )

    if degree % 2:
        return NonnegativityResult(
            NonnegativityStatus.NOT_NONNEGATIVE,
            "odd_degree", "A nonzero odd-degree homogeneous polynomial changes sign under x -> -x."
        )

    if degree == 2:
        return _check_quadratic(poly)

    # Homogeneity reduces a binary form p(x, y) to f(t) = p(t, 1).
    # The real-root multiplicities of f give an exact global sign test.
    if len(poly.gens) <= 2 and all(coefficient.is_algebraic is True for coefficient in poly.coeffs()):
        try:
            return _check_binary_form(poly)
        except (NotImplementedError, sp.PolynomialError, ValueError):
            return _undetermined("SymPy could not isolate the real roots of this binary form.")

    coefficient, factors = sp.factor_list(poly.as_expr())
    if _sign(coefficient) == 1 and factors and all(exponent % 2 == 0 for _, exponent in factors):
        return NonnegativityResult(
            NonnegativityStatus.NONNEGATIVE, "even_factors",
            "The polynomial is a positive constant times a product of even powers."
        )

    if all(all(power % 2 == 0 for power in monomial) and _sign(coefficient) == 1
           for monomial, coefficient in poly.terms()):
        return NonnegativityResult(
            NonnegativityStatus.NONNEGATIVE, "even_monomials",
            "Every term is a positive coefficient times a product of even powers."
        )

    # A negative evaluation is a rigorous counterexample, even when no
    # general symbolic proof method is available for the polynomial.
    if len(poly.gens) <= 4:
        for point in product((-2, -1, 0, 1, 2), repeat=len(poly.gens)):
            if _sign(poly.eval(dict(zip(poly.gens, point)))) == -1:
                assignment = ", ".join(f"{symbol}={value}" for symbol, value in zip(poly.gens, point))
                return NonnegativityResult(
                    NonnegativityStatus.NOT_NONNEGATIVE, "negative_witness",
                    f"The polynomial is negative at {assignment}."
                )

    return _check_with_z3(poly, solver_timeout_seconds)


def _check_quadratic(poly: sp.Poly) -> NonnegativityResult:
    # p(x) = x.T * matrix * x. For a real symmetric matrix, all principal
    # minors are nonnegative exactly when the quadratic form is nonnegative.
    variables = poly.gens
    matrix = sp.hessian(poly.as_expr(), variables) / 2
    unknown = False
    for size in range(1, len(variables) + 1):
        for indices in combinations(range(len(variables)), size):
            minor = sp.factor(matrix.extract(indices, indices).det())
            sign = _sign(minor)
            if sign == -1:
                return NonnegativityResult(
                    NonnegativityStatus.NOT_NONNEGATIVE, "quadratic_principal_minors",
                    f"Principal minor {indices} is negative: {minor}."
                )
            if sign is None:
                unknown = True
    if unknown:
        return _undetermined("The sign of at least one principal minor is unknown.")
    return NonnegativityResult(
        NonnegativityStatus.NONNEGATIVE, "quadratic_principal_minors",
        "All principal minors of the quadratic-form matrix are nonnegative."
    )


def _check_binary_form(poly: sp.Poly) -> NonnegativityResult:
    variables = poly.gens
    if len(variables) == 1:
        coefficient = poly.LC()
        return NonnegativityResult(
            NonnegativityStatus.NONNEGATIVE if _sign(coefficient) == 1 else NonnegativityStatus.NOT_NONNEGATIVE,
            "binary_real_roots", "An even power has the sign of its coefficient."
        )

    x, y = variables
    algebraic_coefficients = not all(coefficient.is_Rational for coefficient in poly.coeffs())
    expression = poly.as_expr().subs(y, 1)
    reduced = sp.Poly(expression, x, extension=True) if algebraic_coefficients else sp.Poly(expression, x)
    if reduced.is_zero:
        # A nonzero homogeneous binary form cannot vanish after y = 1.
        raise AssertionError("Unexpected zero dehomogenization.")
    if _sign(reduced.LC()) == -1:
        return NonnegativityResult(
            NonnegativityStatus.NOT_NONNEGATIVE, "binary_real_roots",
            "The dehomogenized polynomial is negative for sufficiently large positive t."
        )

    if algebraic_coefficients:
        real_roots = reduced.real_roots(multiple=False)
    else:
        real_roots = reduced.intervals()  # Exact isolation, including multiplicities.
    odd_root = next((root for root, multiplicity in real_roots if multiplicity % 2), None)
    if odd_root is not None:
        return NonnegativityResult(
            NonnegativityStatus.NOT_NONNEGATIVE, "binary_real_roots",
            f"A real root in {odd_root} has odd multiplicity, so the sign changes."
        )
    return NonnegativityResult(
        NonnegativityStatus.NONNEGATIVE, "binary_real_roots",
        "The leading coefficient is positive and every real root has even multiplicity."
    )


def find_z3_executable() -> str | None:
    """Return a bundled or system Z3 executable path, if one is available."""
    executable_name = "z3.exe" if sys.platform == "win32" else "z3"

    if getattr(sys, "frozen", False):
        bundle_root = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
        bundled_z3 = bundle_root / "bin" / executable_name
        if bundled_z3.is_file():
            return str(bundled_z3)

    project_root = Path(__file__).resolve().parents[2]
    bundled_z3 = project_root / "bin" / executable_name
    if bundled_z3.is_file():
        return str(bundled_z3)

    # A virtual environment normally uses Scripts on Windows and bin on
    # macOS/Linux. Check both layouts because the interpreter may be invoked
    # by its full path without adding either directory to PATH.
    interpreter_directory = Path(sys.executable).resolve().parent
    environment_root = interpreter_directory.parent
    environment_directories = (
        interpreter_directory,
        environment_root / "Scripts",
        environment_root / "bin",
    )
    for directory in environment_directories:
        environment_z3 = directory / executable_name
        if environment_z3.is_file():
            return str(environment_z3)

    return shutil.which("z3")


def _check_with_z3(poly: sp.Poly, timeout_seconds: int) -> NonnegativityResult:
    executable = find_z3_executable()
    if executable is None:
        return _undetermined("Z3 is unavailable; install it to analyze general multivariate forms.")
    if not all(coefficient.is_Rational for coefficient in poly.coeffs()):
        return _undetermined("The general solver currently requires rational coefficients.")

    # For an even homogeneous form, a negative value at any nonzero point
    # can be scaled (and, if needed, negated) so one coordinate equals 1.
    # Test all such affine charts using one fewer real variable than p has.
    variable_count = len(poly.gens) - 1
    declarations = "\n".join(f"(declare-const v{index} Real)" for index in range(variable_count))
    charts = [_smt_chart(poly, fixed_index) for fixed_index in range(len(poly.gens))]
    negative_charts = [f"(< {expression} 0)" for expression in charts]
    condition = negative_charts[0] if len(negative_charts) == 1 else f"(or {' '.join(negative_charts)})"
    query = (
        "(set-logic QF_NRA)\n"
        f"{declarations}\n"
        f"(assert {condition})\n"
        "(check-sat-using qfnra-nlsat)\n"
    )
    try:
        completed = subprocess.run(
            [executable, "-in", "-smt2"], input=query, text=True,
            capture_output=True, timeout=timeout_seconds, check=False,
        )
    except (subprocess.TimeoutExpired, OSError):
        return _undetermined("Z3 did not complete within the time limit.")
    answer = completed.stdout.strip().splitlines()
    if completed.returncode != 0 or len(answer) != 1:
        return _undetermined("Z3 did not return a valid decision.")
    if answer[0] == "unsat":
        return NonnegativityResult(
            NonnegativityStatus.NONNEGATIVE, "z3_qfnra",
            "No real assignment makes the polynomial negative."
        )
    if answer[0] == "sat":
        return NonnegativityResult(
            NonnegativityStatus.NOT_NONNEGATIVE, "z3_qfnra",
            "A real assignment making the polynomial negative exists."
        )
    return _undetermined("Z3 could not decide this query.")


def _smt_chart(poly: sp.Poly, fixed_index: int) -> str:
    variable_names = {}
    next_index = 0
    for index in range(len(poly.gens)):
        if index != fixed_index:
            variable_names[index] = f"v{next_index}"
            next_index += 1
    terms = []
    for powers, coefficient in poly.terms():
        factors = [_smt_rational(coefficient)]
        for index, power in enumerate(powers):
            if index != fixed_index:
                factors.extend([variable_names[index]] * power)
        terms.append(factors[0] if len(factors) == 1 else f"(* {' '.join(factors)})")
    return terms[0] if len(terms) == 1 else f"(+ {' '.join(terms)})"


def _smt_rational(value: sp.Rational) -> str:
    numerator, denominator = int(value.p), int(value.q)
    positive = str(abs(numerator)) if denominator == 1 else f"(/ {abs(numerator)} {denominator})"
    return f"(- {positive})" if numerator < 0 else positive


def _sign(value: sp.Expr) -> int | None:
    value = sp.simplify(value)
    if value.is_positive is True:
        return 1
    if value.is_zero is True:
        return 0
    if value.is_negative is True:
        return -1
    return None


def _undetermined(explanation: str) -> NonnegativityResult:
    return NonnegativityResult(NonnegativityStatus.UNDETERMINED, "unsupported", explanation)
