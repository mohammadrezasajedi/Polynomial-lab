from app.analysis.division import divide_polynomials
from app.reports.report_generator import generate_division_report, generate_report
from app.services.analyzer import analyze_expression


def test_report_contains_presentation_labels():
    report = generate_report(analyze_expression("x^2+y^2"))
    assert report["homogeneity_label"] == "Homogeneous"
    assert report["positivity_label"] == "Nonnegative"
    assert report["method_label"] == "Quadratic principal minors"
    assert report["gradient"] == ["2*x", "2*y"]
    assert report["hessian"] == [["2", "0"], ["0", "2"]]
    assert "<msup>" in str(report["expanded_math"])
    assert "**" not in str(report["expanded_math"])
    assert "<mtable>" in str(report["hessian_math"])
    assert "**" not in report["copy_text"]
    assert all("**" not in step for step in report["root_steps"])
    assert all("**" not in step for step in report["extrema_steps"])


def test_report_explains_skipped_nonhomogeneous_analysis():
    report = generate_report(analyze_expression("x^2+y+1"))
    assert report["positivity_status"] is None
    assert report["positivity_label"] == "Skipped"
    assert "only for homogeneous" in report["explanation"]


def test_division_report_contains_math_and_identity():
    report = generate_division_report(divide_polynomials("x^2+1", "x+1", "x"))
    assert report["quotient"] == "x - 1"
    assert report["remainder"] == "2"
    assert report["is_exact"] is False
    assert "<msup>" in str(report["dividend_math"])
    assert "<mo>=</mo>" in str(report["identity_math"])
    assert "**" not in report["copy_text"]
    assert all("**" not in step for step in report["steps"])
