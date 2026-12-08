"""Opens every page of the Streamlit app as a visitor, a manager and an admin.

Run from the project folder:  python -m unittest discover tests
Uses the demo database in database/basqa.db (created on first start).
"""
import sys
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import core  # noqa: E402

APP = str(ROOT / "app.py")
STAFF_PAGES = ["📊 Dashboard", "🛒 New order", "📦 Orders", "🏷️ Stock", "👥 Customers", "🧮 SQL queries",
               "🔎 Track my order"]


def open_app(role=None):
    at = AppTest.from_file(APP, default_timeout=60)
    if role:
        at.session_state["role"] = role
        at.session_state["user"] = role
    return at.run()


class AppTestCase(unittest.TestCase):
    def test_visitor_sees_only_tracking(self):
        at = open_app()
        self.assertFalse(at.exception)
        self.assertEqual(at.sidebar.radio[0].options, ["🔎 Track my order"])

    def test_login_form(self):
        at = open_app()
        at.sidebar.text_input[0].input("manager")
        at.sidebar.text_input[1].input("wrong")
        at.sidebar.button[0].click().run()
        self.assertNotIn("role", at.session_state)
        at.sidebar.text_input[1].input("manager123")
        at.sidebar.button[0].click().run()
        self.assertEqual(at.session_state["role"], "manager")

    def test_every_page_opens(self):
        for role in ("manager", "admin"):
            for page in STAFF_PAGES:
                with self.subTest(role=role, page=page):
                    at = open_app(role)
                    at.sidebar.radio[0].set_value(page).run()
                    self.assertFalse(at.exception, at.exception and at.exception[0].message)

    def test_track_order_page(self):
        with core.connect() as conn:
            row = conn.execute("""SELECT o.order_id, c.phone FROM orders o JOIN customers c USING(customer_id)
                                  WHERE o.status = 'Delivered' LIMIT 1""").fetchone()
        at = open_app()
        at.number_input[0].set_value(row["order_id"])
        next(t for t in at.text_input if t.label == "Phone").input(row["phone"])
        next(b for b in at.button if b.label == "Check status").click().run()
        self.assertFalse(at.error)
        self.assertIn("Delivered", at.subheader[0].value)

    def test_manager_cannot_receive_stock(self):
        at = open_app("manager")
        at.sidebar.radio[0].set_value("🏷️ Stock").run()
        self.assertFalse(any(b.label == "Add" for b in at.button))
        at = open_app("admin")
        at.sidebar.radio[0].set_value("🏷️ Stock").run()
        self.assertTrue(any(b.label == "Add" for b in at.button))


if __name__ == "__main__":
    unittest.main()
