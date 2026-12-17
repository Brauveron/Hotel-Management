"""
models/person.py
================
The `Person` abstract base class: the root of two inheritance trees.

            Person (abstract)
           /                \\
     Guest (abstract)      User (abstract)
     /     |      \\          |
Resident  Day  Corporate   StaffUser
 Guest   Guest   Group        |
                           ManagerUser

Both guests and hotel staff are people with a name and a phone number, so
that shared data and behaviour is written ONCE here and inherited by every
subclass (code reuse through inheritance).

OOP CONCEPTS SHOWN IN THIS FILE
    * Abstraction    - Person cannot be created directly (it is an ABC).
    * Encapsulation  - _name and _phone are protected; they are read through
                       @property getters and changed only through validated
                       setters.
    * Constructors   - __init__ validates data before the object exists.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from utils.validators import require_phone, require_text


# =============================================================================
# SECTION 1: ABSTRACT BASE CLASS
# =============================================================================
class Person(ABC):
    """Common parent of every human in the system (guests and users)."""

    # -------------------------------------------------------------------------
    # 1.1 Constructor
    # -------------------------------------------------------------------------
    def __init__(self, name: str, phone: str) -> None:
        # Values go through the property setters below, so validation runs
        # even during construction.
        self.name = name
        self.phone = phone

    # -------------------------------------------------------------------------
    # 1.2 Encapsulated attributes (getter + validated setter)
    # -------------------------------------------------------------------------
    @property
    def name(self) -> str:
        """The person's full name (read-only from outside except via setter)."""
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        self._name = require_text(value, "Name")

    @property
    def phone(self) -> str:
        """The person's phone number, always stored in a validated format."""
        return self._phone

    @phone.setter
    def phone(self, value: str) -> None:
        self._phone = require_phone(value)

    # -------------------------------------------------------------------------
    # 1.3 Abstract method: every subclass MUST describe its role
    # -------------------------------------------------------------------------
    @abstractmethod
    def role(self) -> str:
        """Return a short label such as 'Resident Guest' or 'Manager'."""

    # -------------------------------------------------------------------------
    # 1.4 Special (dunder) methods for printing
    # -------------------------------------------------------------------------
    def __str__(self) -> str:
        # role() is resolved at run time -> dynamic binding: a ResidentGuest
        # prints "Resident Guest", a ManagerUser prints "Manager", etc.
        return f"{self.name} ({self.role()})"

    def __repr__(self) -> str:
        return f"{type(self).__name__}(name={self.name!r}, phone={self.phone!r})"
