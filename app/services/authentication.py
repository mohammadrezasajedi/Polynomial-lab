"""Validation rules for account registration and sign-in."""

import re

from app.storage.users import User, UserRepository

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,32}$")


def register_user(
    repository: UserRepository,
    username: str,
    password: str,
    confirmation: str,
) -> User:
    username = username.strip()
    if not USERNAME_PATTERN.fullmatch(username):
        raise ValueError("Username must be 3–32 characters using letters, numbers, or underscores.")
    if not 8 <= len(password) <= 128:
        raise ValueError("Password must be between 8 and 128 characters.")
    if password != confirmation:
        raise ValueError("Passwords do not match.")
    return repository.create(username, password)


def authenticate_user(repository: UserRepository, username: str, password: str) -> User:
    user = repository.authenticate(username.strip(), password)
    if user is None:
        raise ValueError("Invalid username or password.")
    return user
