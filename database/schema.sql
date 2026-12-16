-- BASQA information system: database schema (SQLite)
-- 11 tables: the 8 tables of the Part 2 ERD, staff and waitlist (endterm), and suppliers (final exam: supply chain).
-- Production would run the same schema on PostgreSQL.

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS waitlist;
DROP TABLE IF EXISTS staff;
DROP TABLE IF EXISTS notifications;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS inventory;
DROP TABLE IF EXISTS locations;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS drops;
DROP TABLE IF EXISTS suppliers;
DROP TABLE IF EXISTS customers;

-- CRM: one row per buyer
CREATE TABLE customers (
    customer_id    INTEGER PRIMARY KEY,
    full_name      TEXT    NOT NULL,
    phone          TEXT    NOT NULL UNIQUE,     -- WhatsApp number, used for notifications
    email          TEXT,
    city           TEXT    NOT NULL,
    created_at     TEXT    NOT NULL,            -- ISO date-time
    loyalty_points INTEGER NOT NULL DEFAULT 0,  -- 1 point per 100 KZT of delivered orders
    loyalty_level  TEXT    NOT NULL DEFAULT 'Bronze'
                   CHECK (loyalty_level IN ('Bronze', 'Silver', 'Gold')),
    login          TEXT    UNIQUE,              -- optional customer account (role "customer")
    password_hash  TEXT                         -- salted hash, never the password itself
);

-- Supply chain: who makes or delivers what, and how long it takes
CREATE TABLE suppliers (
    supplier_id    INTEGER PRIMARY KEY,
    name           TEXT    NOT NULL UNIQUE,
    supplies       TEXT    NOT NULL,            -- what they provide, e.g. "Hoodies, sweatshirts"
    country        TEXT    NOT NULL,
    city           TEXT    NOT NULL,
    lead_time_days INTEGER NOT NULL CHECK (lead_time_days > 0),
    contact        TEXT    NOT NULL             -- made-up demo contact
);

-- Limited collections ("drops")
CREATE TABLE drops (
    drop_id      INTEGER PRIMARY KEY,
    name         TEXT NOT NULL UNIQUE,
    release_date TEXT NOT NULL
);

CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    drop_id    INTEGER NOT NULL REFERENCES drops(drop_id),
    name       TEXT    NOT NULL,
    category   TEXT    NOT NULL,   -- T-shirt, Hoodie, Sweatshirt, Pants, Cap, Bomber, Bottle
    price      INTEGER NOT NULL CHECK (price > 0),  -- KZT
    supplier_id INTEGER REFERENCES suppliers(supplier_id)   -- who produces this item
);

-- Where stock is kept
CREATE TABLE locations (
    location_id   INTEGER PRIMARY KEY,
    name          TEXT NOT NULL UNIQUE,
    location_type TEXT NOT NULL CHECK (location_type IN ('Warehouse', 'Pickup point', 'Pop-up'))
);

-- SCM: stock per product, size and location
-- quantity = units physically on hand, reserved = units held for unshipped orders
-- available = quantity - reserved
CREATE TABLE inventory (
    inventory_id INTEGER PRIMARY KEY,
    product_id   INTEGER NOT NULL REFERENCES products(product_id),
    size         TEXT    NOT NULL,  -- XS, S, M, L, XL, XXL or ONE (caps, bottles)
    location_id  INTEGER NOT NULL REFERENCES locations(location_id),
    quantity     INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    reserved     INTEGER NOT NULL DEFAULT 0 CHECK (reserved >= 0),
    CHECK (reserved <= quantity),
    UNIQUE (product_id, size, location_id)
);

-- TPS: one row per order; timestamps give the processing-time KPI
CREATE TABLE orders (
    order_id      INTEGER PRIMARY KEY,
    customer_id   INTEGER NOT NULL REFERENCES customers(customer_id),
    channel       TEXT    NOT NULL CHECK (channel IN ('Website', 'Instagram', 'WhatsApp', 'B2B', 'Pop-up')),
    delivery_type TEXT    NOT NULL CHECK (delivery_type IN ('Courier', 'Pickup')),
    status        TEXT    NOT NULL DEFAULT 'New'
                  CHECK (status IN ('New', 'Confirmed', 'Packed', 'Shipped', 'Ready for pickup', 'Delivered', 'Cancelled')),
    total_amount  INTEGER NOT NULL DEFAULT 0,   -- after the promo discount
    discount_pct  INTEGER NOT NULL DEFAULT 0,   -- CRM promo applied at checkout (0 = none)
    promo         TEXT,                         -- e.g. "Gold members -10%"
    created_at    TEXT    NOT NULL,
    confirmed_at  TEXT,
    packed_at     TEXT,
    shipped_at    TEXT,   -- shipped to courier or ready for pickup
    delivered_at  TEXT,
    cancelled_at  TEXT
);

CREATE TABLE order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id      INTEGER NOT NULL REFERENCES orders(order_id),
    product_id    INTEGER NOT NULL REFERENCES products(product_id),
    size          TEXT    NOT NULL,
    location_id   INTEGER NOT NULL REFERENCES locations(location_id),
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    unit_price    INTEGER NOT NULL
);

-- Log of every automatic status message sent to the customer (FR-3)
CREATE TABLE notifications (
    notification_id INTEGER PRIMARY KEY,
    order_id        INTEGER NOT NULL REFERENCES orders(order_id),
    status          TEXT    NOT NULL,
    channel         TEXT    NOT NULL CHECK (channel IN ('WhatsApp', 'Email')),
    message         TEXT    NOT NULL,
    sent_at         TEXT    NOT NULL
);

-- Staff accounts with roles (NFR-2). Passwords are stored only as salted hashes.
CREATE TABLE staff (
    staff_id      INTEGER PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE,
    role          TEXT NOT NULL CHECK (role IN ('manager', 'staff')),   -- customers log in from the customers table
    password_hash TEXT NOT NULL
);

-- Customers who asked to be told when a sold-out size is back (FR-4)
CREATE TABLE waitlist (
    waitlist_id  INTEGER PRIMARY KEY,
    customer_id  INTEGER NOT NULL REFERENCES customers(customer_id),
    product_id   INTEGER NOT NULL REFERENCES products(product_id),
    size         TEXT    NOT NULL,
    created_at   TEXT    NOT NULL,
    notified_at  TEXT    -- filled when the size is back in stock
);

CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_orders_created  ON orders(created_at);
CREATE INDEX idx_items_order     ON order_items(order_id);
CREATE INDEX idx_notif_order     ON notifications(order_id);
