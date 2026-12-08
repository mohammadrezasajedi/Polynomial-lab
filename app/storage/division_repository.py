"""SQLite persistence for account-scoped polynomial divisions."""

from pathlib import Path
import sqlite3

from app.analysis.division import PolynomialDivisionResult


class DivisionRepository:
    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._create_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _create_schema(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS polynomial_divisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    dividend_input TEXT NOT NULL,
                    divisor_input TEXT NOT NULL,
                    variable TEXT NOT NULL,
                    normalized_dividend TEXT NOT NULL,
                    normalized_divisor TEXT NOT NULL,
                    quotient TEXT NOT NULL,
                    remainder TEXT NOT NULL,
                    is_exact INTEGER NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_divisions_user_id_id
                ON polynomial_divisions(user_id, id DESC)
                """
            )

    def save(self, result: PolynomialDivisionResult, user_id: int) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO polynomial_divisions (
                    user_id, dividend_input, divisor_input, variable,
                    normalized_dividend, normalized_divisor, quotient,
                    remainder, is_exact
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    result.dividend_input,
                    result.divisor_input,
                    result.variable,
                    str(result.dividend),
                    str(result.divisor),
                    str(result.quotient),
                    str(result.remainder),
                    int(result.is_exact),
                ),
            )
            return int(cursor.lastrowid)

    def list_recent(self, user_id: int, limit: int = 50) -> list[dict[str, object]]:
        if not isinstance(limit, int) or not 1 <= limit <= 200:
            raise ValueError("limit must be an integer between 1 and 200.")
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM polynomial_divisions
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_for_user(self, division_id: int, user_id: int) -> dict[str, object] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM polynomial_divisions WHERE id = ? AND user_id = ?",
                (division_id, user_id),
            ).fetchone()
        return dict(row) if row else None
