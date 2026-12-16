"""Generate the BASQA demo dataset (synthetic, illustrative data).

Run:  python database/seed.py
Creates database/basqa.db and exports the business tables to data/*.csv
(staff, waitlist and customer logins are not exported).
Demo logins: manager / manager123, staff / staff123, customer / customer123.

The data is simulated with the same business rules as the live app
(core.create_order / core.change_status), so stock, reservations,
notifications and loyalty points are always consistent.

Assumptions (team estimates, not BASQA's real figures):
* 6 drops in 2026, prices from basqa.kz (11,000-49,000 KZT)
* customers mostly buy M and L, but stock was produced almost evenly
  across sizes -> M/L sell out, XS/XXL are left over (the problem
  the AI demand forecast in Part 4 addresses)
* in the simulation the system starts on 1 Sep 2026: before that a manager
  confirmed orders by hand from the WhatsApp queue (hours), after that
  confirmation takes minutes
"""

import csv
import os
import random
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import core  # noqa: E402

SEED = 42
DATA_END = datetime(2026, 12, 8, 12, 0)   # "today" in the dataset
PILOT_START = datetime(2026, 9, 1)
N_CUSTOMERS = 420
N_ORDER_ATTEMPTS = 520

DROPS = [
    ("Zaman", "2026-01-20"),
    ("Alem", "2026-03-14"),
    ("Basqa Qala", "2026-05-08"),
    ("Club", "2026-07-03"),
    ("Born To Hustle", "2026-09-12"),
    ("Dala", "2026-12-03"),
]

# category -> (price, units per size before split by location)
CATALOG = {
    "T-shirt": (16_000, 8),
    "Hoodie": (34_000, 6),
    "Sweatshirt": (28_000, 5),
    "Pants": (26_000, 5),
    "Bomber": (49_000, 3),
    "Cap": (11_000, 30),       # one size
    "Bottle": (12_000, 20),    # one size
}
# Supply chain: made-up suppliers with delivery (lead) times. The first seven produce the catalogue,
# the rest supply fabric, trims, printing, packaging and delivery.
SUPPLIERS = [
    ("Almaty Knit Factory", "Hoodies, sweatshirts", "Kazakhstan", "Almaty", 10),
    ("Bishkek Sewing Group", "T-shirts", "Kyrgyzstan", "Bishkek", 14),
    ("Istanbul Denim Works", "Pants", "Turkey", "Istanbul", 25),
    ("Guangzhou Outerwear Co.", "Bombers", "China", "Guangzhou", 30),
    ("Almaty Cap Studio", "Caps", "Kazakhstan", "Almaty", 7),
    ("Yiwu Steel Bottle Supply", "Bottles", "China", "Yiwu", 28),
    ("Shymkent Textile", "T-shirts (backup)", "Kazakhstan", "Shymkent", 12),
    ("Tashkent Cotton Mill", "Cotton jersey fabric", "Uzbekistan", "Tashkent", 21),
    ("Kyrgyz Fleece Cooperative", "Fleece fabric", "Kyrgyzstan", "Osh", 16),
    ("Tashkent Rib Knit", "Rib cuffs and collars", "Uzbekistan", "Tashkent", 15),
    ("Izmir Zipper & Trims", "Zippers, trims", "Turkey", "Izmir", 18),
    ("Aktobe Dye Works", "Fabric dyeing", "Kazakhstan", "Aktobe", 11),
    ("Astana Print Lab", "Screen printing", "Kazakhstan", "Astana", 5),
    ("Almaty Embroidery House", "Embroidery", "Kazakhstan", "Almaty", 8),
    ("Almaty Label Print", "Woven labels", "Kazakhstan", "Almaty", 9),
    ("Shenzhen Tag & Hangtag", "Hang tags", "China", "Shenzhen", 20),
    ("Karaganda Packaging", "Boxes and mailer bags", "Kazakhstan", "Karaganda", 6),
    ("Almaty Courier Hub", "City delivery", "Kazakhstan", "Almaty", 1),
    ("Kazpost Business", "Delivery across Kazakhstan", "Kazakhstan", "Astana", 3),
    ("Almaty Pop-up Rentals", "Pop-up event equipment", "Kazakhstan", "Almaty", 4),
]
CATEGORY_SUPPLIER = {"Hoodie": 1, "Sweatshirt": 1, "T-shirt": 2, "Pants": 3, "Bomber": 4, "Cap": 5, "Bottle": 6}

DROP_LINEUP = {
    "Zaman": ["T-shirt", "Hoodie", "Cap"],
    "Alem": ["T-shirt", "Sweatshirt", "Pants", "Cap"],
    "Basqa Qala": ["T-shirt", "Hoodie", "Pants", "Bottle"],
    "Club": ["T-shirt", "Sweatshirt", "Cap", "Bomber"],
    "Born To Hustle": ["T-shirt", "Hoodie", "Pants", "Cap"],
    "Dala": ["Hoodie", "Sweatshirt", "Bomber", "T-shirt"],
}
# How customers actually buy (demand) vs. how stock was produced (supply)
DEMAND_BY_SIZE = {"XS": 0.05, "S": 0.16, "M": 0.33, "L": 0.27, "XL": 0.13, "XXL": 0.06}
SUPPLY_BY_SIZE = {"XS": 0.6, "S": 0.9, "M": 1.2, "L": 1.2, "XL": 1.0, "XXL": 0.6}

CHANNEL_WEIGHTS = {"Website": 0.58, "Instagram": 0.20, "WhatsApp": 0.11, "B2B": 0.05, "Pop-up": 0.06}
CITIES = {"Almaty": 0.62, "Astana": 0.18, "Shymkent": 0.07, "Karaganda": 0.05, "Aktobe": 0.04, "Bishkek": 0.04}

FIRST = ["Aruzhan", "Dias", "Aigerim", "Nursultan", "Dana", "Alikhan", "Madina", "Yerlan", "Kamila", "Arman",
         "Zhanel", "Timur", "Aliya", "Daniyar", "Assel", "Sanzhar", "Dilnaz", "Miras", "Tomiris", "Adil",
         "Ayan", "Saule", "Rustem", "Inkar", "Bekzat", "Akbota", "Nurlan", "Zarina", "Erasyl", "Amina"]
LAST = ["Abenov", "Seitkali", "Nurlanov", "Zhaksylyk", "Omarov", "Bekov", "Tulegenov", "Akhmetov", "Sadykov",
        "Kassymov", "Ermekov", "Iskakov", "Mukhamedov", "Baimukhanov", "Zhumabaev", "Kenzhebek", "Satpayev"]


def pick(rng, weights: dict):
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def working_time(t: datetime) -> datetime:
    """Managers work 11:00-22:00: move a time into the next working window."""
    if t.hour < 11:
        return t.replace(hour=11, minute=0) + timedelta(minutes=t.minute)
    if t.hour >= 22:
        return (t + timedelta(days=1)).replace(hour=11, minute=t.minute)
    return t


def fmt(t: datetime) -> str:
    return t.strftime("%Y-%m-%d %H:%M:%S")


TABLES = ["customers", "suppliers", "drops", "products", "locations", "inventory", "orders", "order_items",
          "notifications"]


def build(db_path=core.DB_PATH, csv_dir=core.ROOT / "data"):
    rng = random.Random(SEED)
    # Build into a temporary file and swap it in at the end, so an interrupted run
    # (e.g. a server restart) never leaves a half-filled database behind.
    final_path = Path(db_path)
    tmp_path = final_path.with_name(final_path.name + ".building")
    if tmp_path.exists():
        tmp_path.unlink()
    conn = core.connect(tmp_path)
    core.create_schema(conn)

    # --- suppliers (supply chain) ----------------------------------------
    for sid, (name, supplies, country, city, lead) in enumerate(SUPPLIERS, start=1):
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        contact = f"orders@{slug}.demo"                     # made-up address, never a real company
        conn.execute("INSERT INTO suppliers VALUES (?,?,?,?,?,?,?)", (sid, name, supplies, country, city, lead, contact))

    # --- locations -------------------------------------------------------
    conn.executemany("INSERT INTO locations (location_id, name, location_type) VALUES (?,?,?)", [
        (1, "Main warehouse", "Warehouse"),
        (2, "Pickup point Zheltoksan 168A", "Pickup point"),
        (3, "Pop-up at community events", "Pop-up"),
    ])

    # --- drops, products, initial stock ---------------------------------
    product_id = 0
    products = []  # (product_id, drop_name, category, release_dt)
    for drop_id, (name, date) in enumerate(DROPS, start=1):
        conn.execute("INSERT INTO drops VALUES (?,?,?)", (drop_id, name, date))
        for cat in DROP_LINEUP[name]:
            product_id += 1
            base_price, units = CATALOG[cat]
            price = base_price + rng.choice([0, 0, 2_000, 4_000]) if cat in ("Hoodie", "T-shirt") else base_price
            conn.execute("INSERT INTO products (product_id, drop_id, name, category, price) VALUES (?,?,?,?,?)",
                         (product_id, drop_id, f"{name} {cat}", cat, price))
            products.append((product_id, name, cat, datetime.fromisoformat(date)))
            sizes = ["ONE"] if cat in ("Cap", "Bottle") else core.SIZES
            for size in sizes:
                total = units if size == "ONE" else round(units * SUPPLY_BY_SIZE[size])
                pickup = round(total * 0.25)
                stock = {1: total - pickup, 2: pickup}
                if name in ("Club", "Dala"):      # drops with a pop-up event
                    stock[3] = max(1, round(total * 0.15))
                for loc, qty in stock.items():
                    conn.execute("INSERT INTO inventory (product_id, size, location_id, quantity) VALUES (?,?,?,?)",
                                 (product_id, size, loc, qty))

    # --- customers --------------------------------------------------------
    used_phones = set()
    for cid in range(1, N_CUSTOMERS + 1):
        name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
        phone = None
        while phone is None or phone in used_phones:
            phone = f"+7 7{rng.choice(['01', '02', '05', '07', '47', '77'])} {rng.randint(100, 999)} {rng.randint(1000, 9999)}"
        used_phones.add(phone)
        email = f"{name.split()[0].lower()}.{cid}@mail.kz" if rng.random() < 0.6 else None
        created = datetime(2025, 6, 1) + timedelta(days=rng.randint(0, 520))
        conn.execute(
            "INSERT INTO customers (customer_id, full_name, phone, email, city, created_at) VALUES (?,?,?,?,?,?)",
            (cid, name, phone, email, pick(rng, CITIES), fmt(min(created, DATA_END))))
    conn.commit()
    # A few fans buy almost every drop, most people buy once
    customer_weights = [rng.paretovariate(1.5) for _ in range(N_CUSTOMERS)]

    # --- orders: simulate each drop's sales -------------------------------
    attempts = []
    for _ in range(N_ORDER_ATTEMPTS):
        pid, drop, cat, release = rng.choice(products)
        # most sales happen in the first days after a drop
        t = release + timedelta(hours=10) + timedelta(days=rng.expovariate(1 / 9), minutes=rng.randint(0, 600))
        if t < DATA_END:
            attempts.append((t, drop))
    attempts.sort()

    lost_sales = 0
    wanted = []
    for created, drop in attempts:
        drop_products = [p for p in products if p[1] == drop]
        customer = rng.choices(range(1, N_CUSTOMERS + 1), weights=customer_weights)[0]
        channel = pick(rng, CHANNEL_WEIGHTS)
        if channel == "Pop-up" and drop not in ("Club", "Dala"):
            channel = "Website"   # pop-up events only for these two drops
        delivery = "Pickup" if (channel == "Pop-up" or rng.random() < 0.35) else "Courier"
        n_lines = 1 if rng.random() < 0.8 else 2
        items = []
        for pid, _, cat, _ in rng.sample(drop_products, n_lines):
            size = "ONE" if cat in ("Cap", "Bottle") else pick(rng, DEMAND_BY_SIZE)
            if channel == "Pop-up":
                locs = [3]
            elif delivery == "Pickup":
                locs = [2, 1]
            else:
                locs = [1, 2]
            loc = next((l for l in locs if core.available(conn, pid, size, l) >= 1), None)
            if loc is None:
                wanted.append((customer, pid, size, fmt(created)))   # sold out: goes to the waitlist
            else:
                qty = 1 if channel != "B2B" else rng.randint(2, 4)
                qty = min(qty, core.available(conn, pid, size, loc))
                items.append({"product_id": pid, "size": size, "location_id": loc, "quantity": qty})
        if not items:
            lost_sales += 1   # customer wanted a sold-out size: no order
            continue

        oid = core.create_order(conn, customer, channel, delivery, items, at=fmt(created),
                                notify_channel="WhatsApp" if rng.random() < 0.85 else "Email")

        # status timeline
        pilot = created >= PILOT_START
        confirm_delay = timedelta(minutes=rng.randint(3, 25)) if pilot else timedelta(minutes=rng.lognormvariate(5.0, 0.7))
        t = working_time(created + confirm_delay)
        steps = [("Confirmed", t)]
        t = working_time(t + timedelta(hours=rng.uniform(1, 8) if pilot else rng.uniform(3, 20)))
        steps.append(("Packed", t))
        if rng.random() < 0.05:
            steps.append(("Cancelled", t + timedelta(hours=rng.uniform(0.5, 4))))
        else:
            t = working_time(t + timedelta(hours=rng.uniform(1, 10)))
            steps.append(("Ready for pickup" if delivery == "Pickup" else "Shipped", t))
            t = t + (timedelta(hours=rng.uniform(6, 60)) if delivery == "Courier" else timedelta(days=rng.uniform(0.2, 4)))
            steps.append(("Delivered", working_time(t)))
        for status, when in steps:
            if when > DATA_END:
                break   # recent orders are still in progress
            core.change_status(conn, oid, status, at=fmt(when))

    # waitlist: customers who asked for a sold-out size (no random calls, so the dataset above stays the same)
    for customer, pid, size, at in wanted:
        core.add_to_waitlist(conn, customer, pid, size, at=at)

    # every product is linked to the supplier that sews it (no random calls: the dataset stays the same)
    for cat, sid in CATEGORY_SUPPLIER.items():
        conn.execute("UPDATE products SET supplier_id=? WHERE category=?", (sid, cat))
    conn.commit()

    # demo logins for the three roles; only salted hashes are stored
    core.add_staff(conn, "manager", "manager", "manager123")
    core.add_staff(conn, "staff", "staff", "staff123")
    gold = conn.execute("""SELECT customer_id FROM customers WHERE loyalty_level='Gold'
                           ORDER BY loyalty_points DESC LIMIT 1""").fetchone()[0]
    core.set_customer_login(conn, gold, "customer", "customer123")   # a Gold customer: sees the Gold promo

    # export the dataset as CSV (deliverable for the report)
    Path(csv_dir).mkdir(exist_ok=True)
    for table in TABLES:
        cols = "customer_id, full_name, phone, email, city, created_at, loyalty_points, loyalty_level" \
            if table == "customers" else "*"                    # logins and password hashes are never exported
        cur = conn.execute(f"SELECT {cols} FROM {table}")
        with open(Path(csv_dir) / f"{table}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow([d[0] for d in cur.description])
            w.writerows(cur.fetchall())

    counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in TABLES}
    conn.close()
    os.replace(tmp_path, final_path)
    return counts, lost_sales


if __name__ == "__main__":
    counts, lost = build()
    for t, n in counts.items():
        print(f"{t:<14}{n:>6}")
    print(f"{'TOTAL':<14}{sum(counts.values()):>6}")
    print(f"lost sales (size sold out): {lost}")
