"""Univariate roots, extrema, explanatory steps, and safe plot samples."""

from dataclasses import dataclass
import math

import sympy as sp


@dataclass(frozen=True)
class RootItem:
    value: sp.Expr
    multiplicity: int
    is_real: bool


@dataclass(frozen=True)
class RootsResult:
    available: bool
    message: str
    roots: tuple[RootItem, ...]
    steps: tuple[str, ...]


@dataclass(frozen=True)
class ExtremumPoint:
    kind: str
    x: sp.Expr
    value: sp.Expr


@dataclass(frozen=True)
class ExtremaResult:
    available: bool
    message: str
    local_points: tuple[ExtremumPoint, ...]
    global_minima: tuple[ExtremumPoint, ...]
    global_maxima: tuple[ExtremumPoint, ...]
    steps: tuple[str, ...]


@dataclass(frozen=True)
class PlotResult:
    available: bool
    message: str
    variable: str | None
    points: tuple[tuple[float, float], ...]


def _univariate_poly(poly: sp.Poly, variables) -> tuple[sp.Poly, sp.Symbol] | None:
    selected = tuple(variables)
    if len(selected) > 1:
        return None
    variable = selected[0] if selected else sp.Symbol("x")
    expression = sp.nsimplify(poly.as_expr())
    return sp.Poly(expression, variable), variable


def analyze_roots(poly: sp.Poly, variables) -> RootsResult:
    selected = _univariate_poly(poly, variables)
    if selected is None:
        return RootsResult(
            False,
            "Root listing is available for univariate polynomials.",
            (),
            ("A multivariable polynomial defines a zero set rather than a finite root list.",),
        )
    univariate, variable = selected
    if univariate.is_zero:
        return RootsResult(
            True,
            "Every real and complex value is a root of the zero polynomial.",
            (),
            (f"Set f({variable}) = 0.", "The equation becomes 0 = 0, so every value is a root."),
        )
    if univariate.degree() == 0:
        return RootsResult(
            True,
            "A nonzero constant polynomial has no roots.",
            (),
            (f"Set f({variable}) = 0.", "A nonzero constant cannot equal zero."),
        )

    exact_roots = univariate.all_roots(radicals=True)
    grouped: list[RootItem] = []
    for root in exact_roots:
        existing = next((item for item in grouped if sp.simplify(item.value - root) == 0), None)
        if existing is None:
            grouped.append(RootItem(root, 1, bool(root.is_real)))
        else:
            index = grouped.index(existing)
            grouped[index] = RootItem(existing.value, existing.multiplicity + 1, existing.is_real)

    factorization = sp.factor(univariate.as_expr())
    steps = (
        f"Set f({variable}) = 0.",
        f"Factor when possible: {sp.sstr(factorization)} = 0.",
        "Solve each factor; repeated factors determine multiplicity.",
        "Collected roots: " + ", ".join(
            f"{sp.sstr(item.value)} (multiplicity {item.multiplicity})" for item in grouped
        ) + ".",
    )
    return RootsResult(
        True,
        f"Found {len(exact_roots)} root(s), counted with multiplicity.",
        tuple(grouped),
        steps,
    )


def _critical_kind(expression: sp.Expr, variable: sp.Symbol, point: sp.Expr) -> str | None:
    degree = sp.Poly(expression, variable).degree()
    for order in range(2, degree + 1):
        value = sp.simplify(sp.diff(expression, variable, order).subs(variable, point))
        if value == 0:
            continue
        if order % 2:
            return None
        numeric = complex(sp.N(value, 18))
        if abs(numeric.imag) > 1e-10:
            return None
        return "local minimum" if numeric.real > 0 else "local maximum"
    return None


def analyze_extrema(poly: sp.Poly, variables) -> ExtremaResult:
    selected = _univariate_poly(poly, variables)
    if selected is None:
        return ExtremaResult(
            False,
            "Min/max analysis is available for univariate polynomials.",
            (),
            (),
            (),
            ("Multivariable extrema require solving a gradient system and checking its domain.",),
        )

    univariate, variable = selected
    expression = univariate.as_expr()
    if univariate.degree() == 0:
        point = ExtremumPoint("constant", sp.Symbol("all real x"), expression)
        return ExtremaResult(
            True,
            "The polynomial is constant; its value is both the global minimum and maximum.",
            (),
            (point,),
            (point,),
            ("The derivative is identically zero.", "The function has the same value for every real input."),
        )

    derivative = sp.diff(expression, variable)
    critical_roots = sp.Poly(derivative, variable).all_roots(radicals=True)
    real_critical: list[sp.Expr] = []
    for root in critical_roots:
        if root.is_real is True and not any(sp.simplify(root - seen) == 0 for seen in real_critical):
            real_critical.append(root)
    local: list[ExtremumPoint] = []
    for point in real_critical:
        kind = _critical_kind(expression, variable, point)
        if kind:
            local.append(ExtremumPoint(kind, point, sp.simplify(expression.subs(variable, point))))

    degree = univariate.degree()
    leading = univariate.LC()
    leading_sign = float(sp.N(leading))
    global_minima: tuple[ExtremumPoint, ...] = ()
    global_maxima: tuple[ExtremumPoint, ...] = ()
    if degree % 2 == 0 and local:
        if leading_sign > 0:
            best = min(float(sp.N(item.value)) for item in local if item.kind == "local minimum")
            global_minima = tuple(
                ExtremumPoint("global minimum", item.x, item.value)
                for item in local
                if item.kind == "local minimum" and abs(float(sp.N(item.value)) - best) < 1e-9
            )
        else:
            best = max(float(sp.N(item.value)) for item in local if item.kind == "local maximum")
            global_maxima = tuple(
                ExtremumPoint("global maximum", item.x, item.value)
                for item in local
                if item.kind == "local maximum" and abs(float(sp.N(item.value)) - best) < 1e-9
            )

    if degree % 2:
        message = "An odd-degree nonconstant polynomial has no global minimum or maximum on the real line."
    elif leading_sign > 0:
        message = "The polynomial has a global minimum and no global maximum on the real line."
    else:
        message = "The polynomial has a global maximum and no global minimum on the real line."

    critical_text = ", ".join(sp.sstr(point) for point in real_critical) or "none"
    classification_text = ", ".join(
        f"{sp.sstr(item.x)} is a {item.kind} with value {sp.sstr(item.value)}"
        for item in local
    ) or "No local minimum or maximum was found."
    steps = (
        f"Differentiate: f'({variable}) = {sp.sstr(derivative)}.",
        f"Solve f'({variable}) = 0. Real critical points: {critical_text}.",
        f"Classify with the first nonzero higher derivative: {classification_text}",
        f"The degree is {degree} and the leading coefficient is {sp.sstr(leading)}; use them to determine end behavior.",
        message,
    )
    return ExtremaResult(
        True,
        message,
        tuple(local),
        global_minima,
        global_maxima,
        steps,
    )


def build_plot(poly: sp.Poly, variables, important_x=()) -> PlotResult:
    selected = _univariate_poly(poly, variables)
    if selected is None:
        return PlotResult(False, "Graphing is available for univariate polynomials.", None, ())
    univariate, variable = selected
    expression = univariate.as_expr()

    numeric_x: list[float] = []
    for value in important_x:
        try:
            candidate = complex(sp.N(value, 16))
            if abs(candidate.imag) < 1e-10 and math.isfinite(candidate.real):
                numeric_x.append(float(candidate.real))
        except (TypeError, ValueError):
            pass
    extent = max([5.0, *(abs(value) + 2 for value in numeric_x)])
    extent = min(extent, 50.0)
    function = sp.lambdify(variable, expression, "math")
    points: list[tuple[float, float]] = []
    for index in range(241):
        x_value = -extent + (2 * extent * index / 240)
        try:
            y_value = float(function(x_value))
        except (ArithmeticError, TypeError, ValueError, OverflowError):
            continue
        if math.isfinite(y_value):
            points.append((round(x_value, 10), y_value))
    return PlotResult(
        bool(points),
        "" if points else "The graph could not be sampled numerically.",
        str(variable),
        tuple(points),
    )
