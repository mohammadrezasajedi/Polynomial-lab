import pytest
import sympy as sp

from app.core.parser import parse_polynomial


x, y, z = sp.symbols("x y z")


def test_power_with_caret():
    expr, variables = parse_polynomial("x^2 + y^2")

    assert expr == x**2 + y**2
    assert variables == [x, y]


def test_power_with_double_star():
    expr, variables = parse_polynomial("x**2 + y**2")

    assert expr == x**2 + y**2
    assert variables == [x, y]


def test_implicit_xy():
    expr, variables = parse_polynomial("xy")

    assert expr == x * y
    assert variables == [x, y]


def test_implicit_multiplication_with_coefficient():
    expr, variables = parse_polynomial("2xy")

    assert expr == 2 * x * y
    assert variables == [x, y]


def test_multiple_variables():
    expr, variables = parse_polynomial("3x^2yz + 2xy^2")

    assert expr == 3*x**2*y*z + 2*x*y**2
    assert variables == [x, y, z]


def test_parentheses():
    expr, variables = parse_polynomial("(x+y)^2")

    assert expr == (x + y)**2
    assert variables == [x, y]


def test_spaces():
    expr, variables = parse_polynomial("2x^2 + 3xy - y^2")

    assert expr == 2*x**2 + 3*x*y - y**2
    assert variables == [x, y]


def test_unicode_multiplication():
    expr, variables = parse_polynomial("2×x² + 3·xy")

    assert expr == 2*x**2 + 3*x*y
    assert variables == [x, y]


def test_unicode_superscript():
    expr, variables = parse_polynomial("x² + 2xy + y²")

    assert expr == x**2 + 2*x*y + y**2
    assert variables == [x, y]


def test_negative_terms():
    expr, variables = parse_polynomial("-2x^3 + 4xy - 7")

    assert expr == -2*x**3 + 4*x*y - 7
    assert variables == [x, y]


def test_constant_expression():
    expr, variables = parse_polynomial("5")

    assert expr == 5
    assert variables == []


def test_empty_input():
    with pytest.raises(ValueError):
        parse_polynomial("")


def test_whitespace_input():
    with pytest.raises(ValueError):
        parse_polynomial("   ")


def test_invalid_syntax():
    with pytest.raises(ValueError):
        parse_polynomial("x^^2")


@pytest.mark.parametrize(
    "expression",
    [
        "Mohammadreza",
        "hello",
        "sin(x)",
        "sqrt(x)",
        "x; y",
        "x, y",
        "x = 2",
        "x @ y",
        "x[0]",
        "{x: 1}",
        "'x'",
        "💥",
        "__import__('os')",
    ],
)
def test_rejects_words_functions_code_and_unrelated_symbols(expression):
    with pytest.raises(ValueError):
        parse_polynomial(expression)


def test_single_letter_variables_remain_supported():
    m, n = sp.symbols("m n")
    expr, variables = parse_polynomial("m^2+n")
    assert expr == m**2 + n
    assert variables == [m, n]


def test_rejects_overlong_input():
    with pytest.raises(ValueError, match="too long"):
        parse_polynomial("x+" * 300 + "1")


def test_rejects_too_many_variables():
    with pytest.raises(ValueError, match="at most 8"):
        parse_polynomial("a+b+c+d+e+f+g+h+i")


def test_rejects_excessive_power():
    with pytest.raises(ValueError, match="Powers greater"):
        parse_polynomial("x^101")


def test_rejects_nested_numeric_power_before_evaluation():
    with pytest.raises(ValueError, match="Nested powers"):
        parse_polynomial("9^9^9")


def test_rejects_expression_with_excessive_expansion():
    with pytest.raises(ValueError, match="too many terms"):
        parse_polynomial("(a+b+c+t+u+v+w+x)^20")
