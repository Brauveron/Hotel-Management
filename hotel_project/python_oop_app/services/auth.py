"""
services/auth.py
================
Logging in and out.

OOP CONCEPTS SHOWN IN THIS FILE
    * Abstraction - main.py only calls auth.login(username, password); it
      never touches password hashes.
    * Polymorphism - login() returns a `User`; the caller does not know (or
      care) whether it is a StaffUser or ManagerUser.
    * Object lifecycle - `ShiftSession` is a context manager. Entering the
      `with` block starts the shift (__enter__), leaving it - normally OR
      because of an error - always ends the shift (__exit__). The session
      object's life is clearly bounded.
"""

from __future__ import annotations

from datetime import datetime

from models.users import User
from utils.exceptions import AuthenticationError, ValidationError


# =============================================================================
# SECTION 1: AUTHENTICATION SERVICE
# =============================================================================
class AuthService:
    """Keeps the registered users and checks login attempts."""

    MAX_ATTEMPTS = 3

    def __init__(self) -> None:
        self._users: dict[str, User] = {}
        self._failed_attempts: dict[str, int] = {}

    def register(self, *users: User) -> None:
        """Add any number of users at once (variable-length arguments)."""
        for user in users:
            if user.username in self._users:
                raise ValidationError(f"Username '{user.username}' is already taken.")
            self._users[user.username] = user

    def login(self, username: str, password: str) -> User:
        """Return the matching user or raise AuthenticationError."""
        key = username.strip().lower()
        if self._failed_attempts.get(key, 0) >= self.MAX_ATTEMPTS:
            raise AuthenticationError(f"Account '{key}' is locked after {self.MAX_ATTEMPTS} failed attempts.")
        user = self._users.get(key)
        # Same message for "no such user" and "wrong password" -> attackers
        # cannot discover which usernames exist.
        if user is None or not user.verify_password(password):
            self._failed_attempts[key] = self._failed_attempts.get(key, 0) + 1
            raise AuthenticationError("Invalid username or password.")
        self._failed_attempts.pop(key, None)
        return user


# =============================================================================
# SECTION 2: SHIFT SESSION (context manager = clear object lifecycle)
# =============================================================================
class ShiftSession:
    """`with ShiftSession(user):` - logs the start and end of a work shift."""

    def __init__(self, user: User) -> None:
        self.user = user
        self.started: datetime | None = None
        self.actions = 0                       # how many actions were done

    def __enter__(self) -> "ShiftSession":
        self.started = datetime.now()
        print(f"\n>>> Shift started for {self.user} at {self.started:%H:%M}.")
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        minutes = (datetime.now() - self.started).seconds // 60
        print(f">>> Shift ended for {self.user.name}: {self.actions} action(s) in {minutes} min.")
        return False                           # never hide errors
