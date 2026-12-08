import pytest

from app.analysis.positivity import NonnegativityStatus
from app.services.analyzer import analyze_expression


def test_complete_pipeline_for_homogeneous_polynomial():
    outcome = analyze_expression("x^2 - 2xy + y^2")
    assert outcome.normalized_expression == "x**2 - 2*x*y + y**2"
    assert outcome.variables == ("x", "y")
    assert outcome.is_homogeneous is True
    assert outcome.degree == 2
    assert outcome.operations.gradient
    assert outcome.operations.term_count == 3
    assert outcome.nonnegativity.status is NonnegativityStatus.NONNEGATIVE


def test_nonhomogeneous_polynomial_skips_nonnegativity():
    outcome = analyze_expression("x^2 + y + 1")
    assert outcome.is_homogeneous is False
    assert outcome.degree is None
    assert outcome.nonnegativity is None


@pytest.mark.parametrize("expression", ["", "sin(x)", "1/x"])
def test_invalid_input_is_reported_by_pipeline(expression):
    with pytest.raises(ValueError):
        analyze_expression(expression)
