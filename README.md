# BASQA information system: prototype

FBIS (INFT3106) endterm group project: an information system prototype for BASQA, a Kazakh streetwear online shop. Order and stock management, SQL analytics, BI dashboard and AI demand forecasting (Python, Streamlit, SQLite).

Team: Bagdat Amantay (Business Analyst / PO), Bekzat Amantay (System Designer), Dias Tursynbek (Developer), Olim Boboev (Data & AI Analyst).

**Live demo:** https://fbis-streetwear-orders.streamlit.app (Streamlit Community Cloud; demo data resets when the server restarts)

## Run it

```bash
pip install -r requirements.txt
python database/seed.py      # creates database/basqa.db + data/*.csv (optional: the app does it on first start)
streamlit run app.py
```

Open http://localhost:8501 and log in with the **Staff login** button in the top right:

| Login | Password | Can do |
|---|---|---|
| admin | admin123 | everything, incl. receiving stock and **Reset demo data** (re-creates the database for a clean demo) |
| manager | manager123 | orders, customers, dashboard, SQL; no stock receiving, no reset |

Without logging in, a visitor sees only the customer pages: **Shop** (payment is simulated) and **Track my order** (order number + phone).

Run the tests (business rules on a temporary database, every page for every role, and the whole demo flow):

```bash
python -m unittest discover tests
```

## What is inside

| Path | What it is |
|---|---|
| `app.py` | Streamlit app: Dashboard, New order, Orders, Stock, Customers, SQL queries, AI forecast, Track my order; staff login |
| `ui.py`, `.streamlit/config.toml` | Look and feel in the style of basqa.kz: dark theme, Inter Tight, square corners, orange accent; header menu, KPI cards, catalogue cards, kanban, order timeline, footer |
| `components/effects/` | WebGL effects (ShaderGradient background, liquid-metal BASQA logo) built into single HTML files in `dist/`; the app falls back to CSS if they are off or missing |
| `static/fonts/` | Inter Tight and Unbounded served locally (SIL OFL), so the demo works without internet |
| `core.py` | Business rules: create order + reserve stock, status workflow + notifications, loyalty, staff login, order tracking, waitlist |
| `database/schema.sql` | 10 tables: the 8 from the Part 2 ERD + `staff` and `waitlist` |
| `database/seed.py` | Generates the synthetic dataset (fixed random seed, same data every time) |
| `database/queries.sql` | 8 SQL queries that answer business questions |
| `data/*.csv` | The dataset exported as CSV (3,695 records) |
| `screenshots/` | Dashboard and page screenshots for the report |
| `tests/` | Automatic tests: `test_core.py` (business rules), `test_app.py` (pages, roles, demo flow) |
| `docs/diagrams/` | System architecture (`.drawio` to edit in app.diagrams.net, `.png` for the report) |
| `docs/part3_prototype.md` | Part 3 write-up: features, dataset, queries, KPIs, decisions, demo script |
| `ai/` | Part 4 AI size-level demand forecast (`forecast.py`, `size_forecast.ipynb`, HTML export, charts) |
| `docs/part4/` | Part 4 report (`BASQA_Part4_AI_and_Change.pdf`) and Slide 6 materials |

## Features (Part 3)

1. **Automatic order saving with stock reservation** (FR-1, FR-4). Only sizes in stock can be ordered; a sold-out size is blocked before payment.
2. **Order status workflow with automatic notifications** (FR-2, FR-3). New → Confirmed → Packed → Shipped / Ready for pickup → Delivered (or Cancelled). Every change logs a WhatsApp / email message.
3. **Stock by product, size and location** (FR-4) with low-stock alerts and receiving stock.
4. **Customer CRM with loyalty** (FR-5, FR-7). Points and Bronze / Silver / Gold level update on delivery; early-access list for the next drop.
5. **BI dashboard with 6 KPIs** (FR-6) and **8 SQL queries**.
6. **Staff login with roles** (NFR-2). Passwords are stored only as salted hashes.
7. **Track my order** for customers: status, timeline and messages by order number + phone, so they don't have to ask in WhatsApp.
8. **Waitlist for sold-out sizes** (FR-4). When an admin receives stock, everyone waiting for that size is notified.
9. **Shop for customers** (TO-BE checkout from Part 2). A guest picks an item, sees only sizes in stock, pays (payment is simulated) and gets an order number for Track my order.
9. **AI size-level demand forecast** (Part 4, DSS). Ridge regression trained on sales + waitlist demand recommends the XS–XXL sewing mix per category for the next drop.

The dataset is synthetic and illustrative (prices and drops from basqa.kz, volumes are team assumptions).
There was no real pilot: "before / with the system" in the dashboard and in Q1 are simulated.

## Visual effects

The guest screen and the dashboard banner use WebGL effects (see `components/effects/README.md`).
The built files in `components/effects/dist/` are committed, so nobody needs Node to run the app.
If the defense laptop is slow, switch **Visual effects** off (account menu, or at the bottom of the guest page):
the app then shows the same design with CSS only. No BASQA photos or logo files are used: the wordmark is
set in the Unbounded font and products are shown as dark placeholders.
