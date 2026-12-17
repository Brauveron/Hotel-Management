"""
services/seed.py
================
Builds a ready-to-use demo hotel: rooms, halls, kitchen stock, menu, tables,
vehicles, suppliers and two login accounts.

DEMO LOGINS
    manager / manager123   (ManagerUser - full access)
    staff   / staff123     (StaffUser   - no rates, restocking or reports)

Keeping all demo data in ONE function means main.py and the unit tests start
from exactly the same state (reusability, repeatable tests).
"""

from __future__ import annotations

from models.dining import DayGuestTable, ResidentTable
from models.spaces import ConferenceRoom, DeluxeRoom, StandardRoom, Suite
from models.supply import Supplier
from models.users import ManagerUser, StaffUser
from models.vehicles import SaloonCar, ShuttleBus, TourVan, UtilityPickup
from services.auth import AuthService
from services.hotel import Hotel


def build_demo_hotel() -> tuple[Hotel, AuthService]:
    """Return a fully stocked Hotel and an AuthService with demo users."""
    hotel = Hotel("Savannah Lodge")

    # =========================================================================
    # SECTION 1: ROOMS AND CONFERENCE HALLS
    # =========================================================================
    hotel.add_spaces(
        StandardRoom("101"), StandardRoom("102"), StandardRoom("103"),
        DeluxeRoom("201"), DeluxeRoom("202"),
        Suite("301"),
        ConferenceRoom("CONF-A", "Acacia Hall", capacity=120, hourly_rate=8000, layout="Theatre"),
        ConferenceRoom("CONF-B", "Baobab Boardroom", capacity=20, hourly_rate=3500, layout="Boardroom"),
    )

    # =========================================================================
    # SECTION 2: KITCHEN STOCK (name, unit, quantity, re-order level, cost/unit)
    # =========================================================================
    k = hotel.kitchen
    k.add_stock_item("Beef", "kg", 15, 5, 750)
    k.add_stock_item("Chicken", "kg", 30, 8, 550)
    k.add_stock_item("Tilapia", "pcs", 20, 6, 400)
    k.add_stock_item("Rice", "kg", 40, 10, 180)
    k.add_stock_item("Flour", "kg", 25, 8, 120)
    k.add_stock_item("Vegetables", "kg", 20, 6, 100)
    k.add_stock_item("Potatoes", "kg", 30, 8, 90)
    k.add_stock_item("Milk", "litres", 20, 5, 70)

    # =========================================================================
    # SECTION 3: A LA CARTE MENU (code, dish, price KES, recipe per plate)
    # =========================================================================
    k.add_menu_item("M01", "Grilled Beef Steak & Chips", 1450, {"Beef": 0.3, "Potatoes": 0.25})
    k.add_menu_item("M02", "Chicken Biryani", 1100, {"Chicken": 0.25, "Rice": 0.2})
    k.add_menu_item("M03", "Whole Fried Tilapia & Ugali", 1300, {"Tilapia": 1, "Flour": 0.2, "Vegetables": 0.1})
    k.add_menu_item("M04", "Vegetable Curry & Chapati", 850, {"Vegetables": 0.3, "Flour": 0.15})
    k.add_menu_item("M05", "Masala Tea (pot)", 300, {"Milk": 0.4})

    # =========================================================================
    # SECTION 4: DINING TABLES
    # =========================================================================
    hotel.add_tables(
        ResidentTable("H1", 4), ResidentTable("H2", 6),          # Dining Hall
        DayGuestTable("R1", 2), DayGuestTable("R2", 4), DayGuestTable("R3", 8),  # Restaurant
    )

    # =========================================================================
    # SECTION 5: FLEET
    # =========================================================================
    hotel.add_vehicles(
        SaloonCar("KDA 101A", "Toyota Axio", capacity=4, rate_per_km=60),
        TourVan("KDB 202B", "Land Cruiser Safari Van"),
        ShuttleBus("KDC 303C", "Isuzu 33-Seater Bus", capacity=33, rate_per_km=150),
        UtilityPickup("KDD 404D", "Toyota Hilux Pickup", capacity=2, rate_per_km=40),
    )

    # =========================================================================
    # SECTION 6: SUPPLIERS
    # =========================================================================
    hotel.add_suppliers(
        Supplier("S1", "Fresh Farm Produce Ltd", "0711000111", delivery_fee=1500),
        Supplier("S2", "Highlands Meat & Dairy", "0722000222", delivery_fee=2500),
        Supplier("S3", "Wakulima Market (cash)", "0733000333", delivery_fee=0),  # no delivery: we collect
    )

    # =========================================================================
    # SECTION 7: LOGIN ACCOUNTS
    # =========================================================================
    auth = AuthService()
    auth.register(
        ManagerUser("manager", "manager123", "Grace Wanjiku", "0700111222"),
        StaffUser("staff", "staff123", "Brian Otieno", "0700333444", job_title="Receptionist"),
    )
    return hotel, auth
