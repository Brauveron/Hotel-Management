"""
services/hotel.py
=================
The `Hotel` class: the single entry point (a "facade") that the user
interface talks to. It owns all the hotel's resources and enforces who is
allowed to do what.

    Hotel <>-- ReservableSpace (rooms + halls)   composition
          <>-- Kitchen                           composition
          <>-- DiningTable                       composition
          <>-- Vehicle                           composition
          o--- Guest                             aggregation (registry)
          o--- Supplier                          aggregation
          ---- Booking / ReplenishmentOrder      records created by the hotel

OOP CONCEPTS SHOWN IN THIS FILE
    * Abstraction  - main.py calls hotel.check_in(...); it does not need to
      know about invoices, room occupancy or meal plans.
    * Encapsulation - all collections are private (_spaces, _bookings, ...).
    * Code reuse   - the @requires(...) decorator checks permissions for every
      protected method instead of repeating an `if` in each one.
    * Overloading approaches:
        - find_guest() uses singledispatchmethod: pass an int -> search by id,
          pass a str -> search by name.
        - search_rooms(kind=None, max_rate=None, min_capacity=1) uses default
          arguments so any combination of filters works.
        - book_conference(..., *equipment, catering=True) mixes positional,
          variable-length and keyword arguments.
    * Polymorphism - revenue_report() loops over every Booking and calls
      total_cost(); every booking type answers with its own formula.

shortcut: data is kept in memory and resets when the program closes; the
PHP/MySQL version of this system stores everything in a database. Add JSON
or SQLite saving here if persistence is needed for the Python version.
"""

from __future__ import annotations

from functools import singledispatchmethod, wraps

from models.billing import Invoice
from models.bookings import (Booking, ConferenceBooking, RoomBooking,
                             TableReservation, TripBooking)
from models.dining import ALaCarteOrder, BuffetMeal, DiningTable
from models.guests import CorporateGroup, Guest, ResidentGuest
from models.kitchen import Kitchen
from models.spaces import AccommodationRoom, ConferenceRoom, ReservableSpace
from models.supply import (HotelPickupOrder, ReplenishmentOrder, Supplier,
                           SupplierDeliveryOrder)
from models.users import User
from models.vehicles import UtilityPickup, Vehicle
from utils.exceptions import NotFoundError, PermissionDeniedError, ValidationError


# =============================================================================
# SECTION 1: PERMISSION DECORATOR (reusable access control)
# =============================================================================
def requires(permission: str):
    """Decorator: the first argument after self must be a User holding `permission`."""
    def decorator(method):
        @wraps(method)
        def wrapper(self, user: User, *args, **kwargs):
            if not user.has_permission(permission):
                raise PermissionDeniedError(
                    f"{user.role()} '{user.username}' is not allowed to {permission.replace('_', ' ')}.")
            return method(self, user, *args, **kwargs)
        return wrapper
    return decorator


# =============================================================================
# SECTION 2: HOTEL FACADE
# =============================================================================
class Hotel:
    """Savannah Lodge: rooms, dining, conferences, transport and stock."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.kitchen = Kitchen()                       # composition
        self._spaces: dict[str, ReservableSpace] = {}
        self._tables: dict[str, DiningTable] = {}
        self._fleet: dict[str, Vehicle] = {}
        self._guests: dict[int, Guest] = {}
        self._suppliers: dict[str, Supplier] = {}
        self._bookings: list[Booking] = []
        self._stock_orders: list[ReplenishmentOrder] = []
        self._walk_in_receipts: list[Invoice] = []     # day-guest bills
        self._food_sales = 0.0                         # restaurant + buffet revenue

    # -------------------------------------------------------------------------
    # 2.1 SET-UP (used by seed.py)
    # -------------------------------------------------------------------------
    def add_spaces(self, *spaces: ReservableSpace) -> None:
        for space in spaces:
            self._spaces[space.space_id] = space

    def add_tables(self, *tables: DiningTable) -> None:
        for table in tables:
            self._tables[table.table_no] = table

    def add_vehicles(self, *vehicles: Vehicle) -> None:
        for vehicle in vehicles:
            self._fleet[vehicle.plate] = vehicle

    def add_suppliers(self, *suppliers: Supplier) -> None:
        for supplier in suppliers:
            self._suppliers[supplier.supplier_id] = supplier

    def register_guest(self, guest: Guest) -> Guest:
        self._guests[guest.guest_id] = guest
        return guest

    # -------------------------------------------------------------------------
    # 2.2 LOOK-UPS (private helpers raise NotFoundError with a clear message)
    # -------------------------------------------------------------------------
    def _get(self, collection: dict, key, label: str):
        try:
            return collection[key]
        except KeyError:
            raise NotFoundError(f"No {label} '{key}'.") from None

    def space(self, space_id: str) -> ReservableSpace:
        return self._get(self._spaces, space_id.strip().upper(), "room/hall")

    def vehicle(self, plate: str) -> Vehicle:
        return self._get(self._fleet, plate.strip().upper(), "vehicle")

    def table(self, table_no: str) -> DiningTable:
        return self._get(self._tables, table_no.strip().upper(), "table")

    def supplier(self, supplier_id: str) -> Supplier:
        return self._get(self._suppliers, supplier_id.strip().upper(), "supplier")

    def booking(self, booking_id: str) -> Booking:
        for booking in self._bookings:
            if booking.booking_id == booking_id.strip().upper():
                return booking
        raise NotFoundError(f"No booking '{booking_id}'.")

    # ---- Overloading by single dispatch: find_guest(int) / find_guest(str) --
    @singledispatchmethod
    def find_guest(self, key):
        raise ValidationError("Search guests by id (number) or by name (text).")

    @find_guest.register(int)
    def _(self, key: int) -> Guest:
        return self._get(self._guests, key, "guest with id")

    @find_guest.register(str)
    def _(self, key: str) -> Guest:
        matches = [g for g in self._guests.values() if key.strip().lower() in g.name.lower()]
        if not matches:
            raise NotFoundError(f"No guest whose name contains '{key}'.")
        return matches[0]

    # ---- Read-only views for the user interface ----------------------------
    def spaces(self) -> list[ReservableSpace]:
        return list(self._spaces.values())

    def tables(self) -> list[DiningTable]:
        return list(self._tables.values())

    def fleet(self) -> list[Vehicle]:
        return list(self._fleet.values())

    def suppliers(self) -> list[Supplier]:
        return list(self._suppliers.values())

    def guests(self) -> list[Guest]:
        return list(self._guests.values())

    def bookings(self, active_only: bool = False) -> list[Booking]:
        return [b for b in self._bookings if b.is_active or not active_only]

    def stock_orders(self) -> list[ReplenishmentOrder]:
        return list(self._stock_orders)

    def search_rooms(self, kind: str | None = None, max_rate: float | None = None,
                     min_capacity: int = 1, available_only: bool = True) -> list[ReservableSpace]:
        """Every filter is optional (default arguments = flexible calls)."""
        results = []
        for space in self._spaces.values():
            if kind and type(space).__name__.lower() != kind.lower():
                continue
            if max_rate is not None and space.base_rate > max_rate:
                continue
            if space.capacity < min_capacity or (available_only and not space.is_available):
                continue
            results.append(space)
        return results

    # -------------------------------------------------------------------------
    # 2.3 ACCOMMODATION
    # -------------------------------------------------------------------------
    @requires("check_in")
    def check_in(self, user: User, guest: ResidentGuest, room_id: str, nights: int) -> RoomBooking:
        room = self.space(room_id)
        if not isinstance(room, AccommodationRoom):
            raise ValidationError(f"{room_id} is not a bedroom.")
        booking = RoomBooking(guest, room, nights)   # validates & creates invoice
        self.register_guest(guest)
        self._bookings.append(booking)
        return booking

    @requires("check_out")
    def check_out(self, user: User, booking_id: str) -> Invoice:
        booking = self.booking(booking_id)
        if not isinstance(booking, RoomBooking):
            raise ValidationError(f"{booking_id} is not a room booking.")
        booking.complete()                     # frees room, ends "charge to room"
        return booking.invoice

    # -------------------------------------------------------------------------
    # 2.4 DINING (polymorphic billing: room bill vs. immediate receipt)
    # -------------------------------------------------------------------------
    def _bill_guest(self, guest: Guest, description: str, amount: float) -> Invoice:
        """Residents -> charge to room. Everyone else -> new paid-now receipt."""
        if guest.pays_on_room_bill():          # polymorphic: depends on guest type
            invoice = guest.active_booking.invoice
        else:
            invoice = Invoice(guest, title="Walk-in Receipt")
            self._walk_in_receipts.append(invoice)
        if amount > 0:
            invoice.add_charge(description, amount)
        return invoice

    @requires("place_order")
    def place_order(self, user: User, guest: Guest, *orders: tuple[str, int]) -> Invoice:
        """place_order(user, guest, ("M01", 2), ("M03", 1), ...)"""
        items = [(self.kitchen.menu_item(code), qty) for code, qty in orders]
        meal = ALaCarteOrder(guest, *items)
        meal.serve(self.kitchen)               # atomic stock deduction
        self.register_guest(guest)
        self._food_sales += meal.calculate_cost()
        return self._bill_guest(guest, meal.description(), meal.calculate_cost())

    @requires("serve_buffet")
    def serve_buffet(self, user: User, guest: ResidentGuest, meal_window: str) -> float:
        meal = BuffetMeal(guest, meal_window)
        meal.serve(self.kitchen)
        self._food_sales += meal.calculate_cost()
        self._bill_guest(guest, meal.description(), meal.calculate_cost())
        return meal.calculate_cost()

    @requires("reserve_table")
    def reserve_table(self, user: User, guest: Guest, table_no: str,
                      party_size: int, time_slot: str = "19:00") -> TableReservation:
        reservation = TableReservation(guest, self.table(table_no), party_size, time_slot)
        self.register_guest(guest)
        self._bookings.append(reservation)
        return reservation

    # -------------------------------------------------------------------------
    # 2.5 CONFERENCES
    # -------------------------------------------------------------------------
    @requires("book_conference")
    def book_conference(self, user: User, group: CorporateGroup, hall_id: str, hours: int,
                        *equipment: str, catering: bool = True) -> ConferenceBooking:
        hall = self.space(hall_id)
        if not isinstance(hall, ConferenceRoom):
            raise ValidationError(f"{hall_id} is not a conference hall.")
        booking = ConferenceBooking(group, hall, hours, *equipment, catering=catering)
        self.register_guest(group)
        self._bookings.append(booking)
        return booking

    @requires("book_conference")
    def end_conference(self, user: User, booking_id: str) -> Invoice:
        booking = self.booking(booking_id)
        if not isinstance(booking, ConferenceBooking):
            raise ValidationError(f"{booking_id} is not a conference booking.")
        booking.complete()
        return booking.invoice

    # -------------------------------------------------------------------------
    # 2.6 TRANSPORT
    # -------------------------------------------------------------------------
    @requires("book_trip")
    def book_trip(self, user: User, guest: Guest, plate: str, destination: str,
                  passengers: int, distance_km: float, days: int = 1) -> TripBooking:
        trip = TripBooking(guest, self.vehicle(plate), destination, passengers, distance_km, days)
        self.register_guest(guest)
        self._bookings.append(trip)
        self._bill_guest(guest, f"Transport: {trip.summary()}", trip.total_cost())
        return trip

    @requires("book_trip")
    def return_vehicle(self, user: User, plate: str) -> TripBooking:
        for trip in self._bookings:
            if isinstance(trip, TripBooking) and trip.is_active and trip.vehicle.plate == plate.strip().upper():
                trip.complete()
                return trip
        raise NotFoundError(f"No active trip for vehicle '{plate}'.")

    # -------------------------------------------------------------------------
    # 2.7 MANAGER-ONLY: RATES, STOCK, REPORTS
    # -------------------------------------------------------------------------
    @requires("update_rates")
    def update_rate(self, user: User, space_id: str, new_rate: float) -> ReservableSpace:
        space = self.space(space_id)
        space.base_rate = new_rate             # property setter validates > 0
        return space

    @requires("restock")
    def order_from_supplier(self, user: User, supplier_id: str, **items: float) -> SupplierDeliveryOrder:
        self._check_items_exist(items)
        order = SupplierDeliveryOrder(self.supplier(supplier_id), **items)
        self._stock_orders.append(order)
        return order

    @requires("restock")
    def send_pickup(self, user: User, supplier_id: str, plate: str,
                    distance_km: float, **items: float) -> HotelPickupOrder:
        self._check_items_exist(items)
        vehicle = self.vehicle(plate)
        if not isinstance(vehicle, UtilityPickup):
            raise ValidationError(f"{plate} is not the utility pickup.")
        order = HotelPickupOrder(self.supplier(supplier_id), vehicle, distance_km, **items)
        self._stock_orders.append(order)
        return order

    def _check_items_exist(self, items: dict) -> None:
        for name in items:
            self.kitchen.stock_item(name)      # raises NotFoundError

    @requires("receive_delivery")
    def receive_delivery(self, user: User, order_no: str) -> ReplenishmentOrder:
        for order in self._stock_orders:
            if order.order_no == order_no.strip().upper():
                order.complete_delivery(self.kitchen)   # polymorphic
                return order
        raise NotFoundError(f"No stock order '{order_no}'.")

    @requires("view_reports_full")
    def revenue_report(self, user: User) -> dict[str, float]:
        """Revenue per booking type - pure polymorphism over total_cost()."""
        report: dict[str, float] = {}
        for booking in self._bookings:
            kind = type(booking).__name__
            report[kind] = round(report.get(kind, 0) + booking.total_cost(), 2)
        report["Restaurant & buffet sales"] = round(self._food_sales, 2)
        report["Stock purchases (cost)"] = -round(
            sum(o.calculate_total_cost(self.kitchen) for o in self._stock_orders), 2)
        return report
