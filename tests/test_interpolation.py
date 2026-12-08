import pytest
import sympy as sp

from app.analysis.interpolation import interpolate_points


def test_builds_exact_interpolating_polynomial():
    result = interpolate_points(
        [{"x": "0", "y": "1"}, {"x": "1", "y": "2"}, {"x": "2", "y": "5"}],
        "x",
    )
    x = sp.Symbol("x")
    assert result.expanded == x**2 + 1
    assert result.steps
    assert [result.expanded.subs(x, value) for value in (0, 1, 2)] == [1, 2, 5]


def test_supports_rational_coordinates_and_custom_variable():
    result = interpolate_points(
        '[{"x":"0","y":"1/2"},{"x":"2","y":"5/2"}]',
        "t",
    )
    t = sp.Symbol("t")
    assert result.expanded == t + sp.Rational(1, 2)


@pytest.mark.parametrize(
    ("points", "variable", "message"),
    [
        ([{"x": "0", "y": "1"}], "x", "at least two"),
        ([{"x": "0", "y": "1"}, {"x": "0", "y": "2"}], "x", "different x-coordinate"),
        ([{"x": "a", "y": "1"}, {"x": "2", "y": "2"}], "x", "real number"),
        ([{"x": "0", "y": "1"}, {"x": "2", "y": "2"}], "bad variable", "valid interpolation variable"),
        ([{"x": "0;1", "y": "1"}, {"x": "2", "y": "2"}], "x", "real number"),
        ([{"x": "0", "y": "hello"}, {"x": "2", "y": "2"}], "x", "real number"),
        ([{"x": "0", "y": "1"}, {"x": "2", "y": "2"}], "xx", "valid interpolation variable"),
    ],
)
def test_rejects_invalid_interpolation(points, variable, message):
    with pytest.raises(ValueError, match=message):
        interpolate_points(points, variable)


def test_rejects_excessive_number_of_points():
    points = [{"x": str(index), "y": str(index)} for index in range(101)]
    with pytest.raises(ValueError, match="no more than 100"):
        interpolate_points(points, "x")
