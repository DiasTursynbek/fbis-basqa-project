"""Opens every page of the Streamlit app as a visitor, a manager and an admin.

Run from the project folder:  python -m unittest discover tests
Uses the demo database in database/basqa.db (created on first start).
"""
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
STAFF_PAGES = ["Dashboard", "New order", "Orders", "Stock", "Customers", "SQL queries", "AI forecast", "Track my order"]


def open_app(role=None):
    at = AppTest.from_file(APP, default_timeout=60)
    if role:
        at.session_state["role"] = role
        at.session_state["user"] = role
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
        self.assertEqual(at.radio(key="nav").options, STAFF_PAGES)

    def test_every_page_opens(self):
        for role in ("manager", "admin"):
            for page in STAFF_PAGES:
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

    def test_manager_cannot_receive_stock(self):
        at = open_app("manager")
        at.radio(key="nav").set_value("Stock").run()
        self.assertFalse(any(b.label == "Add" for b in at.button))
        at = open_app("admin")
        at.radio(key="nav").set_value("Stock").run()
        self.assertTrue(any(b.label == "Add" for b in at.button))



class DemoFlowTest(unittest.TestCase):
    """The defense demo on a copy of the database: order in the catalogue -> Orders -> Track my order."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = core.DB_PATH
        if not core.DB_PATH.exists():
            from database import seed
            seed.build()
        core.DB_PATH = Path(self.tmp.name) / "demo.db"
        shutil.copy(self.saved, core.DB_PATH)

    def tearDown(self):
        core.DB_PATH = self.saved
        self.tmp.cleanup()

    def test_demo_flow(self):
        at = open_app("manager")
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
        button(guest, "Pay (simulated)").click().run()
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
        button(guest, "Pay (simulated)").click().run()
        self.assertTrue(guest.error)
        self.assertNotIn("shop_last", guest.session_state)


if __name__ == "__main__":
    unittest.main()
