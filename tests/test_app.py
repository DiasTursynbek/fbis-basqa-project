"""Opens every page of the Streamlit app as a guest, a customer, staff and a manager.

Run from the project folder:  python -m unittest discover tests
Uses the demo database in database/basqa.db (created on first start).
"""
import gc
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import core  # noqa: E402

APP = str(ROOT / "app.py")
MANAGER_PAGES = ["Dashboard", "New order", "Orders", "Stock", "Supply chain", "Customers", "SQL queries",
                 "AI forecast", "Track my order"]
STAFF_PAGES = ["New order", "Orders", "Stock", "Supply chain", "Customers", "Track my order"]
CUSTOMER_PAGES = ["Shop", "My orders", "Track my order"]


def demo_customer_id():
    with core.connect() as conn:
        return conn.execute("SELECT customer_id FROM customers WHERE login='customer'").fetchone()[0]


def open_app(role=None):
    at = AppTest.from_file(APP, default_timeout=60)
    if role:
        at.session_state["role"] = role
        at.session_state["user"] = role
        at.session_state["customer_id"] = demo_customer_id() if role == "customer" else None
    return at.run()


def button(at, label):
    return next(b for b in at.button if b.label == label)


class AppTestCase(unittest.TestCase):
    def test_visitor_sees_only_tracking(self):
        at = open_app()
        self.assertFalse(at.exception)
        self.assertEqual(at.radio(key="nav").options, ["Shop", "Track my order"])   # no staff pages

    def test_login_form(self):
        at = open_app()
        at.text_input(key="login_user").input("manager")
        at.text_input(key="login_pass").input("wrong")
        button(at, "Log in").click().run()
        self.assertNotIn("role", at.session_state)
        at.text_input(key="login_pass").input("manager123")
        button(at, "Log in").click().run()
        self.assertEqual(at.session_state["role"], "manager")
        self.assertEqual(at.radio(key="nav").options, MANAGER_PAGES)

    def test_three_roles_see_different_screens(self):
        for role, username, password, pages in [("customer", "customer", "customer123", CUSTOMER_PAGES),
                                                ("staff", "staff", "staff123", STAFF_PAGES),
                                                ("manager", "manager", "manager123", MANAGER_PAGES)]:
            with self.subTest(role=role):
                at = open_app()
                at.text_input(key="login_user").input(username)
                at.text_input(key="login_pass").input(password)
                button(at, "Log in").click().run()
                self.assertEqual(at.session_state["role"], role)
                self.assertEqual(at.radio(key="nav").options, pages)
        self.assertNotIn("Dashboard", STAFF_PAGES)
        self.assertNotIn("New order", CUSTOMER_PAGES)

    def test_every_page_opens(self):
        for role, pages in (("staff", STAFF_PAGES), ("manager", MANAGER_PAGES), ("customer", CUSTOMER_PAGES)):
            for page in pages:
                with self.subTest(role=role, page=page):
                    at = open_app(role)
                    at.radio(key="nav").set_value(page).run()
                    self.assertFalse(at.exception, at.exception and at.exception[0].message)

    def test_track_order_page(self):
        with core.connect() as conn:
            row = conn.execute("""SELECT o.order_id, c.phone FROM orders o JOIN customers c USING(customer_id)
                                  WHERE o.status = 'Delivered' LIMIT 1""").fetchone()
        at = open_app()
        at.radio(key="nav").set_value("Track my order").run()
        at.number_input[0].set_value(row["order_id"])
        next(t for t in at.text_input if t.label == "Phone").input(row["phone"])
        button(at, "Check status").click().run()
        self.assertFalse(at.error)
        self.assertIn("Delivered", at.subheader[0].value)

    def test_staff_cannot_receive_stock(self):
        at = open_app("staff")
        at.radio(key="nav").set_value("Stock").run()
        self.assertFalse(any(b.label == "Add" for b in at.button))
        at = open_app("manager")
        at.radio(key="nav").set_value("Stock").run()
        self.assertTrue(any(b.label == "Add" for b in at.button))



class DemoFlowTest(unittest.TestCase):
    """The defense demo on a copy of the database: order in the catalogue -> Orders -> Track my order."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.saved = core.DB_PATH
        if not core.DB_PATH.exists():
            from database import seed
            seed.build()
        core.DB_PATH = Path(self.tmp.name) / "demo.db"
        shutil.copy(self.saved, core.DB_PATH)

    def tearDown(self):
        core.DB_PATH = self.saved
        gc.collect()                    # close leftover sqlite connections: Windows cannot delete an open file
        self.tmp.cleanup()

    def test_demo_flow(self):
        at = open_app("staff")
        at.radio(key="nav").set_value("New order").run()
        button(at, "Add").click().run()                       # first product with a size in stock
        self.assertEqual(len(at.session_state["cart"]), 1)
        button(at, "Save paid order").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(at.success, [e.value for e in at.error])
        oid = at.session_state["order_id"]

        at.radio(key="nav").set_value("Orders").run()
        for status in ("Confirmed", "Packed"):
            button(at, f"→ {status}").click().run()
        with core.connect() as conn:
            row = conn.execute("""SELECT o.status, o.delivery_type, c.phone FROM orders o
                                  JOIN customers c USING(customer_id) WHERE order_id=?""", (oid,)).fetchone()
        self.assertEqual(row["status"], "Packed")

        guest = open_app()
        guest.radio(key="nav").set_value("Track my order").run()
        guest.number_input[0].set_value(oid)
        next(t for t in guest.text_input if t.label == "Phone").input(row["phone"])
        button(guest, "Check status").click().run()
        self.assertIn("Packed", guest.subheader[0].value)


    def test_customer_buys_in_shop(self):
        guest = open_app()                                   # Shop is the guest's first page
        self.assertFalse(guest.exception)
        button(guest, "Add to bag").click().run()
        self.assertEqual(len(guest.session_state["shop_cart"]), 1)
        next(t for t in guest.text_input if t.label == "Full name").input("Shop Tester")
        next(t for t in guest.text_input if t.label == "Phone (WhatsApp)").input("+7 700 123 4567")
        button(guest, "Pay (test mode)").click().run()
        self.assertFalse(guest.exception)
        oid = guest.session_state["shop_last"]["order"]
        self.assertEqual(guest.session_state["shop_cart"], [])
        with core.connect() as conn:
            row = conn.execute("SELECT channel, status FROM orders WHERE order_id=?", (oid,)).fetchone()
        self.assertEqual((row["channel"], row["status"]), ("Website", "New"))
        guest.radio(key="nav").set_value("Track my order").run()
        guest.number_input[0].set_value(oid)
        next(t for t in guest.text_input if t.label == "Phone").input("+77001234567")
        button(guest, "Check status").click().run()
        self.assertIn("New", guest.subheader[0].value)

    def test_shop_needs_name_and_phone(self):
        guest = open_app()
        button(guest, "Add to bag").click().run()
        button(guest, "Pay (test mode)").click().run()
        self.assertTrue(guest.error)
        self.assertNotIn("shop_last", guest.session_state)


    def test_customer_gets_gold_promo_and_sees_own_orders(self):
        cust = open_app("customer")
        self.assertEqual(cust.radio(key="nav").options, CUSTOMER_PAGES)
        button(cust, "Add to bag").click().run()
        button(cust, "Pay (test mode)").click().run()
        self.assertFalse(cust.exception)
        oid = cust.session_state["shop_last"]["order"]
        with core.connect() as conn:
            row = conn.execute("SELECT customer_id, discount_pct, promo FROM orders WHERE order_id=?", (oid,)).fetchone()
        self.assertEqual(row["customer_id"], demo_customer_id())
        self.assertEqual((row["discount_pct"], row["promo"]), (10, "Gold members -10%"))
        cust.radio(key="nav").set_value("My orders").run()
        self.assertFalse(cust.exception)
        self.assertIn(f"Order #{oid}", cust.subheader[0].value)       # newest order is shown first

    def test_order_creates_low_stock_alert(self):
        """The final-exam story: an order takes the last units -> a low-stock alert / reorder line appears."""
        with core.connect() as conn:
            row = conn.execute("""SELECT i.product_id, i.size, i.location_id, i.quantity - i.reserved AS av
                                  FROM inventory i JOIN products p USING(product_id) JOIN drops d USING(drop_id)
                                  WHERE d.release_date >= '2026-09-01' AND i.location_id = 1
                                  AND i.quantity - i.reserved BETWEEN 3 AND 6 ORDER BY av LIMIT 1""").fetchone()
            other = conn.execute("""SELECT COALESCE(SUM(quantity - reserved), 0) FROM inventory
                                    WHERE product_id=? AND size=? AND location_id<>1""",
                                 (row["product_id"], row["size"])).fetchone()[0]
            before = {(r["product"], r["size"]) for r in core.reorder_suggestions(conn)}
            take = row["av"] + other - core.REORDER_LEVEL            # leave exactly REORDER_LEVEL units in total
            if take <= 0 or take > row["av"]:
                self.skipTest("no suitable stock row")
            cid = demo_customer_id()
            core.create_order(conn, cid, "Website", "Courier",
                              [{"product_id": row["product_id"], "size": row["size"], "location_id": 1,
                                "quantity": take}], apply_promo=True)
            name = conn.execute("SELECT name FROM products WHERE product_id=?", (row["product_id"],)).fetchone()[0]
            after = {(r["product"], r["size"]) for r in core.reorder_suggestions(conn)}
        self.assertNotIn((name, row["size"]), before)
        self.assertIn((name, row["size"]), after)


if __name__ == "__main__":
    unittest.main()
