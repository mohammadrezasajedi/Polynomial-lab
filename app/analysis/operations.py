"""Common symbolic operations on validated polynomials."""

from dataclasses import dataclass

import sympy as sp


@dataclass(frozen=True)
class PolynomialOperationsResult:
    expanded: sp.Expr
    factored: sp.Expr
    simplified: sp.Expr
    partial_derivatives: tuple[tuple[sp.Symbol, sp.Expr], ...]
    gradient: tuple[sp.Expr, ...]
    hessian: tuple[tuple[sp.Expr, ...], ...]
    total_degree: int | None
    term_count: int


def analyze_polynomial_operations(
    poly: sp.Poly,
    variables: list[sp.Symbol] | tuple[sp.Symbol, ...] | None = None,
) -> PolynomialOperationsResult:
    """Calculate reusable symbolic forms and differential information."""
    if not isinstance(poly, sp.Poly):
        raise TypeError("Expected a SymPy Poly object.")

    selected_variables = tuple(poly.gens if variables is None else variables)
    if any(not isinstance(variable, sp.Symbol) for variable in selected_variables):
        raise TypeError("Variables must be SymPy Symbol objects.")

    expression = poly.as_expr()
    derivatives = tuple(
        (variable, sp.diff(expression, variable))
        for variable in selected_variables
    )
    gradient = tuple(derivative for _, derivative in derivatives)
    hessian_matrix = sp.hessian(expression, selected_variables) if selected_variables else sp.zeros(0)
    hessian = tuple(
        tuple(hessian_matrix[row, column] for column in range(len(selected_variables)))
        for row in range(len(selected_variables))
    )

    return PolynomialOperationsResult(
        expanded=sp.expand(expression),
        factored=sp.factor(expression),
        simplified=sp.simplify(expression),
        partial_derivatives=derivatives,
        gradient=gradient,
        hessian=hessian,
        total_degree=None if poly.is_zero else int(poly.total_degree()),
        term_count=len(poly.terms()),
    )
