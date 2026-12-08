import sympy as sp

from app.core.parser import parse_polynomial
from app.core.validator import validate_polynomial
from app.core.homogeneity import check_homogeneity


def analyze(expression: str):
    """
    Parse, validate and analyze an expression.
    """

    expr, variables = parse_polynomial(expression)
    poly = validate_polynomial(expr, variables)

    return check_homogeneity(poly)


def test_homogeneous_quadratic():
    result = analyze("x^2 + 2xy + y^2")

    assert result.is_homogeneous is True
    assert result.degree == 2


def test_homogeneous_cubic():
    result = analyze("x^3 + 3x^2y + 3xy^2 + y^3")

    assert result.is_homogeneous is True
    assert result.degree == 3


def test_homogeneous_multivariable():
    result = analyze("x^2yz + xy^2z + xyz^2")

    assert result.is_homogeneous is True
    assert result.degree == 4


def test_non_homogeneous():
    result = analyze("x^2 + xy + y + 1")

    assert result.is_homogeneous is False
    assert result.degree is None


def test_different_degrees():
    result = analyze("x^3 + x^2 + x")

    assert result.is_homogeneous is False
    assert result.degree is None


def test_single_monomial():
    result = analyze("3x^4y^2")

    assert result.is_homogeneous is True
    assert result.degree == 6


def test_zero_polynomial():
    result = analyze("0")

    assert result.is_homogeneous is True
    assert result.degree is None


def test_constant_polynomial():
    result = analyze("5")

    assert result.is_homogeneous is True
    assert result.degree == 0