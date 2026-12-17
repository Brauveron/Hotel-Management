"""
utils/exceptions.py
===================
Custom exception hierarchy for the Savannah Lodge Hotel Management System.

WHY CUSTOM EXCEPTIONS?
    Every business rule that can be broken (double-booking a room, ordering
    food that is out of stock, a waiter trying to change room prices, ...)
    raises its own exception type. The user interface catches them and shows
    a friendly message instead of crashing.

    All of them inherit from HotelSystemError, so the menu loop in main.py
    can catch *every* domain error with a single `except HotelSystemError`.
    This is itself an example of inheritance and polymorphism.
"""


# =============================================================================
# SECTION 1: BASE EXCEPTION
# =============================================================================
class HotelSystemError(Exception):
    """Parent class of every error raised by the hotel system."""


# =============================================================================
# SECTION 2: SECURITY / LOGIN ERRORS
# =============================================================================
class AuthenticationError(HotelSystemError):
    """Raised when a username or password is wrong."""


class PermissionDeniedError(HotelSystemError):
    """Raised when a logged-in user tries an action their role does not allow."""


# =============================================================================
# SECTION 3: INPUT / DATA ERRORS
# =============================================================================
class ValidationError(HotelSystemError):
    """Raised when a value breaks a rule (empty name, negative price, ...)."""


class NotFoundError(HotelSystemError):
    """Raised when a room, guest, vehicle or menu item id does not exist."""


# =============================================================================
# SECTION 4: BOOKING / CAPACITY ERRORS
# =============================================================================
class SpaceUnavailableError(HotelSystemError):
    """Raised when a room or conference hall is already occupied."""


class CapacityExceededError(HotelSystemError):
    """Raised when too many people are booked into a space, table or vehicle."""


class VehicleUnavailableError(HotelSystemError):
    """Raised when a vehicle is already out on another trip."""


# =============================================================================
# SECTION 5: KITCHEN / STOCK ERRORS
# =============================================================================
class InsufficientStockError(HotelSystemError):
    """Raised when the kitchen does not have enough ingredients for an order."""


class DuplicateMealError(HotelSystemError):
    """Raised when a resident tries to collect the same buffet meal twice in a day."""
