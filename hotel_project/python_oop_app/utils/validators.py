"""
utils/validators.py
===================
Small reusable validation helpers.

These are used inside class constructors and property setters so that bad
data is rejected at the moment it enters an object (encapsulation: an object
should never be allowed to get into an invalid state).

Putting them here, once, avoids repeating the same `if ... raise` code in
every class (code reusability).
"""

import re

from utils.exceptions import ValidationError


# =============================================================================
# SECTION 1: TEXT VALIDATION
# =============================================================================
def require_text(value: str, field: str) -> str:
    """Return `value` stripped of spaces, or raise if it is empty."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} cannot be empty.")
    return value.strip()


def require_phone(value: str) -> str:
    """Accept Kenyan-style phone numbers: 10 digits (07..., 01...) or +254 format."""
    value = require_text(value, "Phone number").replace(" ", "")
    if not re.fullmatch(r"(\+254|0)\d{9}", value):
        raise ValidationError("Phone number must look like 0712345678 or +254712345678.")
    return value


# =============================================================================
# SECTION 2: NUMBER VALIDATION
# =============================================================================
def require_positive(value: float, field: str) -> float:
    """Return `value` as a float if it is greater than zero, otherwise raise."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field} must be a number.") from None
    if number <= 0:
        raise ValidationError(f"{field} must be greater than zero.")
    return number


def require_non_negative(value: float, field: str) -> float:
    """Return `value` as a float if it is zero or more, otherwise raise."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field} must be a number.") from None
    if number < 0:
        raise ValidationError(f"{field} cannot be negative.")
    return number


def require_positive_int(value: int, field: str) -> int:
    """Return `value` as an int if it is a whole number of at least 1."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field} must be a whole number.") from None
    if number < 1:
        raise ValidationError(f"{field} must be at least 1.")
    return number
