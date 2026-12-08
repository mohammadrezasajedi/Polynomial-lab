"""Exact univariate polynomial division with symbolic coefficient variables."""

from dataclasses import dataclass

import sympy as sp

from app.core.parser import parse_polynomial, validate_variable_name
from app.core.validator import validate_polynomial


@dataclass(frozen=True)
class PolynomialDivisionResult:
    dividend_input: str
    divisor_input: str
    variable: str
    dividend: sp.Expr
    divisor: sp.Expr
    quotient: sp.Expr
    remainder: sp.Expr
    is_exact: bool


def divide_polynomials(
    dividend_expression: str,
    divisor_expression: str,
    variable_name: str,
) -> PolynomialDivisionResult:
    """Divide two validated polynomials with respect to one selected variable."""
    variable_name = validate_variable_name(variable_name, "division")

    dividend_expr, dividend_variables = parse_polynomial(dividend_expression)
    divisor_expr, divisor_variables = parse_polynomial(divisor_expression)
    validate_polynomial(dividend_expr, dividend_variables)
    validate_polynomial(divisor_expr, divisor_variables)

    divisor_expr = sp.expand(divisor_expr)
    if divisor_expr == 0:
        raise ValueError("The divisor polynomial cannot be zero.")

    available = dividend_expr.free_symbols | divisor_expr.free_symbols
    variable = next(
        (symbol for symbol in available if symbol.name == variable_name),
        None,
    )
    if variable is None:
        raise ValueError(
            f"The variable '{variable_name}' does not appear in either polynomial."
        )

    dividend_poly = sp.Poly(sp.expand(dividend_expr), variable, domain="EX")
    divisor_poly = sp.Poly(divisor_expr, variable, domain="EX")
    quotient_poly, remainder_poly = sp.div(dividend_poly, divisor_poly)

    quotient = sp.cancel(quotient_poly.as_expr())
    remainder = sp.cancel(remainder_poly.as_expr())
    if sp.expand(dividend_expr - divisor_expr * quotient - remainder) != 0:
        raise ArithmeticError("Polynomial division identity verification failed.")

    return PolynomialDivisionResult(
        dividend_input=dividend_expression.strip(),
        divisor_input=divisor_expression.strip(),
        variable=variable_name,
        dividend=sp.expand(dividend_expr),
        divisor=divisor_expr,
        quotient=quotient,
        remainder=remainder,
        is_exact=remainder == 0,
    )
