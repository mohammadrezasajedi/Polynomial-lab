"""SQLite persistence for account-scoped interpolation results."""

from pathlib import Path
import json
import sqlite3

from app.analysis.interpolation import InterpolationResult


class InterpolationRepository:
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
                CREATE TABLE IF NOT EXISTS interpolations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    points_json TEXT NOT NULL,
                    variable TEXT NOT NULL,
                    polynomial TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_interpolations_user_id_id ON interpolations(user_id, id DESC)"
            )

    def save(self, result: InterpolationResult, user_id: int) -> int:
        points = [{"x": str(x), "y": str(y)} for x, y in result.points]
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO interpolations (user_id, points_json, variable, polynomial)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, json.dumps(points), result.variable, str(result.expanded)),
            )
            return int(cursor.lastrowid)

    def list_recent(self, user_id: int, limit: int = 50) -> list[dict[str, object]]:
        if not isinstance(limit, int) or not 1 <= limit <= 200:
            raise ValueError("limit must be an integer between 1 and 200.")
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM interpolations WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_for_user(self, interpolation_id: int, user_id: int) -> dict[str, object] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM interpolations WHERE id = ? AND user_id = ?",
                (interpolation_id, user_id),
            ).fetchone()
        return dict(row) if row else None
