"""
models/billing.py
=================
Invoices and the line items on them.

OOP CONCEPTS SHOWN IN THIS FILE
    * Composition   - an Invoice OWNS its LineItem objects. They are created
                      inside the invoice and have no meaning without it.
    * Aggregation   - an Invoice only REFERENCES its Guest; the guest existed
                      before the invoice and lives on after it.
    * Method overloading approaches (Python has no true overloading):
        - add_charge() uses functools.singledispatchmethod ("dispatch
          technique"): it behaves differently when given a LineItem object
          versus a plain text description.
        - add_charges(*items) uses a variable-length argument list.
        - pay(amount=None) uses a default argument.
    * Encapsulation - the list of line items is private; outside code gets a
                      read-only tuple copy and can only add items through
                      methods that validate them.
"""

from __future__ import annotations

from datetime import datetime
from functools import singledispatchmethod

from utils.exceptions import ValidationError
from utils.validators import require_non_negative, require_text

# Kenyan VAT rate applied to every invoice total.
VAT_RATE = 0.16


# =============================================================================
# SECTION 1: LINE ITEM (one row on an invoice)
# =============================================================================
class LineItem:
    """One charge, e.g. 'Deluxe Room x 3 nights  KES 27,000'."""

    def __init__(self, description: str, amount: float) -> None:
        self._description = require_text(description, "Description")
        self._amount = round(require_non_negative(amount, "Amount"), 2)

    @property
    def description(self) -> str:
        return self._description

    @property
    def amount(self) -> float:
        return self._amount

    def __str__(self) -> str:
        return f"{self._description:<45} KES {self._amount:>12,.2f}"

    def __repr__(self) -> str:
        return f"LineItem({self._description!r}, {self._amount})"


# =============================================================================
# SECTION 2: INVOICE
# =============================================================================
class Invoice:
    """A bill for one guest. Owns its line items (composition)."""

    _next_number: int = 1001                   # class variable -> INV-1001, ...

    def __init__(self, guest, title: str = "Guest Bill") -> None:
        self._number = f"INV-{Invoice._next_number}"
        Invoice._next_number += 1
        self._guest = guest                    # aggregation: just a reference
        self._title = title
        self._items: list[LineItem] = []       # composition: created & owned here
        self._paid_amount = 0.0
        self._created = datetime.now()

    # ---- Read-only properties ---------------------------------------------
    @property
    def number(self) -> str:
        return self._number

    @property
    def guest(self):
        return self._guest

    @property
    def items(self) -> tuple[LineItem, ...]:
        """A tuple copy, so nobody can secretly delete a charge."""
        return tuple(self._items)

    # -------------------------------------------------------------------------
    # 2.1 OVERLOADING VIA SINGLE DISPATCH
    #     add_charge(LineItem)            -> add that object
    #     add_charge("Spa", 2500)         -> build a LineItem first
    # -------------------------------------------------------------------------
    @singledispatchmethod
    def add_charge(self, charge, amount: float | None = None) -> LineItem:
        raise ValidationError(f"Cannot add a charge of type {type(charge).__name__}.")

    @add_charge.register(LineItem)
    def _(self, charge: LineItem, amount: float | None = None) -> LineItem:
        self._items.append(charge)
        return charge

    @add_charge.register(str)
    def _(self, charge: str, amount: float | None = None) -> LineItem:
        if amount is None:
            raise ValidationError("An amount is required when the charge is given as text.")
        return self.add_charge(LineItem(charge, amount))   # re-dispatch to LineItem version

    # -------------------------------------------------------------------------
    # 2.2 OVERLOADING VIA VARIABLE-LENGTH ARGUMENTS
    #     add_charges(("Laundry", 800), ("Spa", 3000), ...)
    # -------------------------------------------------------------------------
    def add_charges(self, *charges: tuple[str, float]) -> None:
        for description, amount in charges:
            self.add_charge(description, amount)

    # -------------------------------------------------------------------------
    # 2.3 Totals
    # -------------------------------------------------------------------------
    def subtotal(self) -> float:
        return round(sum(item.amount for item in self._items), 2)

    def vat(self) -> float:
        return round(self.subtotal() * VAT_RATE, 2)

    def total(self) -> float:
        return round(self.subtotal() + self.vat(), 2)

    def balance(self) -> float:
        return round(self.total() - self._paid_amount, 2)

    def is_paid(self) -> bool:
        return self.balance() <= 0

    # -------------------------------------------------------------------------
    # 2.4 Payment (default argument = "pay everything that is owed")
    # -------------------------------------------------------------------------
    def pay(self, amount: float | None = None) -> float:
        """Record a payment and return the remaining balance."""
        amount = self.balance() if amount is None else require_non_negative(amount, "Payment")
        if amount > self.balance():
            raise ValidationError(f"Payment exceeds balance of KES {self.balance():,.2f}.")
        self._paid_amount = round(self._paid_amount + amount, 2)
        return self.balance()

    # -------------------------------------------------------------------------
    # 2.5 Printing
    # -------------------------------------------------------------------------
    def __str__(self) -> str:
        lines = [
            "=" * 64,
            f"SAVANNAH LODGE  |  {self._title}  |  {self._number}",
            f"Guest: {self._guest}",
            f"Date : {self._created:%d %b %Y %H:%M}",
            "-" * 64,
            *(str(item) for item in self._items),
            "-" * 64,
            f"{'Subtotal':<45} KES {self.subtotal():>12,.2f}",
            f"{'VAT 16%':<45} KES {self.vat():>12,.2f}",
            f"{'TOTAL':<45} KES {self.total():>12,.2f}",
            f"{'Balance due':<45} KES {self.balance():>12,.2f}",
            "=" * 64,
        ]
        return "\n".join(lines)
