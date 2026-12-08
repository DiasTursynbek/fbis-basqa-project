# BASQA information system: prototype

FBIS (INFT3106) endterm group project: an information system prototype for BASQA, a Kazakh streetwear online shop. Order and stock management, SQL analytics, BI dashboard and AI demand forecasting (Python, Streamlit, SQLite).

Team: Bagdat Amantay (Business Analyst / PO), Bekzat Amantay (System Designer), Dias Tursynbek (Developer), Olim Boboev (Data & AI Analyst).

## Run it

```bash
pip install -r requirements.txt
python database/seed.py      # creates database/basqa.db + data/*.csv (optional: the app does it on first start)
streamlit run app.py
```

Open http://localhost:8501 and log in from the sidebar:

| Login | Password | Can do |
|---|---|---|
| admin | admin123 | everything, incl. receiving stock and **Reset demo data** (re-creates the database for a clean demo) |
| manager | manager123 | orders, customers, dashboard, SQL; no stock receiving, no reset |

Without logging in, a visitor only sees **Track my order** (order number + phone).

Run the tests (business rules on a temporary database + every page for every role):

```bash
python -m unittest discover tests
```

## What is inside

| Path | What it is |
|---|---|
| `app.py` | Streamlit app: Dashboard, New order, Orders, Stock, Customers, SQL queries, Track my order; staff login |
| `ui.py`, `.streamlit/config.toml` | Look and feel: BASQA theme (fonts, colours), menu, KPI cards, status badges, order timeline |
| `core.py` | Business rules: create order + reserve stock, status workflow + notifications, loyalty, staff login, order tracking, waitlist |
| `database/schema.sql` | 10 tables: the 8 from the Part 2 ERD + `staff` and `waitlist` |
| `database/seed.py` | Generates the synthetic dataset (fixed random seed, same data every time) |
| `database/queries.sql` | 8 SQL queries that answer business questions |
| `data/*.csv` | The dataset exported as CSV (3,695 records) |
| `screenshots/` | Dashboard and page screenshots for the report |
| `tests/` | Automatic tests: `test_core.py` (business rules), `test_app.py` (pages and roles) |
| `docs/diagrams/` | System architecture (`.drawio` to edit in app.diagrams.net, `.png` for the report) |
| `docs/part3_prototype.md` | Part 3 write-up: features, dataset, queries, KPIs, decisions, demo script |

## Features (Part 3)

1. **Automatic order saving with stock reservation** (FR-1, FR-4). Only sizes in stock can be ordered; a sold-out size is blocked before payment.
2. **Order status workflow with automatic notifications** (FR-2, FR-3). New → Confirmed → Packed → Shipped / Ready for pickup → Delivered (or Cancelled). Every change logs a WhatsApp / email message.
3. **Stock by product, size and location** (FR-4) with low-stock alerts and receiving stock.
4. **Customer CRM with loyalty** (FR-5, FR-7). Points and Bronze / Silver / Gold level update on delivery; early-access list for the next drop.
5. **BI dashboard with 6 KPIs** (FR-6) and **8 SQL queries**.
6. **Staff login with roles** (NFR-2). Passwords are stored only as salted hashes.
7. **Track my order** for customers: status, timeline and messages by order number + phone, so they don't have to ask in WhatsApp.
8. **Waitlist for sold-out sizes** (FR-4). When an admin receives stock, everyone waiting for that size is notified.

The dataset is synthetic and illustrative (prices and drops from basqa.kz, volumes are team assumptions).
