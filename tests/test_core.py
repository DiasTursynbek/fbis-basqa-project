"""Checks the business rules in core.py against the Part 1 requirements.

Run from the project folder:  python -m unittest discover tests
Every test works on its own temporary copy of the demo database.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import core  # noqa: E402
from database import seed  # noqa: E402


class CoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        db = Path(self.tmp.name) / "test.db"
        self.counts, _ = seed.build(db_path=db, csv_dir=Path(self.tmp.name) / "csv")
        self.conn = core.connect(db)
        self.customer = self.conn.execute(
            "INSERT INTO customers (full_name, phone, city, created_at) VALUES ('Test Buyer', '+7 700 000 0001', "
            "'Almaty', '2026-12-08 12:00:00')").lastrowid
        self.conn.commit()

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def stock_row(self, min_available=1, location_id=1):
        return self.conn.execute(
            """SELECT * FROM inventory WHERE location_id=? AND quantity - reserved >= ?
               ORDER BY inventory_id LIMIT 1""", (location_id, min_available)).fetchone()

    def order(self, row, qty=1, delivery="Courier"):
        item = {"product_id": row["product_id"], "size": row["size"], "location_id": row["location_id"],
                "quantity": qty}
        return core.create_order(self.conn, self.customer, "Website", delivery, [item])

    def available(self, row):
        return core.available(self.conn, row["product_id"], row["size"], row["location_id"])

    # ---------------------------------------------------------------- dataset
    def test_dataset_size(self):
        self.assertEqual(sum(self.counts.values()), 3695)
        self.assertEqual(self.counts["orders"], 423)

    # ---------------------------------------------------------------- FR-1, FR-4
    def test_order_is_saved_and_reserves_stock(self):
        row = self.stock_row(2)
        before = self.available(row)
        oid = self.order(row, qty=2)
        self.assertEqual(self.available(row), before - 2)
        total = self.conn.execute("SELECT total_amount FROM orders WHERE order_id=?", (oid,)).fetchone()[0]
        price = self.conn.execute("SELECT price FROM products WHERE product_id=?", (row["product_id"],)).fetchone()[0]
        self.assertEqual(total, 2 * price)

    def test_sold_out_size_is_refused_and_nothing_saved(self):
        row = self.conn.execute("SELECT * FROM inventory WHERE quantity - reserved = 0 LIMIT 1").fetchone()
        orders_before = self.conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        with self.assertRaises(core.OutOfStock):
            self.order(row)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0], orders_before)

    # ---------------------------------------------------------------- FR-2, FR-3
    def test_status_workflow_and_messages(self):
        row = self.stock_row()
        oid = self.order(row)
        for wrong in ("Delivered", "Shipped"):
            with self.assertRaises(ValueError):
                core.change_status(self.conn, oid, wrong)
        for status in ("Confirmed", "Packed", "Shipped", "Delivered"):
            core.change_status(self.conn, oid, status)
        messages = self.conn.execute("SELECT COUNT(*) FROM notifications WHERE order_id=?", (oid,)).fetchone()[0]
        self.assertEqual(messages, 5)   # New + 4 changes
        with self.assertRaises(ValueError):
            core.change_status(self.conn, oid, "Cancelled")   # a delivered order is closed

    def test_shipping_takes_stock_off_the_shelf(self):
        row = self.stock_row()
        oid = self.order(row)
        for status in ("Confirmed", "Packed", "Shipped"):
            core.change_status(self.conn, oid, status)
        after = self.conn.execute("SELECT quantity, reserved FROM inventory WHERE inventory_id=?",
                                  (row["inventory_id"],)).fetchone()
        self.assertEqual(after["quantity"], row["quantity"] - 1)
        self.assertEqual(after["reserved"], row["reserved"])

    def test_cancel_releases_the_reservation(self):
        row = self.stock_row()
        before = self.available(row)
        oid = self.order(row)
        core.change_status(self.conn, oid, "Cancelled")
        self.assertEqual(self.available(row), before)

    # ---------------------------------------------------------------- FR-5
    def test_loyalty_points_on_delivery(self):
        row = self.stock_row()
        oid = self.order(row)
        for status in ("Confirmed", "Packed", "Shipped", "Delivered"):
            core.change_status(self.conn, oid, status)
        total = self.conn.execute("SELECT total_amount FROM orders WHERE order_id=?", (oid,)).fetchone()[0]
        points = self.conn.execute("SELECT loyalty_points FROM customers WHERE customer_id=?",
                                   (self.customer,)).fetchone()[0]
        self.assertEqual(points, total // 100)

    # ---------------------------------------------------------------- NFR-2
    def test_staff_login_and_roles(self):
        self.assertEqual(core.login(self.conn, "admin", "admin123"), "admin")
        self.assertEqual(core.login(self.conn, "manager", "manager123"), "manager")
        self.assertIsNone(core.login(self.conn, "admin", "wrong"))
        self.assertIsNone(core.login(self.conn, "nobody", "admin123"))
        stored = self.conn.execute("SELECT password_hash FROM staff WHERE username='admin'").fetchone()[0]
        self.assertNotIn("admin123", stored)   # only a salted hash is stored
        with self.assertRaises(ValueError):
            core.add_staff(self.conn, "boss", "owner", "x")

    # ---------------------------------------------------------------- order tracking
    def test_track_order_needs_the_right_phone(self):
        oid = self.order(self.stock_row())
        found = core.track_order(self.conn, oid, "+77000000001")   # spaces do not matter
        self.assertEqual(found["order"]["status"], "New")
        self.assertEqual(len(found["items"]), 1)
        self.assertIsNone(core.track_order(self.conn, oid, "+7 700 000 0002"))
        self.assertIsNone(core.track_order(self.conn, oid, ""))
        self.assertIsNone(core.track_order(self.conn, 999_999, "+7 700 000 0001"))

    # ---------------------------------------------------------------- online checkout
    def test_find_or_create_customer_reuses_phone(self):
        same = core.find_or_create_customer(self.conn, "Other Name", "+7-700-000-00-01", "Almaty")
        self.assertEqual(same, self.customer)                 # same phone, different spaces -> same profile
        new = core.find_or_create_customer(self.conn, "New Buyer", "+7 700 555 1234", "Astana")
        self.assertNotEqual(new, self.customer)
        with self.assertRaises(ValueError):
            core.find_or_create_customer(self.conn, "No Phone", "123", "Almaty")
        with self.assertRaises(ValueError):
            core.find_or_create_customer(self.conn, " ", "+7 700 555 9999", "Almaty")

    # ---------------------------------------------------------------- waitlist (FR-4)
    def test_waitlist_is_notified_when_stock_arrives(self):
        row = self.conn.execute("SELECT * FROM inventory WHERE quantity - reserved = 0 LIMIT 1").fetchone()
        self.assertTrue(core.add_to_waitlist(self.conn, self.customer, row["product_id"], row["size"]))
        self.assertFalse(core.add_to_waitlist(self.conn, self.customer, row["product_id"], row["size"]))
        waiting = self.conn.execute("""SELECT COUNT(*) FROM waitlist WHERE product_id=? AND size=?
                                       AND notified_at IS NULL""", (row["product_id"], row["size"])).fetchone()[0]
        notified = core.receive_stock(self.conn, row["inventory_id"], 5)
        self.assertEqual(notified, waiting)
        self.assertEqual(self.available(row), 5)
        self.assertEqual(core.receive_stock(self.conn, row["inventory_id"], 1), 0)   # nobody left to notify
        with self.assertRaises(ValueError):
            core.receive_stock(self.conn, row["inventory_id"], 0)


if __name__ == "__main__":
    unittest.main()
