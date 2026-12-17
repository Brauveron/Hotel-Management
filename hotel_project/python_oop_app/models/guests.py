"""
models/guests.py
================
Guest hierarchy: the three kinds of customers Savannah Lodge serves.

    Guest (abstract, inherits Person)
      |-- ResidentGuest   : sleeps at the hotel, has a meal plan, may charge
      |                     food/transport to their room bill.
      |-- DayGuest        : walks in for a meal or excursion, pays immediately.
      |-- CorporateGroup  : an organisation booking a conference hall or a
                            bus for team building, for many attendees.

OOP CONCEPTS SHOWN IN THIS FILE
    * Inheritance + super()  - every subclass calls super().__init__(...).
    * Method overriding      - role(), pays_on_room_bill(), can_use_buffet()
                               are overridden with different behaviour.
    * Class variable         - Guest._next_id auto-numbers every guest
                               created (object lifecycle).
"""

from __future__ import annotations

from abc import abstractmethod

from models.person import Person
from utils.exceptions import ValidationError
from utils.validators import require_positive_int, require_text


# =============================================================================
# SECTION 1: ABSTRACT GUEST
# =============================================================================
class Guest(Person):
    """Any customer of the hotel. Abstract: create one of the subclasses."""

    # Class variable shared by ALL guest objects -> gives each a unique id.
    _next_id: int = 1

    def __init__(self, name: str, phone: str) -> None:
        super().__init__(name, phone)          # let Person validate name/phone
        self._guest_id = Guest._next_id        # assign id at birth of object
        Guest._next_id += 1

    @property
    def guest_id(self) -> int:
        """Unique number given when the object is constructed (read-only)."""
        return self._guest_id

    # ---- Methods every guest type must implement differently ---------------
    @abstractmethod
    def pays_on_room_bill(self) -> bool:
        """True if charges are added to a room invoice instead of paid now."""

    @abstractmethod
    def can_use_buffet(self) -> bool:
        """True if this guest may eat at the Dining Hall buffet."""


# =============================================================================
# SECTION 2: RESIDENT GUEST (sleeps at the hotel)
# =============================================================================
class ResidentGuest(Guest):
    """A guest staying in one of the rooms."""

    # Meal plans and which buffet meals each one already includes.
    MEAL_PLANS: dict[str, tuple[str, ...]] = {
        "Room Only": (),
        "Bed & Breakfast": ("Breakfast",),
        "Half Board": ("Breakfast", "Dinner"),
        "Full Board": ("Breakfast", "Lunch", "Dinner"),
    }

    def __init__(self, name: str, phone: str, id_number: str,
                 meal_plan: str = "Bed & Breakfast") -> None:
        super().__init__(name, phone)
        self._id_number = require_text(id_number, "ID/Passport number")
        self.meal_plan = meal_plan             # validated by the setter below
        self.active_booking = None             # set by RoomBooking (association)

    @property
    def id_number(self) -> str:
        return self._id_number

    @property
    def meal_plan(self) -> str:
        return self._meal_plan

    @meal_plan.setter
    def meal_plan(self, value: str) -> None:
        if value not in self.MEAL_PLANS:
            raise ValidationError(f"Meal plan must be one of: {', '.join(self.MEAL_PLANS)}.")
        self._meal_plan = value

    def meal_included(self, meal_window: str) -> bool:
        """True if the guest's meal plan already pays for this buffet meal."""
        return meal_window in self.MEAL_PLANS[self._meal_plan]

    # ---- Overridden methods -----------------------------------------------
    def role(self) -> str:
        return "Resident Guest"

    def pays_on_room_bill(self) -> bool:
        # Only while they actually have a room booked.
        return self.active_booking is not None

    def can_use_buffet(self) -> bool:
        return self.active_booking is not None


# =============================================================================
# SECTION 3: DAY GUEST (walk-in visitor)
# =============================================================================
class DayGuest(Guest):
    """A visitor who is not staying overnight."""

    def role(self) -> str:
        return "Day Guest"

    def pays_on_room_bill(self) -> bool:
        return False                           # no room -> pays immediately

    def can_use_buffet(self) -> bool:
        return False                           # buffet is for residents only


# =============================================================================
# SECTION 4: CORPORATE GROUP (conferences, team building)
# =============================================================================
class CorporateGroup(Guest):
    """An organisation booking on behalf of many attendees."""

    def __init__(self, organisation: str, contact_person: str, phone: str,
                 attendee_count: int) -> None:
        # The "name" stored in Person is the contact person.
        super().__init__(contact_person, phone)
        self._organisation = require_text(organisation, "Organisation name")
        self._attendee_count = require_positive_int(attendee_count, "Number of attendees")

    @property
    def organisation(self) -> str:
        return self._organisation

    @property
    def attendee_count(self) -> int:
        return self._attendee_count

    def role(self) -> str:
        return f"Corporate Group - {self._organisation}"

    def pays_on_room_bill(self) -> bool:
        return False                           # groups get their own invoice

    def can_use_buffet(self) -> bool:
        return False                           # groups eat via conference catering
