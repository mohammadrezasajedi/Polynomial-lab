"""Exact polynomial interpolation from an arbitrary list of points."""

from dataclasses import dataclass
import json
import math

import sympy as sp

from app.core.parser import parse_polynomial, validate_variable_name


MAX_POINT_COUNT = 100
MAX_POINTS_PAYLOAD_LENGTH = 20_000


@dataclass(frozen=True)
class InterpolationResult:
    points: tuple[tuple[sp.Expr, sp.Expr], ...]
    variable: str
    polynomial: sp.Expr
    expanded: sp.Expr
    steps: tuple[str, ...]


def _coordinate(value: object, label: str) -> sp.Expr:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError(f"{label} must be a real number.")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{label} must be a finite real number.")
    try:
        parsed, variables = parse_polynomial(str(value))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be a real number.") from exc
    if variables or parsed.is_real is not True or parsed.is_finite is not True:
        raise ValueError(f"{label} must be a finite real number.")
    return parsed


def interpolate_points(points_payload: str | list, variable_name: str = "x") -> InterpolationResult:
    variable_name = validate_variable_name(variable_name, "interpolation")
    if isinstance(points_payload, str):
        if len(points_payload) > MAX_POINTS_PAYLOAD_LENGTH:
            raise ValueError("The point list is too large.")
        try:
            raw_points = json.loads(points_payload)
        except json.JSONDecodeError as exc:
            raise ValueError("The point list is not valid.") from exc
    else:
        raw_points = points_payload
    if not isinstance(raw_points, list) or len(raw_points) < 2:
        raise ValueError("Enter at least two points.")
    if len(raw_points) > MAX_POINT_COUNT:
        raise ValueError(f"Enter no more than {MAX_POINT_COUNT} points.")

    points: list[tuple[sp.Expr, sp.Expr]] = []
    for index, item in enumerate(raw_points, start=1):
        if not isinstance(item, dict) or "x" not in item or "y" not in item:
            raise ValueError(f"Point {index} is incomplete.")
        points.append(
            (_coordinate(item["x"], f"Point {index} x"), _coordinate(item["y"], f"Point {index} y"))
        )
    x_values = [point[0] for point in points]
    if len(set(x_values)) != len(x_values):
        raise ValueError("Every point must have a different x-coordinate.")

    variable = sp.Symbol(variable_name)
    polynomial = sp.interpolate(points, variable)
    expanded = sp.expand(polynomial)
    terms = []
    for index, (x_i, y_i) in enumerate(points):
        factors = [
            f"({variable}-{sp.sstr(x_j)})/({sp.sstr(x_i)}-{sp.sstr(x_j)})"
            for j, (x_j, _) in enumerate(points)
            if j != index
        ]
        terms.append(f"{sp.sstr(y_i)} × " + " × ".join(factors))
    steps = (
        "Use the Lagrange interpolation formula P(x) = Σ yᵢLᵢ(x).",
        *tuple(f"L{index + 1}: {term}" for index, term in enumerate(terms)),
        f"Expand and simplify: P({variable}) = {sp.sstr(expanded)}.",
        "Substitute every supplied x-coordinate to verify its y-value.",
    )
    return InterpolationResult(tuple(points), variable_name, polynomial, expanded, steps)
