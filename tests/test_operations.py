import pytest
import sympy as sp

from app.analysis.operations import analyze_polynomial_operations
from app.core.parser import parse_polynomial
from app.core.validator import validate_polynomial


def operations(expression):
    expr, variables = parse_polynomial(expression)
    poly = validate_polynomial(expr, variables)
    return analyze_polynomial_operations(poly, variables)


def test_expansion_factorization_and_simplification():
    x, y = sp.symbols("x y")
    result = operations("(x+y)^2")
    assert result.expanded == x**2 + 2*x*y + y**2
    assert result.factored == (x + y)**2
    assert sp.expand(result.simplified) == x**2 + 2*x*y + y**2


def test_partial_derivatives_and_gradient():
    x, y = sp.symbols("x y")
    result = operations("x^3 + x*y^2")
    assert result.partial_derivatives == ((x, 3*x**2 + y**2), (y, 2*x*y))
    assert result.gradient == (3*x**2 + y**2, 2*x*y)


def test_hessian_matrix():
    x, y = sp.symbols("x y")
    result = operations("x^3 + x*y^2")
    assert result.hessian == ((6*x, 2*y), (2*y, 2*x))


def test_structure_metadata():
    result = operations("x^4 + 2x^2y^2 + y^4")
    assert result.total_degree == 4
    assert result.term_count == 3


def test_constant_has_no_variable_derivatives():
    result = operations("5")
    assert result.partial_derivatives == ()
    assert result.gradient == ()
    assert result.hessian == ()
    assert result.total_degree == 0


def test_zero_has_no_total_degree():
    assert operations("0").total_degree is None


def test_requires_polynomial_object():
    with pytest.raises(TypeError):
        analyze_polynomial_operations(sp.Symbol("x")**2)


def test_rejects_invalid_variable_objects():
    x = sp.Symbol("x")
    with pytest.raises(TypeError):
        analyze_polynomial_operations(sp.Poly(x**2, x), ["x"])
