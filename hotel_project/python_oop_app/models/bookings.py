"""
models/bookings.py
==================
All the kinds of reservations the hotel takes.

    Booking (abstract)
      |-- RoomBooking        resident guest + bedroom, billed per night
      |-- ConferenceBooking  corporate group + hall, hours, equipment, catering
      |-- TripBooking        guest + vehicle, destination, distance
      |-- TableReservation   guest + dining table at a time slot (free)

OOP CONCEPTS SHOWN IN THIS FILE
    * Polymorphism - total_cost() and summary() are overridden in every
      subclass. The manager's revenue report loops over ALL bookings and
      calls booking.total_cost() - dynamic binding picks the right formula.
    * Composition  - RoomBooking and ConferenceBooking CREATE their own
      Invoice inside __init__. The invoice belongs to that booking.
    * Aggregation  - bookings only REFERENCE the Guest, the space and the
      vehicle. Those objects exist before and after the booking.
    * Object lifecycle - a booking is born "Active", ends "Completed" (or
      "Cancelled"); the class variable _counter numbers every booking ever
      created and PREFIX (a class attribute overridden per subclass) builds
      ids like RB-1, CB-2, TR-3.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from models.billing import Invoice
from models.guests import CorporateGroup, Guest, ResidentGuest
from models.spaces import AccommodationRoom, ConferenceRoom
from models.vehicles import Vehicle
from utils.exceptions import CapacityExceededError, ValidationError
from utils.validators import require_non_negative, require_positive_int, require_text

CATERING_RATE_PER_HEAD = 1200                  # KES: tea breaks + buffet lunch


# =============================================================================
# SECTION 1: ABSTRACT BOOKING
# =============================================================================
class Booking(ABC):
    """Common data and life-cycle for every booking."""

    PREFIX = "BK"                              # overridden by each subclass
    _counter = 0                               # shared by every booking

    def __init__(self, guest: Guest) -> None:
        Booking._counter += 1
        self._booking_id = f"{self.PREFIX}-{Booking._counter}"
        self._guest = guest                    # aggregation
        self._created = datetime.now()
        self._status = "Active"

    # ---- Properties ---------------------------------------------------------
    @property
    def booking_id(self) -> str:
        return self._booking_id

    @property
    def guest(self) -> Guest:
        return self._guest

    @property
    def status(self) -> str:
        return self._status

    @property
    def is_active(self) -> bool:
        return self._status == "Active"

    # ---- Life-cycle ---------------------------------------------------------
    def complete(self) -> None:
        """End the booking normally (check-out, end of event, trip return)."""
        if not self.is_active:
            raise ValidationError(f"{self._booking_id} is already {self._status}.")
        self._release_resources()
        self._status = "Completed"

    def _release_resources(self) -> None:
        """Hook method: subclasses free their room/hall/vehicle here."""

    # ---- Polymorphic interface ----------------------------------------------
    @abstractmethod
    def total_cost(self) -> float:
        """What this booking is worth (before VAT)."""

    @abstractmethod
    def summary(self) -> str:
        """One-line description for lists and reports."""

    def __str__(self) -> str:
        return f"[{self._booking_id}] {self.summary()}  -  {self._status}"


# =============================================================================
# SECTION 2: ROOM BOOKING (accommodation)
# =============================================================================
class RoomBooking(Booking):
    """A resident guest staying in a bedroom for some nights."""

    PREFIX = "RB"

    def __init__(self, guest: ResidentGuest, room: AccommodationRoom, nights: int) -> None:
        if not isinstance(guest, ResidentGuest):
            raise ValidationError("Only resident guests can book a bedroom.")
        if guest.active_booking is not None:
            raise ValidationError(f"{guest.name} already has an active room booking.")
        self._nights = require_positive_int(nights, "Nights")
        room.occupy()                          # raises if taken -> nothing else happens
        super().__init__(guest)
        self._room = room
        # COMPOSITION: the booking creates and owns its invoice.
        self._invoice = Invoice(guest, title="Room Account")
        self._invoice.add_charge(
            f"{room.name} x {self._nights} night(s) [{guest.meal_plan}]",
            room.calculate_cost(self._nights))
        guest.active_booking = self            # guest now "charges to room"

    @property
    def room(self) -> AccommodationRoom:
        return self._room

    @property
    def nights(self) -> int:
        return self._nights

    @property
    def invoice(self) -> Invoice:
        return self._invoice

    def _release_resources(self) -> None:
        self._room.release()
        self._guest.active_booking = None

    def total_cost(self) -> float:
        # Accommodation only. Meals and trips charged to the room are counted
        # by their own records, so the revenue report never counts them twice.
        return self._room.calculate_cost(self._nights)

    def summary(self) -> str:
        return f"Room {self._room.space_id} for {self._guest.name}, {self._nights} night(s)"


# =============================================================================
# SECTION 3: CONFERENCE BOOKING (corporate groups)
# =============================================================================
class ConferenceBooking(Booking):
    """A corporate group hiring a hall, optional equipment and catering."""

    PREFIX = "CB"

    def __init__(self, group: CorporateGroup, hall: ConferenceRoom, hours: int,
                 *equipment: str, catering: bool = True) -> None:
        if not isinstance(group, CorporateGroup):
            raise ValidationError("Conference halls are booked by corporate groups.")
        if group.attendee_count > hall.capacity:
            raise CapacityExceededError(
                f"{hall.name} holds {hall.capacity}; {group.organisation} has {group.attendee_count}.")
        self._hours = require_positive_int(hours, "Hours")
        hall_cost = hall.calculate_cost(self._hours, *equipment)   # validates equipment
        hall.occupy()
        super().__init__(group)
        self._hall = hall
        self._equipment = equipment
        self._invoice = Invoice(group, title="Conference Account")      # composition
        extras = f" + {', '.join(equipment)}" if equipment else ""
        self._invoice.add_charge(f"{hall.name} x {self._hours} hr(s){extras}", hall_cost)
        if catering:
            self._invoice.add_charge(
                f"Catering: {group.attendee_count} pax x KES {CATERING_RATE_PER_HEAD}",
                group.attendee_count * CATERING_RATE_PER_HEAD)

    @property
    def invoice(self) -> Invoice:
        return self._invoice

    def _release_resources(self) -> None:
        self._hall.release()

    def total_cost(self) -> float:
        return self._invoice.subtotal()

    def summary(self) -> str:
        return f"{self._hall.name} for {self._guest.organisation}, {self._hours} hr(s)"


# =============================================================================
# SECTION 4: TRIP BOOKING (vehicles & excursions)
# =============================================================================
class TripBooking(Booking):
    """A guest (or group) using a hotel vehicle for an excursion."""

    PREFIX = "TB"
    DESTINATIONS = ("Nairobi National Park", "Ngong Hills Hike", "Lake Naivasha",
                    "Team Building Resort", "Airport Transfer", "Town Drop-off")

    def __init__(self, guest: Guest, vehicle: Vehicle, destination: str,
                 passengers: int, distance_km: float, days: int = 1) -> None:
        if not vehicle.CARRIES_GUESTS:
            raise ValidationError(f"{vehicle.plate} is a utility vehicle and cannot carry guests.")
        self._destination = require_text(destination, "Destination")
        self._passengers = require_positive_int(passengers, "Passengers")
        self._distance = require_non_negative(distance_km, "Distance")
        self._days = require_positive_int(days, "Days")
        self._cost = vehicle.calculate_trip_cost(self._distance, self._days, self._passengers)
        vehicle.dispatch(self._passengers)     # checks seats + availability
        super().__init__(guest)
        self._vehicle = vehicle                # aggregation

    @property
    def vehicle(self) -> Vehicle:
        return self._vehicle

    def _release_resources(self) -> None:
        self._vehicle.return_to_base()

    def total_cost(self) -> float:
        return self._cost

    def summary(self) -> str:
        return (f"{type(self._vehicle).__name__} {self._vehicle.plate} to {self._destination}, "
                f"{self._passengers} pax, {self._days} day(s) for {self._guest.name}")


# =============================================================================
# SECTION 5: TABLE RESERVATION
# =============================================================================
class TableReservation(Booking):
    """Holding a dining table at a time slot (no charge)."""

    PREFIX = "TR"

    def __init__(self, guest: Guest, table, party_size: int, time_slot: str = "19:00") -> None:
        table.reserve(guest, party_size, time_slot)   # validates guest type & size
        super().__init__(guest)
        self._table = table
        self._party_size = party_size
        self._time_slot = time_slot

    def total_cost(self) -> float:
        return 0.0

    def summary(self) -> str:
        return (f"Table {self._table.table_no} ({self._table.area()}) at {self._time_slot} "
                f"for {self._party_size}, {self._guest.name}")
