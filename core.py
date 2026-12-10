"""Business logic of the BASQA system.

Both the Streamlit app (app.py) and the data generator (database/seed.py)
use these functions, so historical data and live demo orders follow the
same rules:

* create_order   - FR-1: save an order, check and reserve stock by size (FR-4)
* change_status  - FR-2 + FR-3: move an order along its workflow and log
                   an automatic WhatsApp / email message
* loyalty        - FR-5: points and level are updated when an order is delivered
* login          - NFR-2: staff accounts with roles, salted password hashes
* track_order    - customers check their order with order number + phone
* waitlist       - FR-4: customers wait for a sold-out size, receive_stock tells them
"""

import hashlib
import hmac
import re
import secrets
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "database" / "basqa.db"
SCHEMA_PATH = ROOT / "database" / "schema.sql"

SIZES = ["XS", "S", "M", "L", "XL", "XXL"]
CHANNELS = ["Website", "Instagram", "WhatsApp", "B2B", "Pop-up"]

# Allowed next statuses for each status (the TO-BE process from Part 2)
WORKFLOW = {
    "New": ["Confirmed", "Cancelled"],
    "Confirmed": ["Packed", "Cancelled"],
    "Packed": ["Shipped", "Ready for pickup", "Cancelled"],
    "Shipped": ["Delivered"],
    "Ready for pickup": ["Delivered"],
    "Delivered": [],
    "Cancelled": [],
}

# Which timestamp column each status fills in
STATUS_TIME_COLUMN = {
    "Confirmed": "confirmed_at",
    "Packed": "packed_at",
    "Shipped": "shipped_at",
    "Ready for pickup": "shipped_at",
    "Delivered": "delivered_at",
    "Cancelled": "cancelled_at",
}

MESSAGES = {
    "New": "BASQA: thank you! Order #{id} is received and paid. We will confirm it shortly.",
    "Confirmed": "BASQA: order #{id} is confirmed. Your sizes are reserved for you.",
    "Packed": "BASQA: order #{id} is packed.",
    "Shipped": "BASQA: order #{id} is on its way with the courier.",
    "Ready for pickup": "BASQA: order #{id} is ready for pickup at Zheltoksan 168A, 11:00-22:00.",
    "Delivered": "BASQA: order #{id} is delivered. You earned {points} loyalty points!",
    "Cancelled": "BASQA: order #{id} is cancelled. The refund will arrive in 1-3 days.",
}

# Loyalty: 1 point per 100 KZT; level by total spent on delivered orders
POINTS_PER_KZT = 1 / 100
LEVELS = [(150_000, "Gold"), (50_000, "Silver"), (0, "Bronze")]


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def connect(path: Path | None = None) -> sqlite3.Connection:
    # DB_PATH is read at call time, so tests can point the app at a copy of the database
    conn = sqlite3.connect(path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


class OutOfStock(Exception):
    pass


def available(conn, product_id: int, size: str, location_id: int) -> int:
    row = conn.execute(
        "SELECT quantity - reserved FROM inventory WHERE product_id=? AND size=? AND location_id=?",
        (product_id, size, location_id),
    ).fetchone()
    return row[0] if row else 0


def create_order(conn, customer_id, channel, delivery_type, items, at=None, notify_channel="WhatsApp"):
    """Save a paid order and reserve its stock.

    items: list of dicts {product_id, size, location_id, quantity}
    Raises OutOfStock (and saves nothing) if any size is not available.
    """
    at = at or now()
    # 1. check every line first, so a sold-out size never becomes a paid order
    for it in items:
        if available(conn, it["product_id"], it["size"], it["location_id"]) < it["quantity"]:
            name = conn.execute("SELECT name FROM products WHERE product_id=?", (it["product_id"],)).fetchone()[0]
            raise OutOfStock(f"{name}, size {it['size']} is out of stock at this location")

    # 2. save order + items and reserve stock in one transaction
    with conn:
        cur = conn.execute(
            "INSERT INTO orders (customer_id, channel, delivery_type, status, created_at) VALUES (?,?,?,?,?)",
            (customer_id, channel, delivery_type, "New", at),
        )
        order_id = cur.lastrowid
        total = 0
        for it in items:
            price = conn.execute("SELECT price FROM products WHERE product_id=?", (it["product_id"],)).fetchone()[0]
            conn.execute(
                "INSERT INTO order_items (order_id, product_id, size, location_id, quantity, unit_price) VALUES (?,?,?,?,?,?)",
                (order_id, it["product_id"], it["size"], it["location_id"], it["quantity"], price),
            )
            conn.execute(
                "UPDATE inventory SET reserved = reserved + ? WHERE product_id=? AND size=? AND location_id=?",
                (it["quantity"], it["product_id"], it["size"], it["location_id"]),
            )
            total += price * it["quantity"]
        conn.execute("UPDATE orders SET total_amount=? WHERE order_id=?", (total, order_id))
        _notify(conn, order_id, "New", at, notify_channel)
    return order_id


def change_status(conn, order_id, new_status, at=None, notify_channel="WhatsApp"):
    """Move an order to its next status, update stock and loyalty, log a message."""
    at = at or now()
    order = conn.execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()
    if order is None:
        raise ValueError(f"Order {order_id} not found")
    if new_status not in WORKFLOW[order["status"]]:
        raise ValueError(f"Cannot move order from {order['status']} to {new_status}")

    items = conn.execute("SELECT * FROM order_items WHERE order_id=?", (order_id,)).fetchall()
    with conn:
        conn.execute(
            f"UPDATE orders SET status=?, {STATUS_TIME_COLUMN[new_status]}=? WHERE order_id=?",
            (new_status, at, order_id),
        )
        for it in items:
            where = (it["product_id"], it["size"], it["location_id"])
            if new_status in ("Shipped", "Ready for pickup"):
                # goods leave the shelf: the reservation becomes a real sale
                conn.execute(
                    "UPDATE inventory SET quantity = quantity - ?, reserved = reserved - ? "
                    "WHERE product_id=? AND size=? AND location_id=?",
                    (it["quantity"], it["quantity"], *where))
            elif new_status == "Cancelled" and order["status"] in ("New", "Confirmed", "Packed"):
                # release the reservation: the size becomes available again
                conn.execute(
                    "UPDATE inventory SET reserved = reserved - ? "
                    "WHERE product_id=? AND size=? AND location_id=?",
                    (it["quantity"], *where))
        points = 0
        if new_status == "Delivered":
            points = _add_loyalty(conn, order["customer_id"], order["total_amount"])
        _notify(conn, order_id, new_status, at, notify_channel, points)


def _add_loyalty(conn, customer_id, amount) -> int:
    points = int(amount * POINTS_PER_KZT)
    spent = conn.execute(
        "SELECT COALESCE(SUM(total_amount),0) FROM orders WHERE customer_id=? AND status='Delivered'",
        (customer_id,),
    ).fetchone()[0]
    level = next(name for threshold, name in LEVELS if spent >= threshold)
    conn.execute(
        "UPDATE customers SET loyalty_points = loyalty_points + ?, loyalty_level=? WHERE customer_id=?",
        (points, level, customer_id),
    )
    return points


def _notify(conn, order_id, status, at, channel, points=0):
    """In the prototype the message is logged; production sends it via WhatsApp Business API."""
    text = MESSAGES[status].format(id=order_id, points=points)
    conn.execute(
        "INSERT INTO notifications (order_id, status, channel, message, sent_at) VALUES (?,?,?,?,?)",
        (order_id, status, channel, text, at),
    )


# ---------------------------------------------------------------- staff login (NFR-2)
ROLES = ("admin", "manager")   # admin: everything; manager: orders and customers, no stock receiving or reset


def hash_password(password: str, salt=None) -> str:
    salt = salt or secrets.token_hex(8)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${digest}"


def add_staff(conn, username, role, password):
    if role not in ROLES:
        raise ValueError(f"Unknown role {role}")
    with conn:
        conn.execute("INSERT INTO staff (username, role, password_hash) VALUES (?,?,?)",
                     (username, role, hash_password(password)))


def login(conn, username, password):
    """Return the role if the username and password are right, otherwise None."""
    row = conn.execute("SELECT role, password_hash FROM staff WHERE username=?", (username,)).fetchone()
    if row is None:
        return None
    salt = row["password_hash"].split("$")[0]
    return row["role"] if hmac.compare_digest(hash_password(password, salt), row["password_hash"]) else None


# ---------------------------------------------------------------- order tracking for customers
def digits(phone: str) -> str:
    return re.sub(r"\D", "", phone or "")


def track_order(conn, order_id, phone):
    """Order, items and messages, only if the phone matches the customer's phone."""
    order = conn.execute(
        "SELECT o.*, c.phone FROM orders o JOIN customers c USING(customer_id) WHERE o.order_id=?",
        (order_id,)).fetchone()
    if order is None or not digits(phone) or digits(order["phone"]) != digits(phone):
        return None
    items = conn.execute("""SELECT p.name, oi.size, oi.quantity FROM order_items oi
                            JOIN products p USING(product_id) WHERE order_id=?""", (order_id,)).fetchall()
    messages = conn.execute("SELECT sent_at, message FROM notifications WHERE order_id=? ORDER BY notification_id",
                            (order_id,)).fetchall()
    return {"order": order, "items": items, "messages": messages}


def find_or_create_customer(conn, full_name, phone, city, email=None) -> int:
    """Online checkout: reuse the customer with the same phone (spaces and dashes ignored) or create one."""
    wanted = digits(phone)
    if len(wanted) < 10:
        raise ValueError("Enter a valid phone number")
    if not full_name.strip():
        raise ValueError("Enter your name")
    for row in conn.execute("SELECT customer_id, phone FROM customers"):
        if digits(row["phone"]) == wanted:
            return row["customer_id"]
    with conn:
        return conn.execute(
            "INSERT INTO customers (full_name, phone, email, city, created_at) VALUES (?,?,?,?,?)",
            (full_name.strip()[:80], phone.strip()[:20], (email or "").strip()[:80] or None, city, now())).lastrowid


# ---------------------------------------------------------------- waitlist (FR-4)
def add_to_waitlist(conn, customer_id, product_id, size, at=None) -> bool:
    """Put a customer on the waitlist for a size. False if they are already waiting for it."""
    waiting = conn.execute("""SELECT 1 FROM waitlist WHERE customer_id=? AND product_id=? AND size=?
                              AND notified_at IS NULL""", (customer_id, product_id, size)).fetchone()
    if waiting:
        return False
    with conn:
        conn.execute("INSERT INTO waitlist (customer_id, product_id, size, created_at) VALUES (?,?,?,?)",
                     (customer_id, product_id, size, at or now()))
    return True


def receive_stock(conn, inventory_id, units, at=None) -> int:
    """Add units to a stock row and mark everyone waiting for that product and size as notified.

    Returns how many waiting customers were notified. In production each one gets a WhatsApp message.
    """
    if units <= 0:
        raise ValueError("Units must be positive")
    row = conn.execute("SELECT product_id, size FROM inventory WHERE inventory_id=?", (inventory_id,)).fetchone()
    if row is None:
        raise ValueError(f"Stock row {inventory_id} not found")
    with conn:
        conn.execute("UPDATE inventory SET quantity = quantity + ? WHERE inventory_id=?", (units, inventory_id))
        cur = conn.execute("""UPDATE waitlist SET notified_at=? WHERE product_id=? AND size=?
                              AND notified_at IS NULL""", (at or now(), row["product_id"], row["size"]))
    return cur.rowcount
