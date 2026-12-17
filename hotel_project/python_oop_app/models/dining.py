"""
models/dining.py
================
How guests eat: BUFFET for resident (sleep-in) guests in the Dining Hall,
and A LA CARTE orders for anyone in the Restaurant. Also the dining tables.

    MealService (abstract)               DiningTable (abstract)
      |-- BuffetMeal                       |-- ResidentTable  (Dining Hall)
      |-- ALaCarteOrder                    |-- DayGuestTable  (Restaurant)

OOP CONCEPTS SHOWN IN THIS FILE
    * Polymorphism - Hotel code calls meal.serve(kitchen) and
      meal.calculate_cost() without checking which kind of meal it is.
      - BuffetMeal: checks the meal plan, bulk-deducts stock per head,
        costs 0 if the meal plan includes it.
      - ALaCarteOrder: deducts each dish's exact recipe, costs the menu price.
    * Method overriding - DiningTable.can_seat() is overridden so Dining Hall
      tables accept only residents while Restaurant tables accept anyone.
    * Overloading approaches - ALaCarteOrder(guest, *items) accepts any number
      of (MenuItem, quantity) pairs.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from models.guests import Guest, ResidentGuest
from utils.exceptions import CapacityExceededError, DuplicateMealError, ValidationError
from utils.validators import require_positive_int

BUFFET_PRICE = 1800                            # KES, when NOT included in meal plan
MEAL_WINDOWS = ("Breakfast", "Lunch", "Dinner")


# =============================================================================
# SECTION 1: ABSTRACT MEAL SERVICE
# =============================================================================
class MealService(ABC):
    """Anything the kitchen serves to a guest."""

    def __init__(self, guest: Guest) -> None:
        self._guest = guest                    # aggregation
        self._served = False

    @property
    def guest(self) -> Guest:
        return self._guest

    @abstractmethod
    def calculate_cost(self) -> float:
        """Amount to charge the guest for this meal."""

    @abstractmethod
    def serve(self, kitchen) -> None:
        """Take the needed stock from the kitchen and mark the meal served."""

    @abstractmethod
    def description(self) -> str:
        """Text used as the invoice line."""


# =============================================================================
# SECTION 2: BUFFET (resident guests, Dining Hall)
# =============================================================================
class BuffetMeal(MealService):
    """One resident collecting one buffet meal (breakfast/lunch/dinner)."""

    # Class-level register of (guest_id, date, meal) already served, so a
    # guest cannot collect the same buffet meal twice in one day.
    _served_log: set[tuple[int, date, str]] = set()

    def __init__(self, guest: ResidentGuest, meal_window: str) -> None:
        if not guest.can_use_buffet():         # polymorphic check
            raise ValidationError(f"{guest.role()}s cannot use the residents' buffet.")
        if meal_window not in MEAL_WINDOWS:
            raise ValidationError(f"Meal must be one of {', '.join(MEAL_WINDOWS)}.")
        super().__init__(guest)
        self._meal_window = meal_window

    def calculate_cost(self) -> float:
        return 0.0 if self._guest.meal_included(self._meal_window) else float(BUFFET_PRICE)

    def serve(self, kitchen) -> None:
        key = (self._guest.guest_id, date.today(), self._meal_window)
        if key in BuffetMeal._served_log:
            raise DuplicateMealError(f"{self._guest.name} already had {self._meal_window} today.")
        kitchen.prepare_buffet(1)              # one head's bulk portion
        BuffetMeal._served_log.add(key)
        self._served = True

    def description(self) -> str:
        note = "included in meal plan" if self.calculate_cost() == 0 else "buffet surcharge"
        return f"Buffet {self._meal_window} ({note})"


# =============================================================================
# SECTION 3: A LA CARTE ORDER (anyone, Restaurant)
# =============================================================================
class ALaCarteOrder(MealService):
    """Specific dishes ordered from the menu."""

    def __init__(self, guest: Guest, *items) -> None:
        if not items:
            raise ValidationError("An order needs at least one dish.")
        super().__init__(guest)
        # items arrive as (MenuItem, quantity) pairs - any number of them.
        self._items = [(dish, require_positive_int(qty, "Quantity")) for dish, qty in items]

    @property
    def items(self):
        return list(self._items)

    def calculate_cost(self) -> float:
        return round(sum(dish.price * qty for dish, qty in self._items), 2)

    def serve(self, kitchen) -> None:
        kitchen.prepare_order(self._items)     # atomic deduction of recipes
        self._served = True

    def description(self) -> str:
        dishes = ", ".join(f"{qty}x {dish.name}" for dish, qty in self._items)
        return f"Restaurant: {dishes}"


# =============================================================================
# SECTION 4: DINING TABLES
# =============================================================================
class DiningTable(ABC):
    """A table that can be reserved."""

    def __init__(self, table_no: str, seats: int) -> None:
        self._table_no = table_no.upper()
        self._seats = require_positive_int(seats, "Seats")
        self._reservations: list[str] = []     # time slots already booked

    @property
    def table_no(self) -> str:
        return self._table_no

    @property
    def seats(self) -> int:
        return self._seats

    @abstractmethod
    def can_seat(self, guest: Guest) -> bool:
        """Does this table's area accept this type of guest?"""

    @abstractmethod
    def area(self) -> str:
        """'Dining Hall' or 'Restaurant'."""

    def reserve(self, guest: Guest, party_size: int, time_slot: str) -> None:
        """Book the table, checking guest type, size and double-booking."""
        party_size = require_positive_int(party_size, "Party size")
        if not self.can_seat(guest):           # dynamic binding
            raise ValidationError(f"Table {self._table_no} in the {self.area()} is for residents only.")
        if party_size > self._seats:
            raise CapacityExceededError(f"Table {self._table_no} seats {self._seats}, not {party_size}.")
        if time_slot in self._reservations:
            raise ValidationError(f"Table {self._table_no} is already reserved at {time_slot}.")
        self._reservations.append(time_slot)

    def __str__(self) -> str:
        booked = ", ".join(self._reservations) or "none"
        return f"Table {self._table_no:<4} {self.area():<12} {self._seats} seats  reserved: {booked}"


class ResidentTable(DiningTable):
    """Dining Hall table: residents only (buffet service)."""

    def can_seat(self, guest: Guest) -> bool:
        return isinstance(guest, ResidentGuest) and guest.can_use_buffet()

    def area(self) -> str:
        return "Dining Hall"


class DayGuestTable(DiningTable):
    """Restaurant table: open to everyone (a la carte service)."""

    def can_seat(self, guest: Guest) -> bool:
        return True

    def area(self) -> str:
        return "Restaurant"
