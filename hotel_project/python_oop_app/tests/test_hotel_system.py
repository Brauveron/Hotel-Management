"""
tests/test_hotel_system.py
==========================
Automated unit tests (Python's built-in `unittest`, no installs needed).

Run from the python_oop_app folder:
    python -m unittest discover -s tests -v

Each test starts from a fresh demo hotel (setUp), so tests never affect each
other. The tests are grouped by the OOP concept / feature they prove.
"""

import os
import sys
import unittest

# Make the project folder importable when the tests are run directly.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.billing import Invoice, LineItem                       # noqa: E402
from models.guests import CorporateGroup, DayGuest, ResidentGuest  # noqa: E402
from models.person import Person                                   # noqa: E402
from models.spaces import ReservableSpace                          # noqa: E402
from services.seed import build_demo_hotel                         # noqa: E402
from utils.exceptions import (AuthenticationError, CapacityExceededError,  # noqa: E402
                              DuplicateMealError, InsufficientStockError,
                              PermissionDeniedError, SpaceUnavailableError,
                              ValidationError, VehicleUnavailableError)


class HotelTestCase(unittest.TestCase):
    """Shared set-up: a fresh hotel and both logins for every test."""

    def setUp(self) -> None:
        self.hotel, self.auth = build_demo_hotel()
        self.manager = self.auth.login("manager", "manager123")
        self.staff = self.auth.login("staff", "staff123")

    def new_resident(self, plan: str = "Bed & Breakfast") -> ResidentGuest:
        return ResidentGuest("Jane Achieng", "0712345678", "ID12345", meal_plan=plan)


# =============================================================================
# SECTION 1: ABSTRACTION, ENCAPSULATION, VALIDATION
# =============================================================================
class TestEncapsulationAndValidation(HotelTestCase):

    def test_abstract_classes_cannot_be_created(self):
        with self.assertRaises(TypeError):
            Person("A", "0712345678")
        with self.assertRaises(TypeError):
            ReservableSpace("X", "X", 1, 100)

    def test_invalid_input_is_rejected(self):
        with self.assertRaises(ValidationError):
            DayGuest("", "0712345678")                 # empty name
        with self.assertRaises(ValidationError):
            DayGuest("Tom", "12345")                   # bad phone
        with self.assertRaises(ValidationError):
            self.hotel.update_rate(self.manager, "101", -50)   # negative rate

    def test_password_is_hidden_and_login_checks_it(self):
        self.assertFalse(hasattr(self.manager, "__password_hash"))   # name mangled
        with self.assertRaises(AuthenticationError):
            self.auth.login("manager", "wrong")

    def test_account_locks_after_three_failures(self):
        for _ in range(3):
            with self.assertRaises(AuthenticationError):
                self.auth.login("staff", "bad")
        with self.assertRaises(AuthenticationError):
            self.auth.login("staff", "staff123")        # locked now


# =============================================================================
# SECTION 2: POLYMORPHISM & METHOD OVERRIDING
# =============================================================================
class TestPolymorphism(HotelTestCase):

    def test_each_room_type_prices_differently(self):
        self.assertEqual(self.hotel.space("101").calculate_cost(2), 13000)    # 6500 x 2
        self.assertEqual(self.hotel.space("201").calculate_cost(3), 33000)    # (9500+1500) x 3
        self.assertEqual(self.hotel.space("301").calculate_cost(4), 73260)    # discount + 10%
        self.assertEqual(self.hotel.space("CONF-A").calculate_cost(4, "Projector"), 35000)

    def test_staff_and_manager_get_different_menus_and_rights(self):
        self.assertGreater(len(self.manager.menu_options()), len(self.staff.menu_options()))
        with self.assertRaises(PermissionDeniedError):
            self.hotel.update_rate(self.staff, "101", 7000)
        self.assertEqual(self.hotel.update_rate(self.manager, "101", 7000).base_rate, 7000)


# =============================================================================
# SECTION 3: ACCOMMODATION, COMPOSITION & LIFECYCLE
# =============================================================================
class TestAccommodation(HotelTestCase):

    def test_check_in_creates_invoice_and_blocks_double_booking(self):
        booking = self.hotel.check_in(self.staff, self.new_resident(), "101", 2)
        self.assertEqual(booking.invoice.subtotal(), 13000)
        self.assertEqual(booking.invoice.total(), 15080)                     # + 16% VAT
        with self.assertRaises(SpaceUnavailableError):
            self.hotel.check_in(self.staff, ResidentGuest("Tom", "0799999999", "X1"), "101", 1)

    def test_check_out_frees_room_and_completes_booking(self):
        booking = self.hotel.check_in(self.staff, self.new_resident(), "102", 1)
        invoice = self.hotel.check_out(self.staff, booking.booking_id)
        self.assertTrue(self.hotel.space("102").is_available)
        self.assertEqual(booking.status, "Completed")
        invoice.pay()
        self.assertTrue(invoice.is_paid())

    def test_invoice_overloading_by_dispatch(self):
        invoice = Invoice(DayGuest("Ann", "0711111111"))
        invoice.add_charge(LineItem("Spa", 3000))          # object version
        invoice.add_charge("Laundry", 500)                 # text + amount version
        invoice.add_charges(("Tea", 300), ("Snacks", 200)) # *args version
        self.assertEqual(invoice.subtotal(), 4000)


# =============================================================================
# SECTION 4: DINING - BUFFET vs A LA CARTE, STOCK
# =============================================================================
class TestDining(HotelTestCase):

    def test_buffet_uses_meal_plan_and_prevents_repeats(self):
        guest = self.new_resident("Bed & Breakfast")
        booking = self.hotel.check_in(self.staff, guest, "201", 1)
        self.assertEqual(self.hotel.serve_buffet(self.staff, guest, "Breakfast"), 0)
        self.assertEqual(self.hotel.serve_buffet(self.staff, guest, "Dinner"), 1800)
        self.assertEqual(booking.invoice.subtotal(), 11000 + 1800)          # room + dinner
        with self.assertRaises(DuplicateMealError):
            self.hotel.serve_buffet(self.staff, guest, "Breakfast")

    def test_day_guest_cannot_use_buffet_or_dining_hall(self):
        with self.assertRaises(ValidationError):
            self.hotel.serve_buffet(self.staff, DayGuest("Walk In", "0700000001"), "Lunch")
        with self.assertRaises(ValidationError):
            self.hotel.reserve_table(self.staff, DayGuest("Walk In", "0700000001"), "H1", 2)

    def test_resident_order_goes_to_room_day_guest_gets_receipt(self):
        guest = self.new_resident()
        booking = self.hotel.check_in(self.staff, guest, "103", 1)
        room_invoice = self.hotel.place_order(self.staff, guest, ("M02", 2))
        self.assertIs(room_invoice, booking.invoice)
        receipt = self.hotel.place_order(self.staff, DayGuest("Sam", "0700000002"), ("M05", 1))
        self.assertIsNot(receipt, booking.invoice)
        self.assertEqual(receipt.subtotal(), 300)
        self.assertAlmostEqual(self.hotel.kitchen.stock_item("Chicken").quantity, 29.5)

    def test_failed_order_does_not_deduct_any_stock(self):
        # 60 steaks need 18 kg of beef but only 15 kg exist.
        with self.assertRaises(InsufficientStockError):
            self.hotel.place_order(self.staff, DayGuest("Big Party", "0700000003"), ("M01", 60))
        self.assertEqual(self.hotel.kitchen.stock_item("Beef").quantity, 15)
        self.assertEqual(self.hotel.kitchen.stock_item("Potatoes").quantity, 30)


# =============================================================================
# SECTION 5: CONFERENCES & TRANSPORT
# =============================================================================
class TestConferenceAndTransport(HotelTestCase):

    def test_conference_cost_and_capacity(self):
        group = CorporateGroup("TechCorp Kenya", "Peter Mwangi", "0766000666", 100)
        booking = self.hotel.book_conference(self.staff, group, "CONF-A", 4, "Projector")
        self.assertEqual(booking.invoice.subtotal(), 35000 + 100 * 1200)
        with self.assertRaises(CapacityExceededError):
            self.hotel.book_conference(self.staff, group, "CONF-B", 2)       # holds 20

    def test_safari_trip_cost_capacity_and_availability(self):
        guest = DayGuest("Tourist", "0700000004")
        trip = self.hotel.book_trip(self.staff, guest, "KDB 202B", "Nairobi National Park", 5, 50)
        self.assertEqual(trip.total_cost(), 17000)        # 50km x120 + guide 3500 + park 5x1500
        with self.assertRaises(VehicleUnavailableError):
            self.hotel.book_trip(self.staff, guest, "KDB 202B", "Lake Naivasha", 2, 90)
        self.hotel.return_vehicle(self.staff, "KDB 202B")
        with self.assertRaises(CapacityExceededError):
            self.hotel.book_trip(self.staff, guest, "KDA 101A", "Town Drop-off", 6, 10)

    def test_utility_pickup_cannot_carry_guests(self):
        with self.assertRaises(ValidationError):
            self.hotel.book_trip(self.staff, DayGuest("X", "0700000005"), "KDD 404D", "Town Drop-off", 1, 5)


# =============================================================================
# SECTION 6: STOCK REPLENISHMENT & REPORTS (manager)
# =============================================================================
class TestReplenishment(HotelTestCase):

    def test_supplier_delivery_and_hotel_pickup(self):
        delivery = self.hotel.order_from_supplier(self.manager, "S2", Beef=10)
        self.assertEqual(delivery.calculate_total_cost(self.hotel.kitchen), 10 * 750 + 2500)
        self.hotel.receive_delivery(self.manager, delivery.order_no)
        self.assertEqual(self.hotel.kitchen.stock_item("Beef").quantity, 25)

        pickup = self.hotel.send_pickup(self.manager, "S3", "KDD 404D", 8, Vegetables=5)
        self.assertFalse(self.hotel.vehicle("KDD 404D").is_available)       # truck is out
        self.hotel.receive_delivery(self.manager, pickup.order_no)
        self.assertTrue(self.hotel.vehicle("KDD 404D").is_available)        # truck is back

    def test_staff_cannot_restock_or_see_full_report(self):
        with self.assertRaises(PermissionDeniedError):
            self.hotel.order_from_supplier(self.staff, "S1", Rice=5)
        with self.assertRaises(PermissionDeniedError):
            self.hotel.revenue_report(self.staff)

    def test_revenue_report_adds_up_every_booking_type(self):
        self.hotel.check_in(self.staff, self.new_resident(), "101", 2)
        self.hotel.book_trip(self.staff, DayGuest("T", "0700000006"), "KDA 101A", "Airport Transfer", 2, 20)
        report = self.hotel.revenue_report(self.manager)
        self.assertEqual(report["RoomBooking"], 13000)
        self.assertEqual(report["TripBooking"], 3000)                       # 50 km minimum x 60
        self.assertEqual(report["Restaurant & buffet sales"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
