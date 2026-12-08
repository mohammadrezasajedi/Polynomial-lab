import sympy as sp


MAX_POLYNOMIAL_DEGREE = 100
MAX_POLYNOMIAL_TERMS = 2000


def validate_polynomial(
    expr: sp.Expr,
    variables: list[sp.Symbol],
) -> sp.Poly:
    """
    Validate that a SymPy expression is a polynomial.

    Returns:
        SymPy Poly object.

    Raises:
        ValueError:
            if the expression is not a polynomial.
    """

    try:
        if variables:
            poly = sp.Poly(expr, *variables)

        elif expr.is_number:
            poly = sp.Poly(expr, sp.Symbol("_constant"))

        else:
            raise ValueError("The expression is not a polynomial.")

    except (sp.PolynomialError, TypeError, ValueError) as exc:
        raise ValueError(
            "The expression is not a polynomial."
        ) from exc

    if any(
        coefficient.is_real is not True or coefficient.is_finite is not True
        for coefficient in poly.coeffs()
    ):
        raise ValueError("Polynomial coefficients must be finite real numbers.")
    if not poly.is_zero and int(poly.total_degree()) > MAX_POLYNOMIAL_DEGREE:
        raise ValueError(
            f"Polynomial degree cannot exceed {MAX_POLYNOMIAL_DEGREE}."
        )
    if len(poly.terms()) > MAX_POLYNOMIAL_TERMS:
        raise ValueError("The polynomial contains too many terms to analyze safely.")
    return poly
