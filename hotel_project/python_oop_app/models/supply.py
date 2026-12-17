"""
models/supply.py
================
Kitchen stock replenishment.

REAL-WORLD DECISION
    Most stock (~80%) is DELIVERED by contracted suppliers on scheduled days:
    they carry the transport cost and risk. For urgent top-ups (e.g. running
    out of vegetables on a Saturday) the hotel SENDS ITS OWN utility pickup
    to the market. The system supports both, as two subclasses.

    ReplenishmentOrder (abstract)
      |-- SupplierDeliveryOrder  supplier brings goods, charges a delivery fee
      |-- HotelPickupOrder       hotel pickup collects goods, costs fuel

OOP CONCEPTS SHOWN IN THIS FILE
    * Polymorphism - calculate_total_cost() and complete_delivery() behave
      differently; the manager screen calls them the same way for both.
    * Aggregation  - an order REFERENCES a Supplier and (for pickups) a
      UtilityPickup vehicle; neither is destroyed when the order ends.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from models.vehicles import UtilityPickup
from utils.exceptions import ValidationError
from utils.validators import require_non_negative, require_phone, require_positive, require_text


# =============================================================================
# SECTION 1: SUPPLIER
# =============================================================================
class Supplier:
    """A vendor that sells stock to the hotel."""

    def __init__(self, supplier_id: str, name: str, phone: str, delivery_fee: float) -> None:
        self._supplier_id = require_text(supplier_id, "Supplier id").upper()
        self._name = require_text(name, "Supplier name")
        self._phone = require_phone(phone)
        self._delivery_fee = require_non_negative(delivery_fee, "Delivery fee")   # 0 = we collect

    @property
    def supplier_id(self) -> str:
        return self._supplier_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def delivery_fee(self) -> float:
        return self._delivery_fee

    def __str__(self) -> str:
        return f"{self._supplier_id:<5} {self._name:<26} delivery fee KES {self._delivery_fee:,.0f}"


# =============================================================================
# SECTION 2: ABSTRACT REPLENISHMENT ORDER
# =============================================================================
class ReplenishmentOrder(ABC):
    """An order to bring stock into the kitchen."""

    _next_no = 1

    def __init__(self, supplier: Supplier, **items: float) -> None:
        if not items:
            raise ValidationError("A stock order needs at least one item.")
        self._order_no = f"PO-{ReplenishmentOrder._next_no}"
        ReplenishmentOrder._next_no += 1
        self._supplier = supplier              # aggregation
        self._items = {name: require_positive(qty, f"Quantity of {name}") for name, qty in items.items()}
        self._status = "Pending"

    @property
    def order_no(self) -> str:
        return self._order_no

    @property
    def status(self) -> str:
        return self._status

    def goods_cost(self, kitchen) -> float:
        """Shared helper: quantity x unit cost for every item."""
        return round(sum(kitchen.stock_item(name).unit_cost * qty for name, qty in self._items.items()), 2)

    def complete_delivery(self, kitchen) -> None:
        """Template method: common steps here, special step in subclasses."""
        if self._status != "Pending":
            raise ValidationError(f"{self._order_no} was already {self._status.lower()}.")
        kitchen.restock(**self._items)         # unpack dict into keyword args
        self._after_delivery()
        self._status = "Delivered"

    def _after_delivery(self) -> None:
        """Hook: subclasses add extra steps (e.g. return the pickup)."""

    @abstractmethod
    def calculate_total_cost(self, kitchen) -> float:
        """Goods plus whatever it costs to get them here."""

    @abstractmethod
    def method(self) -> str:
        """Short label of the delivery method."""

    def __str__(self) -> str:
        items = ", ".join(f"{name} {qty:g}" for name, qty in self._items.items())
        return f"{self._order_no} [{self.method()}] {self._supplier.name}: {items} - {self._status}"


# =============================================================================
# SECTION 3: SUPPLIER DELIVERY (default way)
# =============================================================================
class SupplierDeliveryOrder(ReplenishmentOrder):
    """The supplier brings the goods to the hotel."""

    def calculate_total_cost(self, kitchen) -> float:
        return round(self.goods_cost(kitchen) + self._supplier.delivery_fee, 2)

    def method(self) -> str:
        return "Supplier delivery"


# =============================================================================
# SECTION 4: HOTEL PICKUP (urgent / local market)
# =============================================================================
class HotelPickupOrder(ReplenishmentOrder):
    """The hotel's own utility pickup collects the goods."""

    def __init__(self, supplier: Supplier, vehicle: UtilityPickup, distance_km: float, **items: float) -> None:
        if not isinstance(vehicle, UtilityPickup):
            raise ValidationError("Stock runs must use the hotel's utility pickup.")
        super().__init__(supplier, **items)
        self._distance = require_positive(distance_km, "Distance")
        vehicle.dispatch()                     # pickup is now out of the hotel
        self._vehicle = vehicle

    def calculate_total_cost(self, kitchen) -> float:
        return round(self.goods_cost(kitchen) + self._vehicle.calculate_trip_cost(self._distance), 2)

    def _after_delivery(self) -> None:
        self._vehicle.return_to_base()         # pickup is back

    def method(self) -> str:
        return f"Hotel pickup {self._vehicle.plate}"
