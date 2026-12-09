"""Size-level demand forecasting for BASQA's limited drops (Part 4).

Predicts the size mix (XS, S, M, L, XL, XXL) for each apparel category using
L2-regularized linear regression (Ridge, alpha=5.0) trained on uncensored
historical demand:

    demand = units_sold (non-cancelled) + waitlist_requests

Using waitlist requests avoids survivorship/censoring bias on popular sizes
(e.g. M and S) that sold out before all buyers could order.

Zero extra runtime dependencies beyond pandas + numpy (already required by
requirements.txt), while reproducing scikit-learn's Ridge(alpha=5.0) exactly.
"""

from __future__ import annotations

from pathlib import Path
import sqlite3
from typing import Mapping

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

SIZES = ["XS", "S", "M", "L", "XL", "XXL"]
CATEGORIES = ["Bomber", "Hoodie", "Pants", "Sweatshirt", "T-shirt"]
DEFAULT_BATCH_UNITS = {
    "T-shirt": 50,
    "Hoodie": 40,
    "Sweatshirt": 30,
    "Pants": 30,
    "Bomber": 20,
}


def load_demand_dataset(
    conn: sqlite3.Connection | None = None,
    data_dir: Path = DATA_DIR,
) -> pd.DataFrame:
    """Build the product x size demand table from SQLite or CSV exports.

    Returns one row per (product_id, size) for apparel items (excluding ONE size)
    with columns: drop_id, drop_name, release_date, product_id, product_name,
    category, price, size, produced, sold, available, leftover, waitlist,
    demand, demand_share, supply_share, stocked_out.
    """
    if conn is not None:
        drops = pd.read_sql_query("SELECT * FROM drops", conn)
        products = pd.read_sql_query("SELECT * FROM products", conn)
        orders = pd.read_sql_query("SELECT order_id, status, created_at FROM orders", conn)
        items = pd.read_sql_query("SELECT order_id, product_id, size, quantity FROM order_items", conn)
        inv = pd.read_sql_query("SELECT product_id, size, quantity, reserved FROM inventory", conn)
        wait = pd.read_sql_query("SELECT product_id, size FROM waitlist", conn)
    else:
        drops = pd.read_csv(data_dir / "drops.csv")
        products = pd.read_csv(data_dir / "products.csv")
        orders = pd.read_csv(data_dir / "orders.csv", usecols=["order_id", "status", "created_at"])
        items = pd.read_csv(data_dir / "order_items.csv", usecols=["order_id", "product_id", "size", "quantity"])
        inv = pd.read_csv(data_dir / "inventory.csv", usecols=["product_id", "size", "quantity", "reserved"])
        wait = pd.DataFrame(columns=["product_id", "size"])

    valid_orders = orders[orders["status"] != "Cancelled"][["order_id"]]
    sales = items.merge(valid_orders, on="order_id")
    sales = sales[sales["size"].isin(SIZES)]
    sold_ps = sales.groupby(["product_id", "size"], as_index=False)["quantity"].sum().rename(columns={"quantity": "sold"})

    wait_apparel = wait[wait["size"].isin(SIZES)]
    if len(wait_apparel):
        wait_ps = wait_apparel.groupby(["product_id", "size"]).size().reset_index(name="waitlist")
    else:
        wait_ps = pd.DataFrame(columns=["product_id", "size", "waitlist"])

    inv_apparel = inv[inv["size"].isin(SIZES)]
    inv_ps = (
        inv_apparel.groupby(["product_id", "size"], as_index=False)
        .agg(on_hand=("quantity", "sum"), reserved=("reserved", "sum"))
    )
    inv_ps["available"] = inv_ps["on_hand"] - inv_ps["reserved"]

    drops_clean = drops.rename(columns={"name": "drop_name"})
    prods_clean = products.rename(columns={"name": "product_name"})
    grid = inv_ps.merge(prods_clean, on="product_id").merge(drops_clean, on="drop_id")
    grid = grid.merge(sold_ps, on=["product_id", "size"], how="left")
    grid = grid.merge(wait_ps, on=["product_id", "size"], how="left")

    grid["sold"] = grid["sold"].fillna(0).astype(int)
    grid["waitlist"] = grid["waitlist"].fillna(0).astype(int)
    grid["produced"] = grid["sold"] + grid["available"]
    grid["leftover"] = grid["available"]
    grid["demand"] = grid["sold"] + grid["waitlist"]
    grid["stocked_out"] = (grid["available"] == 0).astype(int)

    prod_demand = grid.groupby("product_id")["demand"].transform("sum")
    prod_supply = grid.groupby("product_id")["produced"].transform("sum")
    grid["demand_share"] = np.where(prod_demand > 0, grid["demand"] / prod_demand, 1.0 / len(SIZES))
    grid["supply_share"] = np.where(prod_supply > 0, grid["produced"] / prod_supply, 1.0 / len(SIZES))

    size_rank = {s: i for i, s in enumerate(SIZES)}
    grid["size_rank"] = grid["size"].map(size_rank)
    grid = grid.sort_values(["drop_id", "product_id", "size_rank"]).drop(columns=["size_rank"]).reset_index(drop=True)
    return grid


def _design_matrix(df: pd.DataFrame, columns: list[str] | None = None) -> pd.DataFrame:
    """One-hot encode size and category x size interaction features."""
    size_dum = pd.get_dummies(df["size"], prefix="s", dtype=float)
    inter_dum = pd.get_dummies(df["category"] + "__" + df["size"], prefix="sc", dtype=float)
    X = pd.concat([size_dum, inter_dum], axis=1)
    if columns is not None:
        X = X.reindex(columns=columns, fill_value=0.0)
    return X


def fit_ridge_size_model(train_df: pd.DataFrame, alpha: float = 5.0) -> dict:
    """Fit centered Ridge regression (exact match to sklearn.linear_model.Ridge).

    Returns a serializable dict containing feature columns, weights, and intercept.
    """
    X_df = _design_matrix(train_df)
    X = X_df.to_numpy(dtype=float)
    y = train_df["demand_share"].to_numpy(dtype=float)

    x_mean = X.mean(axis=0)
    y_mean = float(y.mean())
    Xc = X - x_mean
    yc = y - y_mean

    n_feat = Xc.shape[1]
    coef = np.linalg.solve(Xc.T @ Xc + alpha * np.eye(n_feat), Xc.T @ yc)
    intercept = y_mean - float(x_mean @ coef)

    return {
        "alpha": float(alpha),
        "columns": list(X_df.columns),
        "coef": coef,
        "intercept": intercept,
    }


def predict_raw_shares(model: dict, df: pd.DataFrame) -> np.ndarray:
    """Predict normalized per-product size shares for rows in df."""
    X = _design_matrix(df, columns=model["columns"]).to_numpy(dtype=float)
    preds = np.clip(X @ model["coef"] + model["intercept"], 0.01, None)
    tmp = pd.DataFrame({"product_id": df["product_id"].values, "pred": preds}, index=df.index)
    normed = tmp.groupby("product_id")["pred"].transform(lambda s: s / s.sum())
    return normed.to_numpy(dtype=float)


def predict_category_mix(
    model: dict,
    categories: list[str] | None = None,
) -> pd.DataFrame:
    """Return normalized predicted size mix (XS..XXL) for each category."""
    cats = categories or CATEGORIES
    rows = []
    for cat in cats:
        sub = pd.DataFrame({"product_id": cat, "category": cat, "size": SIZES})
        shares = predict_raw_shares(model, sub)
        row = {"category": cat}
        for s, val in zip(SIZES, shares):
            row[s] = float(val)
        rows.append(row)
    return pd.DataFrame(rows)


def apportion_units(shares: Mapping[str, float] | pd.Series, total_units: int) -> dict[str, int]:
    """Allocate integer production units across SIZES using largest-remainder rounding."""
    if total_units < 0:
        raise ValueError("total_units must be non-negative")
    vec = np.array([max(float(shares.get(s, 0.0)), 0.0) for s in SIZES], dtype=float)
    s_sum = vec.sum()
    if s_sum <= 0:
        vec = np.full(len(SIZES), 1.0 / len(SIZES))
    else:
        vec = vec / s_sum

    raw = vec * int(total_units)
    floored = np.floor(raw).astype(int)
    rem = int(total_units) - int(floored.sum())
    if rem > 0:
        order = np.argsort(-(raw - floored), kind="stable")
        for idx in order[:rem]:
            floored[idx] += 1
    return {size: int(cnt) for size, cnt in zip(SIZES, floored)}


def evaluate_drop_holdout(
    grid: pd.DataFrame,
    holdout_drop_id: int = 5,
    alpha: float = 5.0,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Train on drops < holdout_drop_id and benchmark on holdout_drop_id.

    Returns (summary_metrics_df, per_size_comparison_df).
    """
    train = grid[grid["drop_id"] < holdout_drop_id].copy()
    test = grid[grid["drop_id"] == holdout_drop_id].copy()
    if train.empty or test.empty:
        raise ValueError(f"Insufficient data for holdout_drop_id={holdout_drop_id}")

    model = fit_ridge_size_model(train, alpha=alpha)
    test["pred_ridge"] = predict_raw_shares(model, test)
    test["pred_even"] = 1.0 / len(SIZES)
    test["pred_current"] = test["supply_share"]

    agg_true = test.groupby("size")["demand"].sum().reindex(SIZES).fillna(0)
    agg_true_share = agg_true / agg_true.sum()

    summary_rows = []
    alloc_by_method = {}
    strategies = [
        ("pred_even", "Equal split (1/6)"),
        ("pred_current", "Current BASQA supply"),
        ("pred_ridge", "AI forecast (Ridge)"),
    ]
    for col, label in strategies:
        mae_ps = float((test["demand_share"] - test[col]).abs().mean())

        alloc_series = []
        for _, grp in test.groupby("product_id", sort=False):
            tot = int(grp["produced"].sum())
            shares = dict(zip(grp["size"], grp[col]))
            units = apportion_units(shares, tot)
            alloc_series.append(pd.Series([units[s] for s in grp["size"]], index=grp.index))
        alloc = pd.concat(alloc_series).sort_index()
        alloc_by_method[col] = alloc

        agg_pred = test.assign(alloc=alloc).groupby("size")["alloc"].sum().reindex(SIZES).fillna(0)
        agg_pred_share = agg_pred / agg_pred.sum()
        mae_agg = float((agg_true_share - agg_pred_share).abs().mean())

        sold_cf = int(np.minimum(alloc, test["demand"]).sum())
        produced_tot = int(test["produced"].sum())
        leftover_cf = int(np.maximum(alloc - test["demand"], 0).sum())
        unmet_cf = int(np.maximum(test["demand"] - alloc, 0).sum())

        summary_rows.append({
            "strategy": label,
            "mae_product_size": round(mae_ps, 4),
            "mae_drop_share": round(mae_agg, 4),
            "units_sold": sold_cf,
            "sell_through_pct": round(100.0 * sold_cf / produced_tot, 1),
            "leftover_units": leftover_cf,
            "unmet_waitlist_units": unmet_cf,
        })

    per_size = pd.DataFrame({
        "size": SIZES,
        "actual_demand": [int(agg_true[s]) for s in SIZES],
        "demand_share_pct": [round(100.0 * agg_true_share[s], 1) for s in SIZES],
        "current_units": [int(test.loc[test["size"] == s, "produced"].sum()) for s in SIZES],
        "ai_units": [int(alloc_by_method["pred_ridge"][test["size"] == s].sum()) for s in SIZES],
        "even_units": [int(alloc_by_method["pred_even"][test["size"] == s].sum()) for s in SIZES],
    })
    return pd.DataFrame(summary_rows), per_size


def next_drop_production_plan(
    model: dict,
    batch_sizes: Mapping[str, int] | None = None,
) -> pd.DataFrame:
    """Convert predicted category size shares into integer sewing quantities."""
    batches = dict(DEFAULT_BATCH_UNITS)
    if batch_sizes:
        batches.update(batch_sizes)

    mix = predict_category_mix(model, list(batches.keys()))
    rows = []
    for _, r in mix.iterrows():
        cat = r["category"]
        total = int(batches[cat])
        alloc = apportion_units({s: r[s] for s in SIZES}, total)
        row = {"category": cat, "total_units": total}
        for s in SIZES:
            row[s] = alloc[s]
        rows.append(row)
    return pd.DataFrame(rows)
