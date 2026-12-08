"""Convert domain results to a stable, English UI report."""

import re

import sympy as sp
from markupsafe import Markup

from app.analysis.advanced import build_plot
from app.analysis.division import PolynomialDivisionResult
from app.analysis.interpolation import InterpolationResult
from app.analysis.positivity import NonnegativityStatus
from app.services.analyzer import AnalysisOutcome


STATUS_LABELS = {
    NonnegativityStatus.NONNEGATIVE: "Nonnegative",
    NonnegativityStatus.NOT_NONNEGATIVE: "Not nonnegative",
    NonnegativityStatus.UNDETERMINED: "Undetermined",
}

METHOD_LABELS = {
    "zero": "Zero polynomial",
    "constant": "Constant sign",
    "odd_degree": "Odd-degree symmetry",
    "quadratic_principal_minors": "Quadratic principal minors",
    "binary_real_roots": "Exact real-root analysis",
    "even_factors": "Even-power factorization",
    "even_monomials": "Nonnegative even monomials",
    "negative_witness": "Negative witness",
    "z3_qfnra": "Z3 nonlinear real arithmetic",
    "unsupported": "Current proof methods",
}


def _text(expression: sp.Expr) -> str:
    return sp.sstr(expression)


_SUPERSCRIPTS = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")
_INTEGER_POWER = re.compile(r"\*\*(-?\d+)")


def _readable(value: object) -> str:
    """Format plain-text math for copied reports and explanatory steps."""
    text = sp.sstr(value) if isinstance(value, sp.Basic) else str(value)
    text = _INTEGER_POWER.sub(lambda match: match.group(1).translate(_SUPERSCRIPTS), text)
    return text.replace("*", "·")


def _math(expression: sp.Expr, *, display: str = "block") -> Markup:
    """Render trusted SymPy output as browser-native Presentation MathML."""
    body = sp.printing.mathml(expression, printer="presentation")
    return Markup(
        f'<math xmlns="http://www.w3.org/1998/Math/MathML" '
        f'display="{display}">{body}</math>'
    )


def math_from_stored_expression(expression: str) -> Markup:
    """Render an expression previously normalized and stored by this app."""
    return _math(sp.sympify(expression, evaluate=False), display="inline")


def generate_report(outcome: AnalysisOutcome) -> dict[str, object]:
    """Build a view model without exposing mutable SymPy structures."""
    operations = outcome.operations
    report: dict[str, object] = {
        "input_expression": outcome.input_expression,
        "normalized_expression": outcome.normalized_expression,
        "normalized_math": _math(operations.expanded),
        "variables": list(outcome.variables),
        "variables_label": ", ".join(outcome.variables) if outcome.variables else "Constant",
        "is_homogeneous": outcome.is_homogeneous,
        "homogeneity_label": "Homogeneous" if outcome.is_homogeneous else "Not homogeneous",
        "degree": outcome.degree,
        "total_degree": operations.total_degree,
        "term_count": operations.term_count,
        "expanded": _text(operations.expanded),
        "expanded_math": _math(operations.expanded),
        "factored": _text(operations.factored),
        "factored_math": _math(operations.factored),
        "simplified": _text(operations.simplified),
        "simplified_math": _math(operations.simplified),
        "derivatives": [
            {
                "variable": str(variable),
                "expression": _text(derivative),
                "math": _math(derivative, display="inline"),
            }
            for variable, derivative in operations.partial_derivatives
        ],
        "gradient": [_text(value) for value in operations.gradient],
        "gradient_math": _math(sp.Matrix([operations.gradient])) if operations.gradient else None,
        "hessian": [[_text(value) for value in row] for row in operations.hessian],
        "hessian_math": _math(sp.Matrix(operations.hessian)) if operations.hessian else None,
        "positivity_status": None,
        "positivity_label": "Skipped",
        "method": None,
        "method_label": None,
        "explanation": "Nonnegativity is analyzed only for homogeneous polynomials.",
        "roots_available": outcome.roots.available,
        "roots_message": outcome.roots.message,
        "roots": [
            {
                "value": _text(item.value),
                "math": _math(item.value, display="inline"),
                "multiplicity": item.multiplicity,
                "is_real": item.is_real,
            }
            for item in outcome.roots.roots
        ],
        "root_steps": [_readable(step) for step in outcome.roots.steps],
        "extrema_available": outcome.extrema.available,
        "extrema_message": outcome.extrema.message,
        "local_extrema": [
            {
                "kind": item.kind.title(),
                "x": _text(item.x),
                "value": _text(item.value),
                "point_math": _math(sp.Tuple(item.x, item.value), display="inline"),
            }
            for item in outcome.extrema.local_points
        ],
        "global_minima": [
            {"x": _text(item.x), "value": _text(item.value), "point_math": _math(sp.Tuple(item.x, item.value), display="inline")}
            for item in outcome.extrema.global_minima
        ],
        "global_maxima": [
            {"x": _text(item.x), "value": _text(item.value), "point_math": _math(sp.Tuple(item.x, item.value), display="inline")}
            for item in outcome.extrema.global_maxima
        ],
        "extrema_steps": [_readable(step) for step in outcome.extrema.steps],
        "plot_available": outcome.plot.available,
        "plot_message": outcome.plot.message,
        "plot_variable": outcome.plot.variable,
        "plot_points": [list(point) for point in outcome.plot.points],
    }
    if outcome.nonnegativity is not None:
        result = outcome.nonnegativity
        report.update(
            positivity_status=result.status.value,
            positivity_label=STATUS_LABELS[result.status],
            method=result.method,
            method_label=METHOD_LABELS.get(result.method, result.method),
            explanation=result.explanation,
        )
    report["nonnegativity_steps"] = [
        "Confirm that every input term has a nonnegative integer exponent.",
        f"Check total degrees: the polynomial is {report['homogeneity_label'].lower()}"
        + (f" of degree {report['degree']}." if report["degree"] is not None else "."),
        f"Select the certificate method: {report['method_label'] or 'not applicable'}.",
        str(report["explanation"]),
    ]
    roots_text = ", ".join(
        f"{_readable(item['value'])} (multiplicity {item['multiplicity']})" for item in report["roots"]
    ) or report["roots_message"]
    local_text = ", ".join(
        f"{item['kind']} at ({_readable(item['x'])}, {_readable(item['value'])})" for item in report["local_extrema"]
    ) or "None"
    report["copy_text"] = "\n".join(
        [
            "POLYNOMIAL LAB — ANALYSIS REPORT",
            f"Input: {outcome.input_expression}",
            f"Normalized: {_readable(outcome.normalized_expression)}",
            f"Variables: {report['variables_label']}",
            f"Total degree: {report['total_degree']}",
            f"Homogeneity: {report['homogeneity_label']}",
            f"Expanded: {_readable(report['expanded'])}",
            f"Factored: {_readable(report['factored'])}",
            f"Gradient: {', '.join(_readable(value) for value in report['gradient']) or 'None'}",
            f"Roots: {roots_text}",
            f"Local extrema: {local_text}",
            f"Global extrema: {report['extrema_message']}",
            f"Nonnegativity: {report['positivity_label']}",
            f"Method: {report['method_label'] or 'Not applicable'}",
            f"Explanation: {report['explanation']}",
        ]
    )
    return report


def generate_division_report(result: PolynomialDivisionResult) -> dict[str, object]:
    """Build the UI representation of an exact polynomial division result."""
    report = {
        "dividend": _text(result.dividend),
        "dividend_math": _math(result.dividend),
        "divisor": _text(result.divisor),
        "divisor_math": _math(result.divisor),
        "variable": result.variable,
        "quotient": _text(result.quotient),
        "quotient_math": _math(result.quotient),
        "remainder": _text(result.remainder),
        "remainder_math": _math(result.remainder),
        "is_exact": result.is_exact,
        "identity_math": _math(
            sp.Eq(
                result.dividend,
                result.divisor * result.quotient + result.remainder,
                evaluate=False,
            )
        ),
        "steps": _division_steps(result),
    }
    report["copy_text"] = "\n".join(
        [
            "POLYNOMIAL LAB — DIVISION REPORT",
            f"Dividend: {_readable(report['dividend'])}",
            f"Divisor: {_readable(report['divisor'])}",
            f"Variable: {report['variable']}",
            f"Quotient: {_readable(report['quotient'])}",
            f"Remainder: {_readable(report['remainder'])}",
            f"Exact: {'Yes' if report['is_exact'] else 'No'}",
        ]
    )
    return report


def _division_steps(result: PolynomialDivisionResult) -> list[str]:
    variable = sp.Symbol(result.variable)
    divisor = sp.Poly(result.divisor, variable, domain="EX")
    current = sp.Poly(result.dividend, variable, domain="EX")
    steps = [
        f"Arrange dividend and divisor by descending powers of {result.variable}.",
        f"Start with dividend {sp.sstr(result.dividend)} and divisor {sp.sstr(result.divisor)}.",
    ]
    step_number = 1
    while not current.is_zero and current.degree() >= divisor.degree():
        term = sp.cancel(
            current.LC() / divisor.LC()
            * variable ** (current.degree() - divisor.degree())
        )
        product = sp.expand(term * result.divisor)
        next_expression = sp.expand(current.as_expr() - product)
        steps.append(
            f"Round {step_number}: divide leading terms to get {sp.sstr(term)}; "
            f"multiply the divisor to get {sp.sstr(product)}."
        )
        steps.append(
            f"Subtract: ({sp.sstr(current.as_expr())}) - ({sp.sstr(product)}) "
            f"= {sp.sstr(next_expression)}."
        )
        current = sp.Poly(next_expression, variable, domain="EX")
        step_number += 1
    steps.append(
        f"The remaining expression {sp.sstr(result.remainder)} has lower degree than the divisor, so division stops."
    )
    steps.append(
        f"Verify: {sp.sstr(result.dividend)} = ({sp.sstr(result.divisor)})"
        f"({sp.sstr(result.quotient)}) + {sp.sstr(result.remainder)}."
    )
    return [_readable(step) for step in steps]


def generate_interpolation_report(result: InterpolationResult) -> dict[str, object]:
    points_text = ", ".join(f"({_readable(x)}, {_readable(y)})" for x, y in result.points)
    variable = sp.Symbol(result.variable)
    plot = build_plot(sp.Poly(result.expanded, variable), [variable], [x for x, _ in result.points])
    report = {
        "variable": result.variable,
        "points": [
            {"x": _text(x), "y": _text(y), "math": _math(sp.Tuple(x, y), display="inline")}
            for x, y in result.points
        ],
        "polynomial": _text(result.expanded),
        "polynomial_math": _math(result.expanded),
        "steps": [_readable(step) for step in result.steps],
        "plot_points": [list(point) for point in plot.points],
    }
    report["copy_text"] = "\n".join(
        [
            "POLYNOMIAL LAB — INTERPOLATION REPORT",
            f"Points: {points_text}",
            f"Variable: {result.variable}",
            f"Interpolating polynomial: {_readable(report['polynomial'])}",
        ]
    )
    return report


def history_status_label(status: str | None) -> str:
    labels = {
        "nonnegative": "Nonnegative",
        "not_nonnegative": "Not nonnegative",
        "undetermined": "Undetermined",
    }
    return labels.get(status, "Not analyzed")
