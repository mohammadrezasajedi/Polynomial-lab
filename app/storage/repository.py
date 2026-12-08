"""SQLite-backed storage for completed analyses."""

from pathlib import Path
import sqlite3

from app.services.analyzer import AnalysisOutcome


class AnalysisRepository:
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
                CREATE TABLE IF NOT EXISTS analyses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                    input_expression TEXT NOT NULL,
                    normalized_expression TEXT NOT NULL,
                    variables TEXT NOT NULL,
                    is_homogeneous INTEGER NOT NULL,
                    degree INTEGER,
                    positivity_status TEXT,
                    method TEXT,
                    explanation TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(analyses)")
            }
            if "user_id" not in columns:
                connection.execute(
                    "ALTER TABLE analyses ADD COLUMN user_id INTEGER REFERENCES users(id) ON DELETE CASCADE"
                )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_analyses_user_id_id ON analyses(user_id, id DESC)"
            )

    def save(self, outcome: AnalysisOutcome, user_id: int) -> int:
        result = outcome.nonnegativity
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO analyses (
                    user_id, input_expression, normalized_expression, variables,
                    is_homogeneous, degree, positivity_status, method, explanation
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    outcome.input_expression,
                    outcome.normalized_expression,
                    ", ".join(outcome.variables),
                    int(outcome.is_homogeneous),
                    outcome.degree,
                    result.status.value if result else None,
                    result.method if result else None,
                    result.explanation if result else None,
                ),
            )
            return int(cursor.lastrowid)

    def list_recent(self, user_id: int, limit: int = 50) -> list[dict[str, object]]:
        if not isinstance(limit, int) or not 1 <= limit <= 200:
            raise ValueError("limit must be an integer between 1 and 200.")
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM analyses WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_for_user(self, analysis_id: int, user_id: int) -> dict[str, object] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM analyses WHERE id = ? AND user_id = ?",
                (analysis_id, user_id),
            ).fetchone()
        return dict(row) if row else None
