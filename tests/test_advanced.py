import sympy as sp

from app.services.analyzer import analyze_expression


def test_exact_roots_include_multiplicity_and_real_status():
    result = analyze_expression("(x-1)^2*(x+2)").roots
    assert result.available is True
    assert [(item.value, item.multiplicity, item.is_real) for item in result.roots] == [
        (-2, 1, True),
        (1, 2, True),
    ]
    assert result.steps


def test_quartic_extrema_include_two_global_minima():
    result = analyze_expression("x^4-5x^2+4").extrema
    assert len(result.local_points) == 3
    assert len(result.global_minima) == 2
    assert {item.value for item in result.global_minima} == {sp.Rational(-9, 4)}
    assert result.global_maxima == ()


def test_odd_degree_has_no_global_extrema():
    result = analyze_expression("x^3-x").extrema
    assert len(result.local_points) == 2
    assert result.global_minima == ()
    assert result.global_maxima == ()
    assert "no global minimum or maximum" in result.message


def test_flat_critical_point_is_not_duplicated():
    result = analyze_expression("x^4").extrema
    assert [(item.kind, item.x, item.value) for item in result.local_points] == [
        ("local minimum", 0, 0)
    ]


def test_constant_has_no_roots_and_is_both_global_extrema():
    outcome = analyze_expression("5")
    assert outcome.roots.available is True
    assert outcome.roots.roots == ()
    assert "no roots" in outcome.roots.message
    assert outcome.extrema.global_minima[0].value == 5
    assert outcome.extrema.global_maxima[0].value == 5
    assert outcome.plot.available is True


def test_multivariable_roots_extrema_and_graph_report_limit():
    outcome = analyze_expression("x^2+y^2")
    assert outcome.roots.available is False
    assert outcome.extrema.available is False
    assert outcome.plot.available is False


def test_plot_contains_finite_samples():
    plot = analyze_expression("x^3-x").plot
    assert plot.available is True
    assert plot.variable == "x"
    assert len(plot.points) == 241
    assert all(len(point) == 2 for point in plot.points)
