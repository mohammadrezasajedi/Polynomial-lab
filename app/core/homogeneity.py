from dataclasses import dataclass

import sympy as sp


@dataclass(frozen=True)
class HomogeneityResult:
    """
    Result of homogeneity analysis.
    """

    is_homogeneous: bool
    degree: int | None


def check_homogeneity(poly: sp.Poly) -> HomogeneityResult:
    """
    Check whether a polynomial is homogeneous.

    A polynomial is homogeneous if all of its non-zero
    monomials have the same total degree.

    Args:
        poly:
            A SymPy Poly object.

    Returns:
        HomogeneityResult containing:
            - whether the polynomial is homogeneous
            - its degree if homogeneous
    """

    # Zero polynomial
    if poly.is_zero:
        return HomogeneityResult(
            is_homogeneous=True,
            degree=None,
        )

    # Get the degree of every monomial
    monomial_degrees = [
        sum(monomial)
        for monomial in poly.monoms()
    ]

    # All monomials must have the same degree
    if len(set(monomial_degrees)) == 1:
        return HomogeneityResult(
            is_homogeneous=True,
            degree=monomial_degrees[0],
        )

    return HomogeneityResult(
        is_homogeneous=False,
        degree=None,
    )