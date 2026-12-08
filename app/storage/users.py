"""SQLite-backed user accounts with securely hashed passwords."""

from dataclasses import dataclass
from pathlib import Path
import sqlite3

from werkzeug.security import check_password_hash, generate_password_hash


@dataclass(frozen=True)
class User:
    id: int
    username: str
    created_at: str


class UsernameAlreadyExists(ValueError):
    """Raised when a username is already registered."""


class UserRepository:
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
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def create(self, username: str, password: str) -> User:
        password_hash = generate_password_hash(password, method="scrypt")
        try:
            with self._connect() as connection:
                cursor = connection.execute(
                    "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                    (username, password_hash),
                )
                user_id = int(cursor.lastrowid)
        except sqlite3.IntegrityError as exc:
            raise UsernameAlreadyExists("That username is already in use.") from exc
        user = self.get(user_id)
        if user is None:  # pragma: no cover - protects against external DB corruption
            raise RuntimeError("The user account could not be loaded after creation.")
        return user

    def get(self, user_id: int) -> User | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT id, username, created_at FROM users WHERE id = ?", (user_id,)
            ).fetchone()
        return self._to_user(row) if row else None

    def authenticate(self, username: str, password: str) -> User | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT id, username, password_hash, created_at FROM users WHERE username = ?",
                (username,),
            ).fetchone()
        if row is None or not check_password_hash(row["password_hash"], password):
            return None
        return self._to_user(row)

    @staticmethod
    def _to_user(row: sqlite3.Row) -> User:
        return User(id=int(row["id"]), username=row["username"], created_at=row["created_at"])
