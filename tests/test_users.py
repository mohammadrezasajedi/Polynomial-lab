import sqlite3

import pytest

from app.services.authentication import authenticate_user, register_user
from app.storage.users import UserRepository, UsernameAlreadyExists


def test_password_is_hashed_and_account_can_authenticate(tmp_path):
    database = tmp_path / "users.db"
    repository = UserRepository(database)
    user = repository.create("ada", "correct-horse")

    with sqlite3.connect(database) as connection:
        stored = connection.execute(
            "SELECT password_hash FROM users WHERE id = ?", (user.id,)
        ).fetchone()[0]

    assert stored != "correct-horse"
    assert stored.startswith("scrypt:")
    assert repository.authenticate("ada", "correct-horse") == user
    assert repository.authenticate("ada", "wrong-password") is None


def test_username_is_unique_without_case_sensitivity(tmp_path):
    repository = UserRepository(tmp_path / "users.db")
    repository.create("Ada", "correct-horse")
    with pytest.raises(UsernameAlreadyExists):
        repository.create("ada", "another-pass")


@pytest.mark.parametrize(
    ("username", "password", "confirmation", "message"),
    [
        ("ab", "correct-horse", "correct-horse", "Username"),
        ("bad name", "correct-horse", "correct-horse", "Username"),
        ("valid_name", "short", "short", "Password"),
        ("valid_name", "correct-horse", "different-pass", "do not match"),
    ],
)
def test_registration_validates_credentials(
    tmp_path, username, password, confirmation, message
):
    repository = UserRepository(tmp_path / "users.db")
    with pytest.raises(ValueError, match=message):
        register_user(repository, username, password, confirmation)


def test_authentication_uses_one_generic_error(tmp_path):
    repository = UserRepository(tmp_path / "users.db")
    repository.create("ada", "correct-horse")
    for username, password in [("missing", "correct-horse"), ("ada", "wrong-pass")]:
        with pytest.raises(ValueError, match="Invalid username or password"):
            authenticate_user(repository, username, password)
