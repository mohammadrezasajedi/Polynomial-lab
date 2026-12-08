import pytest
import sympy as sp

from app.analysis.division import divide_polynomials


def test_exact_univariate_division():
    x = sp.Symbol("x")
    result = divide_polynomials("x^3 - 1", "x - 1", "x")
    assert result.quotient == x**2 + x + 1
    assert result.remainder == 0
    assert result.is_exact is True


def test_division_with_remainder():
    x = sp.Symbol("x")
    result = divide_polynomials("x^2 + 1", "x + 1", "x")
    assert result.quotient == x - 1
    assert result.remainder == 2
    assert result.is_exact is False


def test_multivariable_division_treats_other_variables_as_coefficients():
    x = sp.Symbol("x")
    result = divide_polynomials("x^2 + xy + 1", "x + y", "x")
    assert result.quotient == x
    assert result.remainder == 1
    assert sp.expand(
        result.dividend - result.divisor * result.quotient - result.remainder
    ) == 0


def test_divisor_with_higher_degree_returns_zero_quotient():
    x = sp.Symbol("x")
    result = divide_polynomials("x + 1", "x^2 + 1", "x")
    assert result.quotient == 0
    assert result.remainder == x + 1


def test_nonzero_constant_divisor_is_supported():
    x, y = sp.symbols("x y")
    result = divide_polynomials("x + y", "2", "x")
    assert result.quotient == x / 2 + y / 2
    assert result.remainder == 0


@pytest.mark.parametrize(
    ("dividend", "divisor", "variable", "message"),
    [
        ("x^2", "0", "x", "cannot be zero"),
        ("sin(x)", "x", "x", "not a polynomial"),
        ("x^2", "x", "bad variable", "valid division variable"),
        ("x^2", "x", "y", "does not appear"),
        ("", "x", "x", "cannot be empty"),
        ("x^2; bad", "x", "x", "only numbers"),
        ("x^2", "someone", "x", "not a polynomial input"),
        ("x^2", "x", "xx", "valid division variable"),
    ],
)
def test_invalid_division_input_is_rejected(dividend, divisor, variable, message):
    with pytest.raises(ValueError, match=message):
        divide_polynomials(dividend, divisor, variable)
