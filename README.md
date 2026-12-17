# Savannah Lodge – Hotel Management System

One hotel, built twice, for two final projects:

| Folder | Course | Technology |
|---|---|---|
| `python_oop_app/` | **BIT223 – Object Oriented Programming I** | Python 3.8+ (no extra libraries), console app |
| `php_web_app/` | **BIT221 – Internet Programming / DIT142** | HTML, CSS, JavaScript, PHP 8, MySQL, XAMPP |

Both versions run the same (fictional) lodge outside Nairobi, with the same rooms, menu, fleet, prices and rules, so one explanation covers both. The PHP classes (`Space`, `Vehicle`) copy the Python class design.

---

## 1. The problem

A mid-sized safari lodge handles several services at once:

* **Rooms:** Standard, Deluxe and Suite, each priced differently, with meal plans.
* **Two ways of eating:** a **buffet** in the Dining Hall for resident (sleep-in) guests, and **à la carte** orders in the Restaurant for anyone. Both are served by one kitchen.
* **Conference halls** hired by corporate groups, with equipment and catering.
* **A fleet** of a saloon car, a safari van and a bus for game drives, hikes and team-building trips.
* **Kitchen stock** that must not run out. Stock arrives either by **supplier delivery** or by the hotel's own **pickup**.
* **Staff vs. manager** access.

Paper records and spreadsheets cause common problems: double-booked rooms, food served when ingredients have run out, resident charges lost before check-out, and nobody knowing what stock is low.

**Intended users:** receptionists, waiters/restaurant staff, transport desk, and managers.

**Objectives**

1. Check guests in and out, with room-specific pricing and one running room bill.
2. Serve buffet meals (free when the meal plan includes them) and à la carte orders. Each order deducts its ingredients from stock, all or nothing.
3. Book conference halls and vehicles, enforcing capacity and availability.
4. Re-order stock by supplier delivery or hotel pickup, with low-stock alerts.
5. Restrict rates, restocking and revenue reports to managers.

---

## 2. Running the Python version (BIT223)

Requires Python 3.8 or newer. Nothing to install.

```bash
cd python_oop_app
python main.py                              # the application
python -m unittest discover -s tests -v     # 19 automated tests
```

Logins: `manager / manager123` (full menu) and `staff / staff123` (no rates, restocking or reports).

Data is kept in memory, so it resets when the program closes. The PHP version is the one that saves to a database.

## 3. Running the web version (BIT221) in XAMPP

1. Copy the `php_web_app` folder into `C:\xampp\htdocs\` and rename it `savannah` (any name works).
2. Start **Apache** and **MySQL** in the XAMPP Control Panel.
3. Open <http://localhost/phpmyadmin>, click **Import**, choose `php_web_app/database/hotel_db.sql`, then **Go**. This creates the `hotel_db` database with demo data.
4. Visit <http://localhost/savannah/> and log in with `manager / manager123` or `staff / staff123`.

If your MySQL root user has a password, put it in `php_web_app/includes/config.php`. Requires PHP 8.0+ (any XAMPP from 2021 onward).

---

## 4. Feature map

| Feature | Python | Web |
|---|---|---|
| Login, staff vs manager menus | ✔ | ✔ |
| Room board, check-in with live price, check-out | ✔ | ✔ (live quote via JavaScript `fetch`) |
| Meal plans, buffet (once per meal per day) | ✔ | ✔ (enforced by a UNIQUE key) |
| À la carte orders that deduct stock all-or-nothing | ✔ | ✔ (MySQL transaction + row locks) |
| Charge to room for residents, receipt for day guests | ✔ | ✔ |
| Conference halls: capacity, equipment, catering | ✔ | ✔ |
| Vehicle trips: per-type pricing, seats, availability | ✔ | ✔ |
| Restock by supplier delivery or hotel pickup | ✔ | ✔ |
| Low-stock alerts | ✔ | ✔ |
| Invoices with 16% VAT, payment | ✔ | ✔ (printable) |
| Dining table reservations (Dining Hall residents only) | ✔ | – |
| Revenue report (manager) | ✔ | ✔ (dashboard) |

---

## 5. Where each OOP concept is in the Python code

| Concept | Where to point the examiner |
|---|---|
| **Classes & objects** | 30+ classes in `models/`. `services/seed.py` creates the objects, and `Hotel` makes them interact. |
| **Encapsulation** | `_attributes` + `@property`, with validated setters: `ReservableSpace.base_rate` rejects ≤ 0, `Person.phone` checks the format. `StockItem.quantity` changes only via `add()`/`remove()`. `Invoice.items` returns a read-only tuple. |
| **Data hiding (strong)** | `User.__password_hash`: name-mangled, salted PBKDF2, readable only through `verify_password()`. |
| **Abstraction** | ABCs: `Person`, `Guest`, `User`, `ReservableSpace`, `Booking`, `MealService`, `DiningTable`, `Vehicle`, `ReplenishmentOrder`. `Hotel` is a facade that hides the details. |
| **Inheritance + `super()`** | `ManagerUser → StaffUser → User → Person` (multi-level); `Suite → AccommodationRoom → ReservableSpace`. Every constructor calls `super().__init__()`. |
| **Composition** | `Hotel` owns `Kitchen`, rooms, tables and fleet. `Kitchen` owns `StockItem`/`MenuItem`. `RoomBooking` creates its own `Invoice`. `Invoice` owns its `LineItem`s. |
| **Aggregation** | A `Booking` references a `Guest`. `TripBooking` references a `Vehicle`. `HotelPickupOrder` references the `UtilityPickup`. None of these is destroyed with the booking. |
| **Polymorphism / overriding / dynamic binding** | `calculate_cost()` (4 room types), `calculate_trip_cost()` (4 vehicles), `serve()` (buffet vs à la carte), `can_seat()`, `total_cost()` in `revenue_report()`, `menu_options()` (staff vs manager menu). |
| **Overloading approaches** | Dispatch: `Invoice.add_charge` and `Hotel.find_guest` use `@singledispatchmethod`. Default arguments: `pay(amount=None)`, `search_rooms(kind=None, max_rate=None, ...)`. `*args`: `ALaCarteOrder(guest, *items)`, `book_conference(..., *equipment, catering=True)`. `**kwargs`: `Kitchen.restock(**qty)`. |
| **Constructors & lifecycle** | Validation in `__init__`. Class counters give ids (`Guest._next_id`, `Booking._counter`, `INV-1001`). Booking states go Active → Completed. `ShiftSession` is a context manager (`__enter__`/`__exit__`). `__str__`/`__repr__` are defined throughout. |
| **Error handling** | `utils/exceptions.py` holds a hierarchy of 10 custom exceptions, all caught by a single `except HotelSystemError` in `main.py`. |
| **Testing** | `tests/test_hotel_system.py`: 19 `unittest` tests grouped by concept. |

## 6. Where each web technology is used (BIT221)

| Technology | Where |
|---|---|
| **HTML** | Semantic pages (`header`, `nav`, `main`, `section`, `table`, forms with labels) in every `.php` page |
| **CSS** | `assets/css/style.css`: design tokens (style adapted from laliste.com, see section 10), local `@font-face` fonts, CSS grid/flex, responsive breakpoints (phone nav menu), print styles for invoices |
| **JavaScript** | `assets/js/app.js`: form validation, show/hide guest fields, live price quotes (`fetch` → `api/quote.php` → JSON), order running total, confirm dialogs, table search |
| **PHP** | Pages + `classes/` (Database singleton, Auth, Billing, Kitchen, Space and Vehicle class families) + `includes/` (bootstrap, header/footer) |
| **MySQL** | `database/hotel_db.sql`: 17 InnoDB tables, foreign keys, CHECK and UNIQUE constraints, transactions with `SELECT … FOR UPDATE` |
| **Security** | `password_hash`/`password_verify`, prepared statements everywhere, CSRF tokens on every form, `htmlspecialchars` on all output, session id regenerated at login, role checks on the server |

---

## 7. Folder structure

```
hotel_project/
├── python_oop_app/            BIT223
│   ├── main.py                console UI (ConsoleApp class)
│   ├── models/                person, guests, users, spaces, bookings, billing,
│   │                          kitchen, dining, vehicles, supply
│   ├── services/              hotel.py (facade), auth.py, seed.py (demo data)
│   ├── utils/                 exceptions.py, validators.py
│   └── tests/                 test_hotel_system.py
├── php_web_app/               BIT221
│   ├── index.php … invoices.php   pages
│   ├── api/quote.php          JSON price quotes for JavaScript
│   ├── classes/               Database, Auth, Billing, Kitchen, Space, Vehicle
│   ├── includes/              config, bootstrap, header, footer
│   ├── assets/css, assets/js, assets/fonts
│   └── database/hotel_db.sql
├── docs/
│   ├── Savannah_Lodge_Exam_Study_Guide.docx   study guide for both exams
│   ├── uml_class_diagram.png / .svg / .dot
│   └── screenshots/
└── slides/Savannah_Lodge_Presentation.pptx
```

## 8. Putting it on GitHub

Each course asks for a repository. The simplest setup is one repository per course, with this README in both.

```bash
cd hotel_project
git init
git add .
git commit -m "Savannah Lodge hotel management system"
git branch -M main
git remote add origin https://github.com/<your-username>/savannah-lodge.git
git push -u origin main
```

The BIT221 panel looks for **evidence of development** in the commit history. Commit as you study and change parts of the code, not just once at the end.

## 9. Preparing for the defence (both panels may ask you to change code live)

Practise these small modifications until each takes under 5 minutes:

1. **Add a "Presidential Suite" with a 20% surcharge.** Python: subclass `Suite` and override `calculate_cost()`, then add it in `seed.py`. PHP: add `'presidential'` to the `type` ENUM and a class in `Space.php`.
2. **Add a "HeadChef" role that can restock but not change rates.** Subclass `StaffUser` and override `permissions()` to add `"restock"` and `"receive_delivery"`.
3. **Change VAT or the buffet price.** Python: `VAT_RATE` in `models/billing.py`, `BUFFET_PRICE` in `models/dining.py`. PHP: `includes/config.php`.
4. **Add a new destination or menu dish.** Python: `TripBooking.DESTINATIONS` / `seed.py`. PHP: `DESTINATIONS` in `transport.php`, and an `INSERT` into `menu_items` + `recipe_items`.

Be ready to answer:

* "Why is `Room` abstract?"
* "What is the difference between composition and aggregation here?"
* "Where is dynamic binding?"
* "Why check all ingredients before deducting any?"
* "Why validate in PHP if JavaScript already validates?"
* "Why prepared statements?"

## 10. Design credit

The look of the web app and of the slides (warm off-white background, near-black text, gold serif-italic accents, pill-shaped buttons and rounded white cards) is adapted from the **La Liste** restaurant guide website: <https://www.laliste.com/>. Only the visual style was used as a reference. The CSS was written from scratch, and no logos, images, text or code were copied from that site. The credit also appears in the web app footer, at the top of `php_web_app/assets/css/style.css`, and on the slides.

The fonts (Inter Tight, Instrument Serif and Manrope) are free fonts under the SIL Open Font License. They are bundled in `php_web_app/assets/fonts/` with their licence (`OFL.txt`), so the app works offline. The slides use Arial, Calibri and Cambria, which ship with PowerPoint.

## 11. Acknowledgement of AI assistance

Both course guidelines allow AI tools as development aids, as long as significant use is acknowledged and the student can explain every part. The system design was explored with Google Gemini, and the code, documentation and slides were drafted with Anthropic's Claude. All code has been read, run and tested, and is commented so that each part can be explained and modified during the defence.

