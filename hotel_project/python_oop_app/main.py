"""
main.py
=======
SAVANNAH LODGE HOTEL MANAGEMENT SYSTEM - console application.
BIT223 Object Oriented Programming I - Final Project.

Run:   python main.py
Login: manager / manager123   or   staff / staff123

HOW THIS FILE IS ORGANISED
    The user interface is itself a class (`ConsoleApp`), not a list of loose
    functions. After login the app asks the User object for its menu
    (user.menu_options()) - a StaffUser and a ManagerUser return different
    menus, so the right screen appears without any `if role == ...` checks
    (polymorphism). Each menu entry names a handler method, e.g. "check_in"
    runs self.do_check_in(); the method is looked up at run time with
    getattr() (dynamic dispatch).

    Every handler is wrapped in one try/except that catches HotelSystemError,
    so a mistake (wrong room number, out-of-stock dish, ...) shows a message
    and returns to the menu instead of crashing the program.
"""

from __future__ import annotations

import sys

from models.bookings import ConferenceBooking, RoomBooking, TripBooking
from models.dining import MEAL_WINDOWS
from models.guests import CorporateGroup, DayGuest, ResidentGuest
from services.auth import ShiftSession
from services.seed import build_demo_hotel
from utils.exceptions import AuthenticationError, HotelSystemError, ValidationError

LINE = "-" * 64


# =============================================================================
# SECTION 1: INPUT HELPERS (re-ask until the input is valid)
# =============================================================================
class Prompt:
    """Small toolkit of static methods for reading validated keyboard input."""

    @staticmethod
    def text(label: str, default: str | None = None) -> str:
        while True:
            hint = f" [{default}]" if default else ""
            value = input(f"{label}{hint}: ").strip()
            if value:
                return value
            if default is not None:
                return default
            print("  ! This field is required.")

    @staticmethod
    def integer(label: str, default: int | None = None) -> int:
        while True:
            raw = Prompt.text(label, str(default) if default is not None else None)
            if raw.isdigit() and int(raw) > 0:
                return int(raw)
            print("  ! Please enter a whole number greater than 0.")

    @staticmethod
    def number(label: str) -> float:
        while True:
            try:
                value = float(Prompt.text(label))
                if value > 0:
                    return value
            except ValueError:
                pass
            print("  ! Please enter a number greater than 0.")

    @staticmethod
    def choice(label: str, options: list[str] | tuple[str, ...]) -> str:
        for number, option in enumerate(options, start=1):
            print(f"   {number}. {option}")
        while True:
            raw = Prompt.text(label)
            if raw.isdigit() and 1 <= int(raw) <= len(options):
                return options[int(raw) - 1]
            print(f"  ! Choose a number from 1 to {len(options)}.")

    @staticmethod
    def yes(label: str) -> bool:
        return Prompt.text(f"{label} (y/n)", "y").lower().startswith("y")


# =============================================================================
# SECTION 2: CONSOLE APPLICATION
# =============================================================================
class ConsoleApp:
    """Menu-driven front end for the Hotel facade."""

    def __init__(self) -> None:
        self.hotel, self.auth = build_demo_hotel()
        self.user = None
        self.session = None

    # -------------------------------------------------------------------------
    # 2.1 MAIN LOOP: login -> shift -> menu -> logout
    # -------------------------------------------------------------------------
    def run(self) -> None:
        print("=" * 64)
        print(f"   {self.hotel.name.upper()}  -  HOTEL MANAGEMENT SYSTEM")
        print("=" * 64)
        print("Demo logins: manager / manager123   |   staff / staff123")
        while True:
            if not self.login():
                print("Goodbye!")
                return
            with ShiftSession(self.user) as self.session:     # lifecycle demo
                self.menu_loop()
            self.user = None

    def login(self) -> bool:
        """Return True when someone logs in, False if they chose to quit."""
        while True:
            username = input("\nUsername (or 'q' to quit): ").strip()
            if username.lower() == "q":
                return False
            password = input("Password: ").strip()
            try:
                self.user = self.auth.login(username, password)
                return True
            except AuthenticationError as error:
                print(f"  ! {error}")

    def menu_loop(self) -> None:
        # The menu comes from the User object -> polymorphism.
        options = self.user.menu_options() + [("Log out", "logout")]
        while True:
            self.show_alerts()
            print(f"\n{LINE}\nMAIN MENU  -  logged in as {self.user}\n{LINE}")
            for number, (label, _) in enumerate(options, start=1):
                print(f"  {number:>2}. {label}")
            raw = input("Choose an option: ").strip()
            if not raw.isdigit() or not 1 <= int(raw) <= len(options):
                print("  ! Invalid choice.")
                continue
            handler_name = options[int(raw) - 1][1]
            if handler_name == "logout":
                return
            handler = getattr(self, f"do_{handler_name}")     # dynamic dispatch
            print(LINE)
            try:
                handler()
                self.session.actions += 1
            except HotelSystemError as error:                # ALL business errors
                print(f"  ! {type(error).__name__}: {error}")
            except (KeyboardInterrupt, EOFError):
                print("\n  (cancelled)")

    def show_alerts(self) -> None:
        low = self.hotel.kitchen.low_stock_items()
        if low:
            names = ", ".join(item.name for item in low)
            print(f"\n  ** LOW STOCK ALERT: {names}. A manager should re-order. **")

    # -------------------------------------------------------------------------
    # 2.2 SHARED PICKERS (reused by several handlers)
    # -------------------------------------------------------------------------
    def pick_active_room_booking(self) -> RoomBooking:
        stays = [b for b in self.hotel.bookings(active_only=True) if isinstance(b, RoomBooking)]
        if not stays:
            raise ValidationError("There are no checked-in guests.")
        for stay in stays:
            print(f"   {stay}")
        return self.hotel.booking(Prompt.text("Room booking id (e.g. RB-1)"))

    def pick_guest(self, allow_group: bool = False):
        """Ask whether the customer is a resident, a walk-in or a group."""
        kinds = ["Resident guest (charge to room)", "Day guest (pay now)", "Existing guest (search)"]
        if allow_group:
            kinds.append("Corporate group")
        kind = Prompt.choice("Customer type", kinds)
        if kind.startswith("Resident"):
            return self.pick_active_room_booking().guest
        if kind.startswith("Day"):
            return DayGuest(Prompt.text("Name"), Prompt.text("Phone"))
        if kind.startswith("Existing"):
            key = Prompt.text("Guest id or part of the name")
            # find_guest is overloaded by type: int -> by id, str -> by name.
            return self.hotel.find_guest(int(key) if key.isdigit() else key)
        return CorporateGroup(Prompt.text("Organisation"), Prompt.text("Contact person"),
                              Prompt.text("Phone"), Prompt.integer("Number of people"))

    # -------------------------------------------------------------------------
    # 2.3 ROOMS & ACCOMMODATION
    # -------------------------------------------------------------------------
    def do_view_rooms(self) -> None:
        kind = Prompt.text("Filter by type (standardroom/deluxeroom/suite/conferenceroom) or 'all'", "all")
        rooms = self.hotel.search_rooms(kind=None if kind == "all" else kind, available_only=False)
        for space in rooms:
            print(f"  {space}")
            print(f"           amenities: {', '.join(space.amenities())}")
        if not rooms:
            print("  No rooms match.")

    def do_check_in(self) -> None:
        guest = ResidentGuest(Prompt.text("Guest name"), Prompt.text("Phone"),
                              Prompt.text("ID / Passport no."),
                              Prompt.choice("Meal plan", list(ResidentGuest.MEAL_PLANS)))
        free = [s for s in self.hotel.search_rooms() if s.unit_label() == "night"]
        print("Available bedrooms:")
        for room in free:
            print(f"  {room}")
        booking = self.hotel.check_in(self.user, guest, Prompt.text("Room number"),
                                      Prompt.integer("Number of nights"))
        print(f"\n  Checked in! Booking {booking.booking_id}, guest id {guest.guest_id}.")
        print(booking.invoice)

    def do_check_out(self) -> None:
        stay = self.pick_active_room_booking()
        invoice = self.hotel.check_out(self.user, stay.booking_id)
        print(invoice)
        if Prompt.yes("Record full payment now?"):
            invoice.pay()
            print("  Paid in full. Thank you for staying at Savannah Lodge!")

    # -------------------------------------------------------------------------
    # 2.4 DINING
    # -------------------------------------------------------------------------
    def do_place_order(self) -> None:
        guest = self.pick_guest()
        print("\nMENU")
        for dish in self.hotel.kitchen.menu():
            print(f"  {dish}")
        orders = []
        while True:
            code = input("Dish code (blank when done): ").strip()
            if not code:
                break
            orders.append((code, Prompt.integer("Quantity", 1)))
        invoice = self.hotel.place_order(self.user, guest, *orders)
        where = "charged to room" if guest.pays_on_room_bill() else "pay now"
        print(f"\n  Order sent to kitchen ({where}).")
        print(invoice)

    def do_serve_buffet(self) -> None:
        guest = self.pick_active_room_booking().guest
        meal = Prompt.choice("Meal", MEAL_WINDOWS)
        cost = self.hotel.serve_buffet(self.user, guest, meal)
        print(f"  Enjoy your {meal.lower()}! "
              + ("(included in meal plan)" if cost == 0 else f"KES {cost:,.0f} added to room bill."))

    def do_reserve_table(self) -> None:
        for table in self.hotel.tables():
            print(f"  {table}")
        guest = self.pick_guest()
        reservation = self.hotel.reserve_table(self.user, guest, Prompt.text("Table number"),
                                               Prompt.integer("Party size"),
                                               Prompt.text("Time slot", "19:00"))
        print(f"  Reserved: {reservation}")

    # -------------------------------------------------------------------------
    # 2.5 CONFERENCES
    # -------------------------------------------------------------------------
    def do_book_conference(self) -> None:
        group = CorporateGroup(Prompt.text("Organisation"), Prompt.text("Contact person"),
                               Prompt.text("Phone"), Prompt.integer("Number of attendees"))
        for hall in self.hotel.search_rooms(kind="conferenceroom", available_only=False):
            print(f"  {hall}")
        hall_id = Prompt.text("Hall id")
        hours = Prompt.integer("Hours")
        raw = input("Equipment, comma separated (projector, sound system, video conferencing) or blank: ")
        equipment = [item.strip() for item in raw.split(",") if item.strip()]
        booking = self.hotel.book_conference(self.user, group, hall_id, hours, *equipment,
                                             catering=Prompt.yes("Include catering?"))
        print(f"\n  Booked {booking.booking_id}.")
        print(booking.invoice)

    # -------------------------------------------------------------------------
    # 2.6 TRANSPORT
    # -------------------------------------------------------------------------
    def do_book_trip(self) -> None:
        guest = self.pick_guest(allow_group=True)
        for vehicle in self.hotel.fleet():
            print(f"  {vehicle}")
        plate = Prompt.text("Number plate")
        destination = Prompt.choice("Destination", TripBooking.DESTINATIONS)
        trip = self.hotel.book_trip(self.user, guest, plate, destination,
                                    Prompt.integer("Passengers"), Prompt.number("Distance (km, one way)"),
                                    Prompt.integer("Days", 1))
        where = "charged to room" if guest.pays_on_room_bill() else "pay now"
        print(f"  Trip {trip.booking_id} booked: KES {trip.total_cost():,.0f} + VAT ({where}).")

    def do_return_vehicle(self) -> None:
        out = [v for v in self.hotel.fleet() if not v.is_available]
        if not out:
            print("  All vehicles are at base.")
            return
        for vehicle in out:
            print(f"  {vehicle}")
        trip = self.hotel.return_vehicle(self.user, Prompt.text("Number plate"))
        print(f"  {trip.vehicle.plate} is back. Trip {trip.booking_id} completed.")

    # -------------------------------------------------------------------------
    # 2.7 STOCK & INVOICES
    # -------------------------------------------------------------------------
    def do_view_stock(self) -> None:
        print("KITCHEN STOCK")
        for item in self.hotel.kitchen.stock():
            print(f"  {item}")
        orders = self.hotel.stock_orders()
        if orders:
            print("\nSTOCK ORDERS")
            for order in orders:
                print(f"  {order}")

    def do_view_invoice(self) -> None:
        billed = [b for b in self.hotel.bookings() if isinstance(b, (RoomBooking, ConferenceBooking))]
        for booking in billed:
            print(f"  {booking}")
        booking = self.hotel.booking(Prompt.text("Booking id"))
        if not hasattr(booking, "invoice"):
            raise ValidationError(f"{booking.booking_id} has no invoice (trips and tables are billed elsewhere).")
        print(booking.invoice)

    # -------------------------------------------------------------------------
    # 2.8 MANAGER-ONLY SCREENS (the Hotel class re-checks permissions too)
    # -------------------------------------------------------------------------
    def do_update_rate(self) -> None:
        for space in self.hotel.spaces():
            print(f"  {space}")
        space = self.hotel.update_rate(self.user, Prompt.text("Room/hall id"), Prompt.number("New rate (KES)"))
        print(f"  Updated: {space}")

    def do_restock(self) -> None:
        self.do_view_stock()
        method = Prompt.choice("Delivery method", ["Supplier delivers", "Send hotel pickup"])
        for supplier in self.hotel.suppliers():
            print(f"  {supplier}")
        supplier_id = Prompt.text("Supplier id")
        raw = Prompt.text("Items as Name=qty, comma separated (e.g. Rice=20, Milk=10)")
        items = {}
        for part in raw.split(","):
            name, _, qty = part.partition("=")
            try:
                items[name.strip().title()] = float(qty)
            except ValueError:
                raise ValidationError(f"Could not read '{part.strip()}'. Use Name=quantity.") from None
        if method.startswith("Supplier"):
            order = self.hotel.order_from_supplier(self.user, supplier_id, **items)
        else:
            order = self.hotel.send_pickup(self.user, supplier_id, "KDD 404D",
                                           Prompt.number("Distance to market (km)"), **items)
        print(f"  Created {order}")
        print(f"  Estimated cost: KES {order.calculate_total_cost(self.hotel.kitchen):,.2f}")

    def do_receive_delivery(self) -> None:
        pending = [o for o in self.hotel.stock_orders() if o.status == "Pending"]
        if not pending:
            print("  No pending stock orders.")
            return
        for order in pending:
            print(f"  {order}")
        order = self.hotel.receive_delivery(self.user, Prompt.text("Order number (e.g. PO-1)"))
        print(f"  Received: {order}")

    def do_report(self) -> None:
        print("REVENUE BY BOOKING TYPE (before VAT)")
        for kind, amount in self.hotel.revenue_report(self.user).items():
            print(f"  {kind:<28} KES {amount:>12,.2f}")
        occupied = [s for s in self.hotel.spaces() if not s.is_available]
        print(f"\nOccupied rooms/halls: {len(occupied)} of {len(self.hotel.spaces())}")
        print(f"Active bookings: {len(self.hotel.bookings(active_only=True))}")
        print(f"Vehicles out: {sum(not v.is_available for v in self.hotel.fleet())}")


# =============================================================================
# SECTION 3: PROGRAM ENTRY POINT
# =============================================================================
if __name__ == "__main__":
    try:
        ConsoleApp().run()
    except (KeyboardInterrupt, EOFError):
        print("\nProgram closed.")
        sys.exit(0)
