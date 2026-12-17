"""Tests for Part 4 AI size-level demand forecasting (ai/forecast.py)."""

from contextlib import closing
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import core  # noqa: E402
from ai import forecast  # noqa: E402
from database import seed  # noqa: E402


class AIForecastTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not core.DB_PATH.exists():
            seed.build()
        with core.connect() as conn:
            cls.grid = forecast.load_demand_dataset(conn=conn)

    def test_dataset_covers_all_drops_and_waitlist(self):
        self.assertEqual(self.grid["drop_id"].nunique(), 6)
        self.assertGreater(int(self.grid["waitlist"].sum()), 0)
        self.assertTrue(set(self.grid["size"]).issubset(set(forecast.SIZES)))

    def test_holdout_ridge_beats_current_and_even_baselines(self):
        summary, per_size = forecast.evaluate_drop_holdout(self.grid, holdout_drop_id=5, alpha=5.0)
        by_name = summary.set_index("strategy")
        self.assertLess(
            by_name.loc["AI forecast (Ridge)", "mae_product_size"],
            by_name.loc["Current BASQA supply", "mae_product_size"],
        )
        self.assertLess(
            by_name.loc["AI forecast (Ridge)", "mae_product_size"],
            by_name.loc["Equal split (1/6)", "mae_product_size"],
        )
        self.assertGreaterEqual(
            by_name.loc["AI forecast (Ridge)", "units_sold"],
            by_name.loc["Current BASQA supply", "units_sold"],
        )
        self.assertEqual(per_size["current_units"].sum(), per_size["ai_units"].sum())

    def test_apportion_units_preserves_batch_total(self):
        model = forecast.fit_ridge_size_model(self.grid[self.grid["drop_id"] <= 5], alpha=5.0)
        plan = forecast.next_drop_production_plan(model, {"Hoodie": 40, "T-shirt": 50})
        for _, row in plan.iterrows():
            self.assertEqual(sum(int(row[s]) for s in forecast.SIZES), int(row["total_units"]))
            self.assertTrue(all(int(row[s]) >= 0 for s in forecast.SIZES))

    def test_csv_only_mode_runs_without_sqlite(self):
        csv_grid = forecast.load_demand_dataset(conn=None)
        self.assertEqual(len(csv_grid), len(self.grid))
        self.assertEqual(int(csv_grid["waitlist"].sum()), 0)

    def test_final_exam_shared_db_updates_dashboard_alert_and_ai_runs(self):
        # a freshly built database, so the test does not depend on what was clicked in the local demo
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            db = Path(tmp) / "exam.db"
            saved = core.DB_PATH
            core.DB_PATH = db
            try:
                seed.build(db_path=db, csv_dir=Path(tmp) / "csv")
                with closing(core.connect()) as conn:
                    before_low = len(core.reorder_suggestions(conn))
                    pid = conn.execute("SELECT product_id FROM products WHERE name='Dala Bomber'").fetchone()[0]
                    cid = conn.execute("SELECT customer_id FROM customers WHERE login='customer'").fetchone()[0]
                    core.create_order(
                        conn, cid, "Website", "Courier",
                        [{"product_id": pid, "size": "M", "location_id": 1, "quantity": 1}],
                        apply_promo=True,
                    )
                    after_low = core.reorder_suggestions(conn)
                    self.assertEqual(len(after_low), before_low + 1)
                    dala = next(r for r in after_low if r["product"] == "Dala Bomber" and r["size"] == "M")
                    self.assertEqual(dala["available"], 2)
                    self.assertEqual(dala["suggested_qty"], 4)
                    # AI forecast continues to load cleanly on the updated 11-table database
                    grid = forecast.load_demand_dataset(conn=conn)
                    summary, _ = forecast.evaluate_drop_holdout(grid, holdout_drop_id=5, alpha=5.0)
                    self.assertEqual(len(summary), 3)
            finally:
                core.DB_PATH = saved


if __name__ == "__main__":
    unittest.main()
