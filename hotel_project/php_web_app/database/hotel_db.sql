-- =============================================================================
-- SAVANNAH LODGE HOTEL MANAGEMENT SYSTEM - MySQL DATABASE
-- BIT221 Internet Programming - Final Project
--
-- HOW TO IMPORT (XAMPP):
--   1. Start Apache and MySQL in the XAMPP Control Panel.
--   2. Open http://localhost/phpmyadmin
--   3. Click "Import", choose this file, click "Go".
--      (It creates the database `hotel_db` by itself.)
--
-- DEMO LOGINS:  manager / manager123      staff / staff123
--
-- DESIGN NOTES
--   * Every table uses InnoDB so we get FOREIGN KEYS and TRANSACTIONS
--     (a restaurant order either deducts ALL its stock or none of it).
--   * Money is DECIMAL(12,2), never FLOAT, to avoid rounding errors.
--   * Rooms and conference halls share ONE table `spaces` (column `type`),
--     mirroring the ReservableSpace class hierarchy in the Python version.
-- =============================================================================

DROP DATABASE IF EXISTS hotel_db;
CREATE DATABASE hotel_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE hotel_db;

-- =============================================================================
-- SECTION 1: USERS (staff and managers who log in)
-- =============================================================================
CREATE TABLE users (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(50)  NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,                 -- password_hash() output, never plain text
    full_name     VARCHAR(100) NOT NULL,
    role          ENUM('staff','manager') NOT NULL DEFAULT 'staff',
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- =============================================================================
-- SECTION 2: GUESTS (resident, day guest, corporate group)
-- =============================================================================
CREATE TABLE guests (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    full_name    VARCHAR(100) NOT NULL,
    phone        VARCHAR(15)  NOT NULL,
    id_number    VARCHAR(30)  NULL,                      -- residents only
    guest_type   ENUM('resident','day','corporate') NOT NULL,
    meal_plan    ENUM('Room Only','Bed & Breakfast','Half Board','Full Board') NULL,
    organisation VARCHAR(120) NULL,                      -- corporate groups only
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- =============================================================================
-- SECTION 3: SPACES (bedrooms + conference halls)
-- =============================================================================
CREATE TABLE spaces (
    id        INT AUTO_INCREMENT PRIMARY KEY,
    code      VARCHAR(10)  NOT NULL UNIQUE,
    name      VARCHAR(60)  NOT NULL,
    type      ENUM('standard','deluxe','suite','conference') NOT NULL,
    capacity  INT NOT NULL CHECK (capacity > 0),
    base_rate DECIMAL(12,2) NOT NULL CHECK (base_rate > 0), -- per night, or per hour for halls
    status    ENUM('available','occupied') NOT NULL DEFAULT 'available'
) ENGINE=InnoDB;

-- =============================================================================
-- SECTION 4: BILLING (one invoice -> many line items)
-- =============================================================================
CREATE TABLE invoices (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    guest_id   INT NOT NULL,
    title      VARCHAR(60) NOT NULL,                     -- Room Account, Walk-in Receipt ...
    status     ENUM('open','paid') NOT NULL DEFAULT 'open',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    paid_at    TIMESTAMP NULL,
    FOREIGN KEY (guest_id) REFERENCES guests(id)
) ENGINE=InnoDB;

CREATE TABLE invoice_items (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    invoice_id  INT NOT NULL,
    description VARCHAR(160) NOT NULL,
    amount      DECIMAL(12,2) NOT NULL CHECK (amount >= 0),
    FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE CASCADE   -- items die with invoice
) ENGINE=InnoDB;

-- =============================================================================
-- SECTION 5: ROOM BOOKINGS (check-in / check-out)
-- =============================================================================
CREATE TABLE room_bookings (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    guest_id     INT NOT NULL,
    space_id     INT NOT NULL,
    invoice_id   INT NOT NULL,
    nights       INT NOT NULL CHECK (nights > 0),
    room_cost    DECIMAL(12,2) NOT NULL,                 -- accommodation charge (for reports)
    status       ENUM('active','completed') NOT NULL DEFAULT 'active',
    check_in_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    check_out_at TIMESTAMP NULL,
    FOREIGN KEY (guest_id)   REFERENCES guests(id),
    FOREIGN KEY (space_id)   REFERENCES spaces(id),
    FOREIGN KEY (invoice_id) REFERENCES invoices(id)
) ENGINE=InnoDB;

-- =============================================================================
-- SECTION 6: KITCHEN (stock, menu, recipes, orders)
-- =============================================================================
CREATE TABLE stock_items (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(50) NOT NULL UNIQUE,
    unit          VARCHAR(10) NOT NULL,
    quantity      DECIMAL(10,3) NOT NULL CHECK (quantity >= 0),   -- can never go negative
    reorder_level DECIMAL(10,3) NOT NULL,
    unit_cost     DECIMAL(12,2) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE menu_items (
    id    INT AUTO_INCREMENT PRIMARY KEY,
    code  VARCHAR(5)  NOT NULL UNIQUE,
    name  VARCHAR(60) NOT NULL,
    price DECIMAL(12,2) NOT NULL CHECK (price > 0)
) ENGINE=InnoDB;

-- How much of each stock item ONE plate of a dish uses.
CREATE TABLE recipe_items (
    menu_item_id  INT NOT NULL,
    stock_item_id INT NOT NULL,
    qty_per_plate DECIMAL(10,3) NOT NULL,
    PRIMARY KEY (menu_item_id, stock_item_id),
    FOREIGN KEY (menu_item_id)  REFERENCES menu_items(id),
    FOREIGN KEY (stock_item_id) REFERENCES stock_items(id)
) ENGINE=InnoDB;

-- A la carte orders and buffet servings.
CREATE TABLE orders (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    guest_id    INT NOT NULL,
    invoice_id  INT NOT NULL,
    kind        ENUM('alacarte','buffet') NOT NULL,
    meal_window ENUM('Breakfast','Lunch','Dinner') NULL,  -- buffet only
    amount      DECIMAL(12,2) NOT NULL,
    served_on   DATE NOT NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    -- A resident can collect each buffet meal only once per day.
    -- (For a la carte rows meal_window is NULL, and NULLs never clash.)
    UNIQUE KEY uq_one_buffet_per_meal (guest_id, meal_window, served_on),
    FOREIGN KEY (guest_id)   REFERENCES guests(id),
    FOREIGN KEY (invoice_id) REFERENCES invoices(id)
) ENGINE=InnoDB;

CREATE TABLE order_items (
    order_id     INT NOT NULL,
    menu_item_id INT NOT NULL,
    qty          INT NOT NULL CHECK (qty > 0),
    unit_price   DECIMAL(12,2) NOT NULL,
    PRIMARY KEY (order_id, menu_item_id),
    FOREIGN KEY (order_id)     REFERENCES orders(id) ON DELETE CASCADE,
    FOREIGN KEY (menu_item_id) REFERENCES menu_items(id)
) ENGINE=InnoDB;

-- =============================================================================
-- SECTION 7: CONFERENCE BOOKINGS
-- =============================================================================
CREATE TABLE conference_bookings (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    guest_id   INT NOT NULL,                             -- a corporate guest
    space_id   INT NOT NULL,                             -- a conference hall
    invoice_id INT NOT NULL,
    attendees  INT NOT NULL,
    hours      INT NOT NULL CHECK (hours > 0),
    equipment  VARCHAR(120) NULL,
    catering   TINYINT(1) NOT NULL DEFAULT 1,
    status     ENUM('active','completed') NOT NULL DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (guest_id)   REFERENCES guests(id),
    FOREIGN KEY (space_id)   REFERENCES spaces(id),
    FOREIGN KEY (invoice_id) REFERENCES invoices(id)
) ENGINE=InnoDB;

-- =============================================================================
-- SECTION 8: FLEET AND TRIPS
-- =============================================================================
CREATE TABLE vehicles (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    plate       VARCHAR(12) NOT NULL UNIQUE,
    model       VARCHAR(60) NOT NULL,
    type        ENUM('saloon','tour_van','shuttle_bus','utility') NOT NULL,
    capacity    INT NOT NULL,
    rate_per_km DECIMAL(8,2) NOT NULL,
    status      ENUM('available','on_trip') NOT NULL DEFAULT 'available'
) ENGINE=InnoDB;

CREATE TABLE trips (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    guest_id    INT NOT NULL,
    vehicle_id  INT NOT NULL,
    invoice_id  INT NOT NULL,
    destination VARCHAR(60) NOT NULL,
    passengers  INT NOT NULL,
    distance_km DECIMAL(8,1) NOT NULL,
    days        INT NOT NULL DEFAULT 1,
    cost        DECIMAL(12,2) NOT NULL,
    status      ENUM('active','completed') NOT NULL DEFAULT 'active',
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (guest_id)   REFERENCES guests(id),
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(id),
    FOREIGN KEY (invoice_id) REFERENCES invoices(id)
) ENGINE=InnoDB;

-- =============================================================================
-- SECTION 9: SUPPLIERS AND STOCK REPLENISHMENT
-- =============================================================================
CREATE TABLE suppliers (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    code         VARCHAR(5)  NOT NULL UNIQUE,
    name         VARCHAR(80) NOT NULL,
    phone        VARCHAR(15) NOT NULL,
    delivery_fee DECIMAL(12,2) NOT NULL DEFAULT 0        -- 0 = we collect with our pickup
) ENGINE=InnoDB;

CREATE TABLE restock_orders (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    supplier_id INT NOT NULL,
    method      ENUM('supplier','pickup') NOT NULL,      -- supplier delivers OR hotel pickup collects
    vehicle_id  INT NULL,                                -- the pickup, if method = 'pickup'
    distance_km DECIMAL(8,1) NULL,
    total_cost  DECIMAL(12,2) NOT NULL,
    status      ENUM('pending','delivered') NOT NULL DEFAULT 'pending',
    created_by  INT NOT NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (supplier_id) REFERENCES suppliers(id),
    FOREIGN KEY (vehicle_id)  REFERENCES vehicles(id),
    FOREIGN KEY (created_by)  REFERENCES users(id)
) ENGINE=InnoDB;

CREATE TABLE restock_items (
    order_id      INT NOT NULL,
    stock_item_id INT NOT NULL,
    qty           DECIMAL(10,3) NOT NULL CHECK (qty > 0),
    PRIMARY KEY (order_id, stock_item_id),
    FOREIGN KEY (order_id)      REFERENCES restock_orders(id) ON DELETE CASCADE,
    FOREIGN KEY (stock_item_id) REFERENCES stock_items(id)
) ENGINE=InnoDB;

-- =============================================================================
-- SECTION 10: DEMO DATA (same hotel as the Python version)
-- =============================================================================
INSERT INTO users (username, password_hash, full_name, role) VALUES
('manager', '$2y$10$s7zWDqaBZgG8l2zujotEYurOIkxIKurkHEtNcIOLAdAMx06n8K7Tm', 'Grace Wanjiku', 'manager'),
('staff',   '$2y$10$wjWfJIO5FyeLmsnhaqKDTOpZe4/DKOO1rH5/nFrEECsnlvORzBx66', 'Brian Otieno',  'staff');

INSERT INTO spaces (code, name, type, capacity, base_rate) VALUES
('101', 'Standard Room 101', 'standard', 2, 6500),
('102', 'Standard Room 102', 'standard', 2, 6500),
('103', 'Standard Room 103', 'standard', 2, 6500),
('201', 'Deluxe Room 201',   'deluxe',   3, 9500),
('202', 'Deluxe Room 202',   'deluxe',   3, 9500),
('301', 'Executive Suite 301', 'suite',  4, 18000),
('CONF-A', 'Acacia Hall',      'conference', 120, 8000),
('CONF-B', 'Baobab Boardroom', 'conference', 20,  3500);

INSERT INTO stock_items (name, unit, quantity, reorder_level, unit_cost) VALUES
('Beef', 'kg', 15, 5, 750),
('Chicken', 'kg', 30, 8, 550),
('Tilapia', 'pcs', 20, 6, 400),
('Rice', 'kg', 40, 10, 180),
('Flour', 'kg', 25, 8, 120),
('Vegetables', 'kg', 20, 6, 100),
('Potatoes', 'kg', 30, 8, 90),
('Milk', 'litres', 20, 5, 70);

INSERT INTO menu_items (code, name, price) VALUES
('M01', 'Grilled Beef Steak & Chips', 1450),
('M02', 'Chicken Biryani', 1100),
('M03', 'Whole Fried Tilapia & Ugali', 1300),
('M04', 'Vegetable Curry & Chapati', 850),
('M05', 'Masala Tea (pot)', 300);

-- Recipes: (dish, ingredient, amount per plate). Sub-queries keep ids readable.
INSERT INTO recipe_items (menu_item_id, stock_item_id, qty_per_plate)
SELECT m.id, s.id, r.qty FROM (
    SELECT 'M01' AS code, 'Beef' AS item, 0.300 AS qty UNION ALL
    SELECT 'M01', 'Potatoes', 0.250 UNION ALL
    SELECT 'M02', 'Chicken', 0.250 UNION ALL
    SELECT 'M02', 'Rice', 0.200 UNION ALL
    SELECT 'M03', 'Tilapia', 1.000 UNION ALL
    SELECT 'M03', 'Flour', 0.200 UNION ALL
    SELECT 'M03', 'Vegetables', 0.100 UNION ALL
    SELECT 'M04', 'Vegetables', 0.300 UNION ALL
    SELECT 'M04', 'Flour', 0.150 UNION ALL
    SELECT 'M05', 'Milk', 0.400
) r
JOIN menu_items m ON m.code = r.code
JOIN stock_items s ON s.name = r.item;

INSERT INTO vehicles (plate, model, type, capacity, rate_per_km) VALUES
('KDA 101A', 'Toyota Axio',             'saloon',      4,  60),
('KDB 202B', 'Land Cruiser Safari Van', 'tour_van',    7,  120),
('KDC 303C', 'Isuzu 33-Seater Bus',     'shuttle_bus', 33, 150),
('KDD 404D', 'Toyota Hilux Pickup',     'utility',     2,  40);

INSERT INTO suppliers (code, name, phone, delivery_fee) VALUES
('S1', 'Fresh Farm Produce Ltd', '0711000111', 1500),
('S2', 'Highlands Meat & Dairy', '0722000222', 2500),
('S3', 'Wakulima Market (cash)', '0733000333', 0);
