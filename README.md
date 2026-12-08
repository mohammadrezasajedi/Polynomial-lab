# Polynomial Lab

Polynomial Lab is a local web application for parsing, validating, transforming, and analyzing polynomial expressions with SymPy.

## Architecture

```text
Web UI (Flask)
  -> app/services/authentication.py
     -> app/storage/users.py (accounts and password hashes)
  -> app/services/analyzer.py
     -> app/core/parser.py
     -> app/core/validator.py
     -> app/core/homogeneity.py
     -> app/analysis/operations.py
     -> app/analysis/advanced.py
     -> app/analysis/division.py
     -> app/analysis/interpolation.py
     -> app/analysis/positivity.py
  -> app/reports/report_generator.py
  -> app/storage/repository.py (account-scoped SQLite history)
  -> app/storage/division_repository.py (account-scoped division history)
  -> app/storage/interpolation_repository.py (account-scoped interpolation history)
```

The UI depends on the application service rather than the individual algorithms. The nonnegativity implementation can therefore be replaced or extended later without redesigning the interface.

## Current features

- input normalization, controlled implicit multiplication, Unicode powers, and strict server-side validation;
- rejection of unrelated characters, ordinary words, unsupported functions, oversized inputs, unsafe powers, and excessive expression complexity without leaving the workspace;
- expanded, factored, and simplified forms;
- variables, term count, total degree, homogeneity, and homogeneous degree;
- all first partial derivatives and the gradient;
- the full Hessian matrix;
- exact polynomial long division with quotient and remainder, using a selected main variable;
- exact univariate roots, real extrema, and automatically scaled graphs;
- exact Lagrange interpolation from an arbitrary number of points;
- detailed expandable calculation steps and formatted result copying;
- dedicated result pages with fixed-size, scrollable answer cards;
- reopenable analysis, division, and interpolation results in private history;
- nonnegativity analysis for homogeneous polynomials using the current proof pipeline;
- account registration, sign-in, sign-out, protected forms, and secure password hashing;
- private SQLite history for each account in the same database as the account records;
- responsive English web interface with explicit invalid-input feedback.

The nonnegativity result is one of `nonnegative`, `not_nonnegative`, or `undetermined`. An undetermined result is never presented as a proof.

For polynomial division, enter a dividend, a nonzero divisor, and the variable to divide by. Other variables are treated as symbolic coefficients. The result includes the quotient, remainder, exact-division status, and the verified identity `dividend = divisor × quotient + remainder`. Successful divisions are stored in the signed-in user's private history.

## Run locally

```bash
cd ~/Desktop/Project
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Open `http://127.0.0.1:5000` in a browser. Z3 is optional for the general multivariate nonnegativity fallback. On macOS it can be installed with `brew install z3`.

The first page lets you create an account or sign in. Usernames contain 3–32 letters, numbers, or underscores, and passwords contain 8–128 characters. Existing history records created before account support remain in the database without an owner and are not shown to any account. Set `POLYNOMIAL_LAB_SECRET_KEY` if you want to provide the Flask session key yourself; otherwise, the app creates a private key in `instance/.secret_key`.

## Run tests

```bash
python -m pytest -q
```

The test suite covers parsing, validation, homogeneity, polynomial operations, nonnegativity, report generation, password security, account validation, per-user SQLite isolation, CSRF protection, and complete Flask request flows.
