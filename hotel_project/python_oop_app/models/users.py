"""
models/users.py
===============
System users (people who log in): ordinary staff and managers.

    User (abstract, inherits Person)
      |-- StaffUser      : receptionist, waiter, chef, driver ...
            |-- ManagerUser : everything staff can do PLUS rates, restocking,
                              reports.

OOP CONCEPTS SHOWN IN THIS FILE
    * Strong encapsulation - the password hash is stored in `__password_hash`
      (double underscore -> Python "name mangling"), so outside code cannot
      read it as `user.__password_hash`. The only way to use it is the
      verify_password() method.
    * Multi-level inheritance - ManagerUser -> StaffUser -> User -> Person.
    * Method overriding + super() - ManagerUser.permissions() starts from the
      staff permissions (super().permissions()) and adds more.
    * Polymorphism - main.py calls user.menu_options() without knowing if the
      user is staff or a manager; the right menu appears automatically.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from abc import abstractmethod

from models.person import Person
from utils.validators import require_text


# =============================================================================
# SECTION 1: ABSTRACT USER
# =============================================================================
class User(Person):
    """Anyone who can log in. Abstract: create StaffUser or ManagerUser."""

    def __init__(self, username: str, password: str, name: str, phone: str) -> None:
        super().__init__(name, phone)
        self._username = require_text(username, "Username").lower()
        # Salted PBKDF2 hash: the plain password is never stored.
        self.__salt = os.urandom(16)
        self.__password_hash = self.__hash(require_text(password, "Password"))

    # ---- Private helper (name-mangled to _User__hash) -----------------------
    def __hash(self, password: str) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", password.encode(), self.__salt, 100_000)

    @property
    def username(self) -> str:
        return self._username

    def verify_password(self, password: str) -> bool:
        """Compare in constant time so attackers cannot guess by timing."""
        return hmac.compare_digest(self.__hash(password), self.__password_hash)

    # ---- Role-based access control -----------------------------------------
    @abstractmethod
    def permissions(self) -> set[str]:
        """Return the set of permission names this user holds."""

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions()

    @abstractmethod
    def menu_options(self) -> list[tuple[str, str]]:
        """List of (menu label, handler name) shown after login."""


# =============================================================================
# SECTION 2: STAFF USER
# =============================================================================
class StaffUser(User):
    """Front-office, restaurant and transport staff."""

    STAFF_PERMISSIONS = {
        "check_in", "check_out", "place_order", "serve_buffet",
        "reserve_table", "book_conference", "book_trip", "view_reports_basic",
    }

    def __init__(self, username: str, password: str, name: str, phone: str,
                 job_title: str = "Receptionist") -> None:
        super().__init__(username, password, name, phone)
        self._job_title = require_text(job_title, "Job title")

    @property
    def job_title(self) -> str:
        return self._job_title

    def role(self) -> str:
        return self._job_title

    def permissions(self) -> set[str]:
        return set(self.STAFF_PERMISSIONS)     # copy, so callers cannot edit ours

    def menu_options(self) -> list[tuple[str, str]]:
        return [
            ("View & search rooms", "view_rooms"),
            ("Check in a resident guest", "check_in"),
            ("Check out a guest", "check_out"),
            ("Restaurant order (a la carte)", "place_order"),
            ("Serve buffet meal (residents)", "serve_buffet"),
            ("Reserve a dining table", "reserve_table"),
            ("Book a conference hall", "book_conference"),
            ("Book a vehicle trip / excursion", "book_trip"),
            ("Return a vehicle", "return_vehicle"),
            ("View kitchen stock", "view_stock"),
            ("View an invoice", "view_invoice"),
        ]


# =============================================================================
# SECTION 3: MANAGER USER (inherits everything from StaffUser)
# =============================================================================
class ManagerUser(StaffUser):
    """A manager: staff powers + pricing, stock replenishment and reports."""

    MANAGER_EXTRA_PERMISSIONS = {
        "update_rates", "restock", "receive_delivery", "view_reports_full",
    }

    def __init__(self, username: str, password: str, name: str, phone: str) -> None:
        super().__init__(username, password, name, phone, job_title="Manager")

    def role(self) -> str:
        return "Manager"

    def permissions(self) -> set[str]:
        # Reuse the staff permissions and extend them (overriding + super()).
        return super().permissions() | self.MANAGER_EXTRA_PERMISSIONS

    def menu_options(self) -> list[tuple[str, str]]:
        return super().menu_options() + [
            ("[Manager] Change a room / hall rate", "update_rate"),
            ("[Manager] Order stock (supplier or hotel pickup)", "restock"),
            ("[Manager] Receive a stock delivery", "receive_delivery"),
            ("[Manager] Revenue & operations report", "report"),
        ]
