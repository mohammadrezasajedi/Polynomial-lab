from math import comb
import re

import sympy as sp

from sympy.parsing.sympy_parser import (
    parse_expr,
    standard_transformations,
    implicit_multiplication_application,
    convert_xor,
)


TRANSFORMATIONS = standard_transformations + (
    convert_xor,
    implicit_multiplication_application,
)

MAX_EXPRESSION_LENGTH = 500
MAX_VARIABLE_COUNT = 8
MAX_EXPONENT = 100
MAX_OPERATION_COUNT = 500
MAX_ESTIMATED_TERMS = 2000

_ALLOWED_SOURCE = re.compile(r"^[A-Za-z0-9+\-*/^().\s]+$")
_LETTER_RUN = re.compile(r"[A-Za-z]+")
_SINGLE_VARIABLE = re.compile(r"^[A-Za-z]$")
# Keep common compact notation such as xy, yz, and xyzw. Other adjacent
# letters must use an explicit multiplication sign, which prevents ordinary
# words and names from silently becoming products of variables.
_COMMON_IMPLICIT_VARIABLES = frozenset("xyzw")
_SAFE_GLOBALS = {
    "__builtins__": {},
    "Symbol": sp.Symbol,
    "Integer": sp.Integer,
    "Rational": sp.Rational,
    "Float": sp.Float,
    "Add": sp.Add,
    "Mul": sp.Mul,
    "Pow": sp.Pow,
}


def parse_polynomial(expression: str) -> tuple[sp.Expr, list[sp.Symbol]]:
    """
    Parse a mathematical expression entered by the user.

    This function is responsible only for parsing and normalization.
    It does NOT determine whether the expression is a polynomial.

    Returns:
        tuple:
            - parsed SymPy expression
            - list of variables
    """

    if not isinstance(expression, str):
        raise ValueError("Input must be a string.")

    expression = expression.strip()

    if not expression:
        raise ValueError("Expression cannot be empty.")

    expression = _normalize_expression(expression)
    variable_names = _validate_source(expression)

    try:
        expr = parse_expr(
            expression,
            transformations=TRANSFORMATIONS,
            local_dict={name: sp.Symbol(name) for name in variable_names},
            global_dict=_SAFE_GLOBALS,
            evaluate=False,
        )
    except Exception as exc:
        raise ValueError("Enter a valid polynomial expression.") from exc

    if not isinstance(expr, sp.Expr):
        raise ValueError("Enter a valid polynomial expression.")

    _validate_parsed_complexity(expr)
    expr = expr.doit()

    variables = sorted(
        expr.free_symbols,
        key=lambda symbol: symbol.name
    )

    return expr, variables


def validate_variable_name(value: object, purpose: str) -> str:
    """Validate a user-selected polynomial variable."""
    if not isinstance(value, str):
        raise ValueError(f"Enter a valid {purpose} variable such as x or y.")
    value = value.strip()
    if not _SINGLE_VARIABLE.fullmatch(value):
        raise ValueError(
            f"Enter a valid {purpose} variable using one letter, such as x or y."
        )
    return value


def _validate_source(expression: str) -> tuple[str, ...]:
    if len(expression) > MAX_EXPRESSION_LENGTH:
        raise ValueError(
            f"The expression is too long. Use at most {MAX_EXPRESSION_LENGTH} characters."
        )
    if not _ALLOWED_SOURCE.fullmatch(expression):
        raise ValueError(
            "Use only numbers, single-letter variables, parentheses, and +, -, *, /, or ^."
        )
    if "//" in expression:
        raise ValueError("Floor division is not supported in polynomial expressions.")

    variables: set[str] = set()
    for match in _LETTER_RUN.finditer(expression):
        run = match.group()
        if len(run) > 1 and (
            len(run) > 4
            or any(letter.lower() not in _COMMON_IMPLICIT_VARIABLES for letter in run)
        ):
            raise ValueError(
                "The expression is not a polynomial input. Use single-letter variables; "
                "write multiplication explicitly when needed."
            )
        variables.update(run)

    if len(variables) > MAX_VARIABLE_COUNT:
        raise ValueError(
            f"Use at most {MAX_VARIABLE_COUNT} different variables in one expression."
        )
    return tuple(sorted(variables))


def _validate_parsed_complexity(expr: sp.Expr) -> None:
    if int(sp.count_ops(expr, visual=False)) > MAX_OPERATION_COUNT:
        raise ValueError("The expression is too complex to analyze safely.")

    for power in expr.atoms(sp.Pow):
        exponent = power.exp
        if exponent.has(sp.Pow):
            raise ValueError("Nested powers are not supported.")
        evaluated_exponent = exponent.doit()
        if power.base.free_symbols and (
            evaluated_exponent.is_integer is not True
            or evaluated_exponent.is_nonnegative is not True
        ):
            raise ValueError("Polynomial powers must be nonnegative integers.")
        if evaluated_exponent.is_Integer and evaluated_exponent > MAX_EXPONENT:
            raise ValueError(f"Powers greater than {MAX_EXPONENT} are not supported.")

    if _estimated_expanded_terms(expr) > MAX_ESTIMATED_TERMS:
        raise ValueError("The expanded polynomial would contain too many terms.")


def _estimated_expanded_terms(expr: sp.Expr) -> int:
    """Return a conservative, capped estimate before Poly expands the input."""
    cap = MAX_ESTIMATED_TERMS + 1
    if expr.is_Atom:
        return 1
    if isinstance(expr, sp.Add):
        return min(cap, sum(_estimated_expanded_terms(arg) for arg in expr.args))
    if isinstance(expr, sp.Mul):
        result = 1
        for arg in expr.args:
            result = min(cap, result * _estimated_expanded_terms(arg))
        return result
    if isinstance(expr, sp.Pow) and expr.exp.is_Integer and expr.exp.is_nonnegative:
        exponent = int(expr.exp)
        base_terms = _estimated_expanded_terms(expr.base)
        if base_terms <= 1 or exponent == 0:
            return 1
        return min(cap, comb(base_terms + exponent - 1, exponent))
    return 1


def _normalize_expression(expression: str) -> str:
    """
    Normalize common mathematical notation.
    """

    # Multiplication symbols
    expression = expression.replace("×", "*")
    expression = expression.replace("·", "*")

    # Minus sign
    expression = expression.replace("−", "-")

    # ± is not supported
    if "±" in expression:
        raise ValueError("The ± symbol is not supported.")

    # Unicode superscripts
    superscripts = {
        "⁰": "0",
        "¹": "1",
        "²": "2",
        "³": "3",
        "⁴": "4",
        "⁵": "5",
        "⁶": "6",
        "⁷": "7",
        "⁸": "8",
        "⁹": "9",
    }

    result = []
    i = 0

    while i < len(expression):
        char = expression[i]

        if char in superscripts:
            power = superscripts[char]
            j = i + 1

            while (
                j < len(expression)
                and expression[j] in superscripts
            ):
                power += superscripts[expression[j]]
                j += 1

            result.append("^" + power)
            i = j

        else:
            result.append(char)
            i += 1

    return "".join(result)
