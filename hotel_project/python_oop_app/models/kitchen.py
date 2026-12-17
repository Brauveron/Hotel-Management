"""
models/kitchen.py
=================
The kitchen that serves BOTH the Restaurant (a la carte) and the Dining Hall
(buffet), together with its stock and menu.

    Kitchen  <>---- StockItem   (composition: the kitchen owns its stock)
       <>---------- MenuItem    (composition: the kitchen owns its menu)
    MenuItem ------ recipe      (which stock items, and how much, one plate uses)

OOP CONCEPTS SHOWN IN THIS FILE
    * Encapsulation - StockItem.quantity can never go negative; stock only
      changes through add()/remove().
    * Composition  - Kitchen creates and owns StockItem and MenuItem objects.
    * Abstraction  - callers just say kitchen.prepare_order(...); all the
      checking of ingredients is hidden inside the class.
    * Overloading approaches - Kitchen.restock(**quantities) takes any number
      of named items, e.g. restock(Rice=20, Milk=10).
    * "Atomic" operation - prepare_order() first checks EVERY ingredient and
      only then deducts anything, so a failed order never leaves stock half
      used (a real bug we had to design against).
"""

from __future__ import annotations

from utils.exceptions import InsufficientStockError, NotFoundError
from utils.validators import (require_non_negative, require_positive,
                              require_positive_int, require_text)


# =============================================================================
# SECTION 1: STOCK ITEM (one ingredient in the store)
# =============================================================================
class StockItem:
    """An ingredient or supply, e.g. 'Rice' 40 kg, reorder at 10 kg."""

    def __init__(self, name: str, unit: str, quantity: float,
                 reorder_level: float, unit_cost: float) -> None:
        self._name = require_text(name, "Item name")
        self._unit = require_text(unit, "Unit")
        self._quantity = require_non_negative(quantity, "Quantity")
        self._reorder_level = require_non_negative(reorder_level, "Reorder level")
        self._unit_cost = require_positive(unit_cost, "Unit cost")

    @property
    def name(self) -> str:
        return self._name

    @property
    def unit(self) -> str:
        return self._unit

    @property
    def quantity(self) -> float:
        return self._quantity

    @property
    def unit_cost(self) -> float:
        return self._unit_cost

    # ---- The ONLY ways to change quantity -----------------------------------
    def add(self, amount: float) -> None:
        self._quantity = round(self._quantity + require_positive(amount, "Restock amount"), 3)

    def remove(self, amount: float) -> None:
        amount = require_positive(amount, "Amount used")
        if amount > self._quantity:
            raise InsufficientStockError(
                f"Not enough {self._name}: need {amount}{self._unit}, have {self._quantity}{self._unit}.")
        self._quantity = round(self._quantity - amount, 3)

    def is_low(self) -> bool:
        """True when stock has fallen to the re-order level."""
        return self._quantity <= self._reorder_level

    def __str__(self) -> str:
        flag = "  <-- LOW, re-order!" if self.is_low() else ""
        return (f"{self._name:<16} {self._quantity:>8.1f} {self._unit:<6} "
                f"(re-order at {self._reorder_level:g}){flag}")


# =============================================================================
# SECTION 2: MENU ITEM (a dish on the a la carte menu)
# =============================================================================
class MenuItem:
    """A dish with a price and a recipe of stock items per plate."""

    def __init__(self, code: str, name: str, price: float, recipe: dict[str, float]) -> None:
        self._code = require_text(code, "Menu code").upper()
        self._name = require_text(name, "Dish name")
        self._price = require_positive(price, "Price")
        # Copy the dict so later changes to the caller's dict do not leak in.
        self._recipe = {item: require_positive(qty, "Recipe quantity") for item, qty in recipe.items()}

    @property
    def code(self) -> str:
        return self._code

    @property
    def name(self) -> str:
        return self._name

    @property
    def price(self) -> float:
        return self._price

    @property
    def recipe(self) -> dict[str, float]:
        return dict(self._recipe)              # read-only copy

    def __str__(self) -> str:
        return f"{self._code:<5} {self._name:<28} KES {self._price:>7,.0f}"


# =============================================================================
# SECTION 3: KITCHEN (owns stock + menu, prepares food)
# =============================================================================
class Kitchen:
    """Central kitchen shared by the Restaurant and the Dining Hall."""

    # Ingredients used per person for ONE buffet meal (bulk cooking).
    BUFFET_PORTION_PER_HEAD = {"Rice": 0.15, "Chicken": 0.20, "Vegetables": 0.15, "Flour": 0.05}

    def __init__(self) -> None:
        self._stock: dict[str, StockItem] = {}     # composition
        self._menu: dict[str, MenuItem] = {}       # composition

    # -------------------------------------------------------------------------
    # 3.1 Setting up stock and menu
    # -------------------------------------------------------------------------
    def add_stock_item(self, name: str, unit: str, quantity: float,
                       reorder_level: float, unit_cost: float) -> StockItem:
        """The kitchen itself constructs the StockItem (composition)."""
        item = StockItem(name, unit, quantity, reorder_level, unit_cost)
        self._stock[item.name] = item
        return item

    def add_menu_item(self, code: str, name: str, price: float, recipe: dict[str, float]) -> MenuItem:
        unknown = [ingredient for ingredient in recipe if ingredient not in self._stock]
        if unknown:
            raise NotFoundError(f"Recipe uses unknown stock item(s): {', '.join(unknown)}.")
        item = MenuItem(code, name, price, recipe)
        self._menu[item.code] = item
        return item

    # -------------------------------------------------------------------------
    # 3.2 Look-ups
    # -------------------------------------------------------------------------
    def stock_item(self, name: str) -> StockItem:
        try:
            return self._stock[name]
        except KeyError:
            raise NotFoundError(f"No stock item called '{name}'.") from None

    def menu_item(self, code: str) -> MenuItem:
        try:
            return self._menu[code.strip().upper()]
        except KeyError:
            raise NotFoundError(f"No dish with code '{code}'.") from None

    def stock(self) -> list[StockItem]:
        return list(self._stock.values())

    def menu(self) -> list[MenuItem]:
        return list(self._menu.values())

    def low_stock_items(self) -> list[StockItem]:
        return [item for item in self._stock.values() if item.is_low()]

    # -------------------------------------------------------------------------
    # 3.3 Cooking: always check everything first, then deduct (atomic)
    # -------------------------------------------------------------------------
    def _deduct_atomically(self, needed: dict[str, float]) -> None:
        """Private helper: all-or-nothing stock deduction."""
        for name, amount in needed.items():                     # pass 1: check
            item = self.stock_item(name)
            if amount > item.quantity:
                raise InsufficientStockError(
                    f"Cannot cook: need {amount:g}{item.unit} of {name}, only {item.quantity:g} left.")
        for name, amount in needed.items():                     # pass 2: deduct
            self._stock[name].remove(amount)

    def prepare_order(self, items: list[tuple[MenuItem, int]]) -> None:
        """Cook an a la carte order: list of (MenuItem, quantity)."""
        needed: dict[str, float] = {}
        for dish, qty in items:
            for ingredient, per_plate in dish.recipe.items():
                needed[ingredient] = round(needed.get(ingredient, 0) + per_plate * qty, 3)
        self._deduct_atomically(needed)

    def prepare_buffet(self, headcount: int = 1) -> None:
        """Bulk-cook buffet food for `headcount` people (default argument)."""
        headcount = require_positive_int(headcount, "Headcount")
        needed = {name: round(qty * headcount, 3) for name, qty in self.BUFFET_PORTION_PER_HEAD.items()}
        self._deduct_atomically(needed)

    # -------------------------------------------------------------------------
    # 3.4 Restocking: any number of keyword arguments
    # -------------------------------------------------------------------------
    def restock(self, **quantities: float) -> None:
        """kitchen.restock(Rice=20, Milk=5) - also checks all names first."""
        for name in quantities:
            self.stock_item(name)              # raises NotFoundError if unknown
        for name, amount in quantities.items():
            self._stock[name].add(amount)
