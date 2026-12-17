"""
models/spaces.py
================
Everything that can be reserved by time: bedrooms and conference halls.

    ReservableSpace (abstract)
      |-- AccommodationRoom (abstract)  billed per NIGHT
      |       |-- StandardRoom
      |       |-- DeluxeRoom
      |       |-- Suite
      |-- ConferenceRoom                billed per HOUR

OOP CONCEPTS SHOWN IN THIS FILE
    * Abstraction    - ReservableSpace defines WHAT every space can do
                       (calculate_cost, amenities) but not HOW.
    * Polymorphism / dynamic binding - the billing code calls
                       space.calculate_cost(units) on any space and Python
                       picks the right formula at run time. No if/elif on type.
    * Method overriding - each subclass overrides calculate_cost() and
                       amenities() with its own rules.
    * Encapsulation  - base_rate has a validated setter; occupancy can only be
                       changed through occupy()/release(), never directly.
    * Overloading approaches - ConferenceRoom.calculate_cost(hours, *equipment)
                       accepts any number of equipment names.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from utils.exceptions import SpaceUnavailableError, ValidationError
from utils.validators import require_positive, require_positive_int, require_text


# =============================================================================
# SECTION 1: ABSTRACT RESERVABLE SPACE
# =============================================================================
class ReservableSpace(ABC):
    """Any space that guests can book for a period of time."""

    def __init__(self, space_id: str, name: str, capacity: int, base_rate: float) -> None:
        self._space_id = require_text(space_id, "Space id").upper()
        self._name = require_text(name, "Space name")
        self._capacity = require_positive_int(capacity, "Capacity")
        self.base_rate = base_rate             # uses the validated setter
        self._occupied = False                 # private state, see occupy()

    # ---- Read-only properties ---------------------------------------------
    @property
    def space_id(self) -> str:
        return self._space_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def is_available(self) -> bool:
        return not self._occupied

    # ---- Validated property: managers can change rates, but never to <= 0 ---
    @property
    def base_rate(self) -> float:
        return self._base_rate

    @base_rate.setter
    def base_rate(self, value: float) -> None:
        self._base_rate = round(require_positive(value, "Rate"), 2)

    # ---- Controlled state changes ------------------------------------------
    def occupy(self) -> None:
        """Mark the space as taken. Refuses if it is already taken."""
        if self._occupied:
            raise SpaceUnavailableError(f"{self._name} ({self._space_id}) is already occupied.")
        self._occupied = True

    def release(self) -> None:
        """Mark the space as free again (check-out / end of event)."""
        self._occupied = False

    # ---- Abstract behaviour every subclass must provide ---------------------
    @abstractmethod
    def calculate_cost(self, units: int, *extras: str) -> float:
        """Price for `units` (nights or hours) plus optional extras."""

    @abstractmethod
    def amenities(self) -> list[str]:
        """What the guest gets with this space."""

    @abstractmethod
    def unit_label(self) -> str:
        """'night' or 'hour' - used when printing prices."""

    def __str__(self) -> str:
        status = "Available" if self.is_available else "Occupied"
        return (f"{self._space_id:<7} {type(self).__name__:<15} {self._name:<22} "
                f"cap {self._capacity:<4} KES {self._base_rate:>9,.0f}/{self.unit_label():<5} {status}")

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self._space_id!r}, rate={self._base_rate})"


# =============================================================================
# SECTION 2: BEDROOMS (billed per night)
# =============================================================================
class AccommodationRoom(ReservableSpace, ABC):
    """Intermediate abstract class for every bedroom type."""

    def unit_label(self) -> str:
        return "night"


class StandardRoom(AccommodationRoom):
    """Basic double room: simply rate x nights."""

    def __init__(self, space_id: str, base_rate: float = 6500) -> None:
        super().__init__(space_id, f"Standard Room {space_id}", capacity=2, base_rate=base_rate)

    def calculate_cost(self, units: int, *extras: str) -> float:
        nights = require_positive_int(units, "Nights")
        return round(self.base_rate * nights, 2)

    def amenities(self) -> list[str]:
        return ["Double bed", "Wi-Fi", "Hot shower"]


class DeluxeRoom(AccommodationRoom):
    """Bigger room with a daily amenity fee (minibar restock, bathrobes)."""

    AMENITY_FEE_PER_NIGHT = 1500

    def __init__(self, space_id: str, base_rate: float = 9500) -> None:
        super().__init__(space_id, f"Deluxe Room {space_id}", capacity=3, base_rate=base_rate)

    def calculate_cost(self, units: int, *extras: str) -> float:
        nights = require_positive_int(units, "Nights")
        return round((self.base_rate + self.AMENITY_FEE_PER_NIGHT) * nights, 2)

    def amenities(self) -> list[str]:
        return ["King bed", "Wi-Fi", "Minibar", "Balcony", "Bathrobes"]


class Suite(AccommodationRoom):
    """Luxury suite: 10% service charge, but the 3rd night onwards is 15% off."""

    SERVICE_CHARGE = 0.10
    LONG_STAY_DISCOUNT = 0.15

    def __init__(self, space_id: str, base_rate: float = 18000) -> None:
        super().__init__(space_id, f"Executive Suite {space_id}", capacity=4, base_rate=base_rate)

    def calculate_cost(self, units: int, *extras: str) -> float:
        nights = require_positive_int(units, "Nights")
        full_price_nights = min(nights, 2)
        discounted_nights = nights - full_price_nights
        cost = (self.base_rate * full_price_nights
                + self.base_rate * (1 - self.LONG_STAY_DISCOUNT) * discounted_nights)
        return round(cost * (1 + self.SERVICE_CHARGE), 2)

    def amenities(self) -> list[str]:
        return ["Lounge", "Jacuzzi", "Wi-Fi", "Free airport pickup", "Butler service"]


# =============================================================================
# SECTION 3: CONFERENCE ROOM (billed per hour)
# =============================================================================
class ConferenceRoom(ReservableSpace):
    """Hall for meetings, workshops and corporate events."""

    # Optional equipment and its flat hire fee per booking.
    EQUIPMENT_FEES = {"projector": 3000, "sound system": 4500, "video conferencing": 6000}

    def __init__(self, space_id: str, name: str, capacity: int, hourly_rate: float,
                 layout: str = "Theatre") -> None:
        super().__init__(space_id, name, capacity, hourly_rate)
        self._layout = require_text(layout, "Seating layout")

    @property
    def layout(self) -> str:
        return self._layout

    def unit_label(self) -> str:
        return "hour"

    def calculate_cost(self, units: int, *extras: str) -> float:
        """Hours x rate, plus a fee for each piece of equipment requested."""
        hours = require_positive_int(units, "Hours")
        cost = self.base_rate * hours
        for equipment in extras:
            key = equipment.strip().lower()
            if key not in self.EQUIPMENT_FEES:
                raise ValidationError(
                    f"Unknown equipment '{equipment}'. Choose from: {', '.join(self.EQUIPMENT_FEES)}.")
            cost += self.EQUIPMENT_FEES[key]
        return round(cost, 2)

    def amenities(self) -> list[str]:
        return [f"{self._layout} seating", "Wi-Fi", "Whiteboard", "Water & mints"]
