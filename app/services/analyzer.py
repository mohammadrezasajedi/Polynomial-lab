"""High-level orchestration for a complete polynomial analysis."""

from dataclasses import dataclass

import sympy as sp

from app.analysis.advanced import (
    ExtremaResult,
    PlotResult,
    RootsResult,
    analyze_extrema,
    analyze_roots,
    build_plot,
)
from app.analysis.operations import PolynomialOperationsResult, analyze_polynomial_operations
from app.analysis.positivity import NonnegativityResult, check_nonnegativity
from app.core.homogeneity import check_homogeneity
from app.core.parser import parse_polynomial
from app.core.validator import validate_polynomial


@dataclass(frozen=True)
class AnalysisOutcome:
    input_expression: str
    normalized_expression: str
    variables: tuple[str, ...]
    is_homogeneous: bool
    degree: int | None
    operations: PolynomialOperationsResult
    nonnegativity: NonnegativityResult | None
    roots: RootsResult
    extrema: ExtremaResult
    plot: PlotResult


def analyze_expression(expression: str, *, solver_timeout_seconds: int = 15) -> AnalysisOutcome:
    """Run parsing, validation, homogeneity, and optional nonnegativity analysis."""
    expr, variables = parse_polynomial(expression)
    poly = validate_polynomial(expr, variables)
    homogeneity = check_homogeneity(poly)
    operations = analyze_polynomial_operations(poly, variables)
    roots = analyze_roots(poly, variables)
    extrema = analyze_extrema(poly, variables)
    important_x = [item.value for item in roots.roots if item.is_real]
    important_x.extend(item.x for item in extrema.local_points)
    plot = build_plot(poly, variables, important_x)

    nonnegativity = None
    if homogeneity.is_homogeneous:
        nonnegativity = check_nonnegativity(
            poly,
            solver_timeout_seconds=solver_timeout_seconds,
        )

    return AnalysisOutcome(
        input_expression=expression.strip(),
        normalized_expression=str(sp.expand(poly.as_expr())),
        variables=tuple(str(variable) for variable in variables),
        is_homogeneous=homogeneity.is_homogeneous,
        degree=homogeneity.degree,
        operations=operations,
        nonnegativity=nonnegativity,
        roots=roots,
        extrema=extrema,
        plot=plot,
    )
