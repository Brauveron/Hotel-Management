"""
models/vehicles.py
==================
The hotel fleet: cars, safari vans and buses for guest trips, plus a utility
pickup the hotel uses to collect kitchen stock.

    Vehicle (abstract)
      |-- SaloonCar      1-4 guests: airport/town transfers, self-drive
      |-- TourVan        safari van with pop-up roof (park & guide fees)
      |-- ShuttleBus     big groups: team building, hikes
      |-- UtilityPickup  NOT for guests - fetches stock for the kitchen

OOP CONCEPTS SHOWN IN THIS FILE
    * Polymorphism / overriding - calculate_trip_cost() is different for each
      vehicle type; booking code just calls it.
    * Encapsulation - a vehicle can only leave and come back through
      dispatch() / return_to_base(), which enforce the rules.
    * Default arguments - calculate_trip_cost(distance_km, days=1, passengers=1)
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from utils.exceptions import CapacityExceededError, VehicleUnavailableError
from utils.validators import require_positive, require_positive_int, require_text


# =============================================================================
# SECTION 1: ABSTRACT VEHICLE
# =============================================================================
class Vehicle(ABC):
    """Any vehicle in the hotel fleet."""

    CARRIES_GUESTS = True                      # overridden by UtilityPickup

    def __init__(self, plate: str, model: str, capacity: int, rate_per_km: float) -> None:
        self._plate = require_text(plate, "Number plate").upper()
        self._model = require_text(model, "Model")
        self._capacity = require_positive_int(capacity, "Capacity")
        self._rate_per_km = require_positive(rate_per_km, "Rate per km")
        self._available = True

    @property
    def plate(self) -> str:
        return self._plate

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def rate_per_km(self) -> float:
        return self._rate_per_km

    @property
    def is_available(self) -> bool:
        return self._available

    # ---- Controlled state changes ------------------------------------------
    def dispatch(self, passengers: int = 1) -> None:
        """Send the vehicle out. Checks availability and seats."""
        if not self._available:
            raise VehicleUnavailableError(f"{self._plate} is already out on a trip.")
        if passengers > self._capacity:
            raise CapacityExceededError(
                f"{self._model} {self._plate} seats {self._capacity}, not {passengers}.")
        self._available = False

    def return_to_base(self) -> None:
        self._available = True

    # ---- Abstract pricing --------------------------------------------------
    @abstractmethod
    def calculate_trip_cost(self, distance_km: float, days: int = 1, passengers: int = 1) -> float:
        """Price of a trip. Every vehicle type prices differently."""

    def __str__(self) -> str:
        status = "Available" if self._available else "On trip"
        return (f"{self._plate:<10} {type(self).__name__:<13} {self._model:<22} "
                f"{self._capacity:>2} seats  KES {self._rate_per_km:>4.0f}/km  {status}")


# =============================================================================
# SECTION 2: GUEST VEHICLES
# =============================================================================
class SaloonCar(Vehicle):
    """Small car: per-km rate, minimum charge of 50 km."""

    def calculate_trip_cost(self, distance_km: float, days: int = 1, passengers: int = 1) -> float:
        km = max(require_positive(distance_km, "Distance"), 50)
        return round(km * self.rate_per_km, 2)


class TourVan(Vehicle):
    """Safari van: per-km + daily guide fee + park entry per passenger per day."""

    GUIDE_FEE_PER_DAY = 3500
    PARK_FEE_PER_PERSON = 1500

    def __init__(self, plate: str, model: str, capacity: int = 7, rate_per_km: float = 120) -> None:
        super().__init__(plate, model, capacity, rate_per_km)

    def calculate_trip_cost(self, distance_km: float, days: int = 1, passengers: int = 1) -> float:
        days = require_positive_int(days, "Days")
        passengers = require_positive_int(passengers, "Passengers")
        cost = (require_positive(distance_km, "Distance") * self.rate_per_km
                + self.GUIDE_FEE_PER_DAY * days
                + self.PARK_FEE_PER_PERSON * passengers * days)
        return round(cost, 2)


class ShuttleBus(Vehicle):
    """Large bus: per-km + a fixed daily driver allowance (group rate)."""

    DRIVER_ALLOWANCE_PER_DAY = 5000

    def calculate_trip_cost(self, distance_km: float, days: int = 1, passengers: int = 1) -> float:
        days = require_positive_int(days, "Days")
        cost = require_positive(distance_km, "Distance") * self.rate_per_km + self.DRIVER_ALLOWANCE_PER_DAY * days
        return round(cost, 2)


# =============================================================================
# SECTION 3: INTERNAL VEHICLE (stock collection)
# =============================================================================
class UtilityPickup(Vehicle):
    """Hotel pickup truck used for urgent stock runs - never carries guests."""

    CARRIES_GUESTS = False

    def calculate_trip_cost(self, distance_km: float, days: int = 1, passengers: int = 1) -> float:
        # Internal fuel/running cost for a return trip to the market.
        return round(require_positive(distance_km, "Distance") * 2 * self.rate_per_km, 2)
