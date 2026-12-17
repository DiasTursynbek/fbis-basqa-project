# BASQA information system

FBIS (INFT3106) group project: one working information system for BASQA, a Kazakh streetwear online shop.
ERP, supply chain, CRM, e-commerce, BI and AI live in **one system with one shared database**
(Python, Streamlit, SQLite). Started as the endterm project and extended for the final exam.

Team: Bagdat Amantay (business and presentation), Bekzat Amantay (data and ERP), Dias Tursynbek (customer side),
Olim Boboev (BI and AI).

**Live demo:** https://fbis-streetwear-orders.streamlit.app (Streamlit Community Cloud; demo data resets when the server restarts)

## How to open it

```bash
pip install -r requirements.txt
python database/seed.py      # creates database/basqa.db + data/*.csv (optional: the app does it on first start)
streamlit run app.py
```

Open http://localhost:8501 (works on a phone too) and press **Sign in** in the top right.

| Role | Login | Password | Sees |
|---|---|---|---|
| Customer | customer | customer123 | Shop, My orders, Track my order (a Gold customer, so the Gold promo applies) |
| Staff | staff | staff123 | New order, Orders, Stock, Supply chain, Customers, Track my order |
| Manager | manager | manager123 | everything: Dashboard, SQL queries, AI forecast, receiving stock, **Reset demo data** |

Without signing in, a guest can use the Shop and Track my order.

## How to test it

**Automatic tests** (business rules on a temporary database, every page for every role, the demo story):

```bash
python -m unittest discover tests
```

**The demo story by hand** (about 3 minutes; start with manager → Reset demo data, then Log out):

1. On a phone or a narrow window, sign in as **customer**. In **Shop**, sold-out sizes are crossed out.
   Add **Dala Bomber, size M** (3 left in total), open the bag and press **Pay (test mode)**: the Gold promo −10%
   is applied and you get an order number.
2. **My orders** shows the new order and its status.
3. Log out and sign in as **staff**. In **Orders** the order is in the *New* column: move it to Confirmed → Packed.
   Each step writes a WhatsApp/email message. Leave it in *Packed* for now: the Dashboard counts New, Confirmed and
   Packed orders as open, so after Shipped the open-orders number goes back down.
4. **Stock** and **Supply chain**: the stock went down; sizes with 2 or fewer units in all locations together appear
   as low-stock alerts with a reorder suggestion, the supplier and the arrival date (Dala Bomber M: 3 → 2, so it is now
   on the reorder list; a size with more units left would not trigger the alert).
5. Sign in as **manager**: on the **Dashboard** the low-stock alert goes from 21 to 22 sizes, open orders from 6 to 7
   and revenue from 10.9 to 11.0 M ₸.
   In **Stock**, only the manager can receive stock; customers on the waitlist are notified.
6. **AI forecast** suggests how many of each size to sew for the next drop.

## Final exam requirements → where they are

| Requirement | In the system |
|---|---|
| Core data and ERP: customers, products, suppliers, orders, stock; an order updates stock and sales | `database/schema.sql` (11 tables); New order / Shop reserve stock; Dashboard revenue |
| Main business process with statuses | Orders: New → Confirmed → Packed → Shipped / Ready for pickup → Delivered |
| Supply chain: low-stock alert, reorder suggestion, suppliers with delivery times | Stock (alerts), Supply chain (reorder list, 20 suppliers with lead times) |
| CRM: customer groups, order history, automatic promo for one group | Customers (Bronze / Silver / Gold), My orders, Gold −10% applied at checkout |
| Customer screens: browse, cart, pay (test mode), track, works on a phone | Shop, My orders, Track my order |
| Dashboard with numbers from the system's data + the decision it supports | Dashboard: 6 KPIs, low-stock alert, 2 decisions |
| One working AI feature | AI forecast: size mix for the next drop (Ridge regression) |
| Login for 3 roles with different screens | customer, staff, manager (table above) |
| At least 20 records per main table | customers 420, suppliers 20, products 23, orders 423, order items 485, stock rows 269 |

## What is inside

| Path | What it is |
|---|---|
| `app.py` | Streamlit app: all pages and the role-based menu |
| `core.py` | Business rules: orders and stock reservation, status workflow and messages, loyalty and the Gold promo, logins for 3 roles, tracking, waitlist, reorder suggestions |
| `ui.py`, `.streamlit/config.toml` | Look and feel in the style of basqa.kz; product images are our own garment drawings in each drop's colour |
| `components/effects/` | WebGL effects built into single HTML files in `dist/`; the app falls back to CSS if they are off |
| `static/fonts/` | Inter Tight and Unbounded served locally (SIL OFL), so the demo works without internet |
| `database/schema.sql` | 11 tables: customers, suppliers, drops, products, locations, inventory, orders, order_items, notifications, staff, waitlist |
| `docs/diagrams/erd.png` | ERD of the final database (11 tables) |
| `database/seed.py` | Generates the synthetic dataset (fixed random seed, same data every time) |
| `database/queries.sql` | 8 SQL queries that answer business questions |
| `data/*.csv` | The dataset as CSV (3,715 records; logins and password hashes are not exported) |
| `ai/` | AI size forecast (`forecast.py`, notebook, HTML export) |
| `tests/` | `test_core.py` (business rules), `test_ai.py`, `test_app.py` (pages, roles, demo story) |
| `docs/` | Endterm documents: Part 1–4, architecture, report and presentation |

All data is made up (prices and drop names come from basqa.kz; volumes, customers and suppliers are invented).
There was no real pilot: "before / with the system" in the dashboard and in Q1 are simulated.
Payment runs in test mode: no real payment is made.

## Visual effects

The guest screens and the dashboard banner use WebGL effects (see `components/effects/README.md`).
If the defense laptop is slow, switch **Visual effects** off (account menu, or at the bottom of the guest page).
No BASQA photos or logo files are used: the wordmark is set in the Unbounded font.
