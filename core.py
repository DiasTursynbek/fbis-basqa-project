"""Business logic of the BASQA system.

Both the Streamlit app (app.py) and the data generator (database/seed.py)
use these functions, so historical data and live demo orders follow the
same rules:

* create_order   - FR-1: save an order, check and reserve stock by size (FR-4)
* change_status  - FR-2 + FR-3: move an order along its workflow and log
                   an automatic WhatsApp / email message
* loyalty        - FR-5: points and level are updated when an order is delivered
"""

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


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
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
