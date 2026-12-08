import pytest
import sympy as sp

from app.core.parser import parse_polynomial
from app.core.validator import validate_polynomial


x, y = sp.symbols("x y")


def test_valid_polynomial():
    expr, variables = parse_polynomial("x^2 + 2xy + y^2")

    poly = validate_polynomial(expr, variables)

    assert isinstance(poly, sp.Poly)
    assert poly.as_expr() == x**2 + 2*x*y + y**2


def test_constant_polynomial():
    expr, variables = parse_polynomial("5")

    poly = validate_polynomial(expr, variables)

    assert isinstance(poly, sp.Poly)
    assert poly.as_expr() == 5


def test_non_polynomial_sine():
    with pytest.raises(ValueError):
        validate_polynomial(sp.sin(x), [x])


def test_non_polynomial_fraction():
    with pytest.raises(ValueError):
        validate_polynomial(1 / x, [x])


def test_non_polynomial_sqrt():
    with pytest.raises(ValueError):
        validate_polynomial(sp.sqrt(x), [x])


def test_polynomial_with_multiple_variables():
    expr, variables = parse_polynomial("x^3 + 2x^2y + xy^2")

    poly = validate_polynomial(expr, variables)

    assert poly.as_expr() == x**3 + 2*x**2*y + x*y**2
