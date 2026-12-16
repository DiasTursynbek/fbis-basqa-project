"""BASQA order management system: Streamlit prototype (Part 3).

Run:  streamlit run app.py
Pages (menu at the top, like the basqa.kz header):
  Dashboard      - FR-6: KPIs for the owner and the two decisions they support
  New order      - FR-1, FR-4: catalogue, only sizes in stock can be sold, waitlist for sold-out sizes
  Orders         - FR-2, FR-3: kanban by status, next-status button, message log
  Stock          - FR-4: stock by product, size and location, low-stock alerts, waitlist, receiving (admin)
  Customers      - FR-5, FR-7: CRM profile, loyalty level, early-access list
  SQL queries    - business questions answered with SQL
  Track my order - public page: a customer checks the status with order number + phone
  Shop           - customer page: buy online (payment in test mode); the CRM promo is applied automatically
  My orders      - customer page: order history and status of the logged-in customer
  Supply chain   - suppliers with lead times and reorder suggestions for low-stock items

Three roles log in with one form: customer (Shop, My orders, Track), staff (daily order and stock work)
and manager (everything, incl. dashboard, AI, receiving stock and resetting the demo). A guest can shop
and track without an account. Look and feel: .streamlit/config.toml + ui.py + components/effects.
"""

import re
import threading
from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

import core
import ui
from ai import forecast
from database import seed

st.set_page_config(page_title="BASQA · Order system", page_icon="◼", layout="wide",
                   initial_sidebar_state="collapsed")
ui.setup()

SIZE_ORDER = ["XS", "S", "M", "L", "XL", "XXL", "ONE"]
PAGES = {
    None: ["Shop", "Track my order"],                                     # guest
    "customer": ["Shop", "My orders", "Track my order"],
    "staff": ["New order", "Orders", "Stock", "Supply chain", "Customers", "Track my order"],
    "manager": ["Dashboard", "New order", "Orders", "Stock", "Supply chain", "Customers", "SQL queries",
                "AI forecast", "Track my order"],
}
kzt = ui.kzt


# ---------------------------------------------------------------- helpers
def db_ready():
    """The demo database exists, is complete and has the current schema.

    Staff logins are written last, so they show the build finished; the suppliers table and the
    customer login column show the database is not an older version (then it is rebuilt).
    """
    if not core.DB_PATH.exists():
        return False
    try:
        with core.connect() as conn:
            managers = conn.execute("SELECT COUNT(*) FROM staff WHERE role='manager'").fetchone()[0]
            suppliers = conn.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0]
            conn.execute("SELECT login, password_hash FROM customers LIMIT 1").fetchall()
            conn.execute("SELECT discount_pct, promo FROM orders LIMIT 1").fetchall()
            return managers > 0 and suppliers > 0
    except Exception:
        return False


@st.cache_resource(show_spinner=False)
def build_lock():
    return threading.Lock()   # one lock per server: two visitors never build the database at once


def get_conn():
    if not db_ready():
        with build_lock():
            if not db_ready():
                seed.build()
    return core.connect()


def q(sql, params=()):
    with get_conn() as conn:
        return pd.read_sql_query(sql, conn, params=params)


def show(data, column_config=None, **kw):
    """st.dataframe with readable column titles ("delivery_type" -> "Delivery type")."""
    frame = getattr(data, "data", data)   # a pandas Styler keeps its DataFrame in .data
    labels = {c: c if str(c).isupper() else str(c).replace("_", " ").capitalize() for c in frame.columns}
    labels.update(column_config or {})
    kw.setdefault("width", "stretch")
    kw.setdefault("hide_index", True)
    return st.dataframe(data, column_config=labels, **kw)


def dark_chart(fig, ytitle=None, height=320):
    fig.update_layout(template="plotly_dark", height=height, margin=dict(l=8, r=8, t=48, b=8),
                      plot_bgcolor=ui.BG, paper_bgcolor=ui.BG,
                      font=dict(family="Inter Tight, sans-serif", color=ui.GREY, size=13),
                      title=dict(font=dict(size=16, color=ui.WHITE)),
                      yaxis_title=ytitle, xaxis_title=None, showlegend=False, bargap=0.25)
    fig.update_yaxes(gridcolor=ui.LINE, zeroline=False)
    fig.update_xaxes(showgrid=False, tickangle=0)
    return fig


def logout():
    for key in ("role", "user", "order_id", "customer_id", "shop_last"):
        st.session_state.pop(key, None)


# ---------------------------------------------------------------- header (menu at the top)
role = st.session_state.get("role")
pages = PAGES.get(role, PAGES[None])
with st.container(key="topbar"):
    c_logo, c_nav, c_acc = st.columns([1.3, 6, 1.6], vertical_alignment="center")
    c_logo.markdown('<div class="wordmark">BASQA</div>', unsafe_allow_html=True)
    page = c_nav.radio("Menu", pages, horizontal=True, key="nav", label_visibility="collapsed")
    with c_acc.container(key="account"):
        if role is None:
            with st.popover("Sign in", width="stretch"):
                with st.form("login", border=False):
                    username = st.text_input("Username", key="login_user")
                    password = st.text_input("Password", type="password", key="login_pass")
                    if st.form_submit_button("Log in", type="primary", width="stretch"):
                        with get_conn() as conn:
                            found = core.authenticate(conn, username.strip(), password)
                        if found:
                            st.session_state.role, st.session_state.customer_id = found
                            st.session_state.user = username.strip()
                            st.session_state.pop("nav", None)          # open the first page of the new role
                            st.rerun()
                        st.error("Wrong username or password")
                with st.expander("Demo accounts"):
                    st.caption("manager / manager123 · staff / staff123 · customer / customer123")
        else:
            with st.popover(f"{st.session_state.user} · {role}", width="stretch"):
                st.toggle("Visual effects", value=True, key="effects")
                if st.button("Log out", width="stretch"):
                    logout()
                    st.rerun()
                if role == "manager" and st.button("Reset demo data", width="stretch"):
                    seed.build()
                    st.session_state.pop("cart", None)
                    st.toast("Demo database re-created")
                    st.rerun()


# =================================================================== SHOP (public, TO-BE checkout)
if page == "Shop":
    ui.effect("hero", 300, title="BASQA", tagline="Streetwear from Central Asia")
    ui.header("Shop", "Choose an item: only sizes in stock can be bought. Payment runs in test mode in this "
                      "prototype; on the real site it goes through Robokassa or Kaspi 0-0-12.",
              eyebrow="BASQA · for customers")
    me = None
    if role == "customer":
        me = q("SELECT customer_id, full_name, phone, loyalty_level FROM customers WHERE customer_id=?",
               (int(st.session_state.customer_id),)).iloc[0]
        pct, promo = core.PROMOS.get(me.loyalty_level, (0, None))
        st.markdown(f'<div class="row">Signed in as <b>{escape(me.full_name)}</b> · '
                    f'<span class="tag hot">{escape(me.loyalty_level)}</span>'
                    + (f' Your group promo <b>{escape(promo)}</b> is applied automatically at checkout.' if pct else
                       " Gold members get 10% off automatically.") + "</div>", unsafe_allow_html=True)
    if "shop_cart" not in st.session_state:
        st.session_state.shop_cart = []
    f1, f2 = st.columns(2)
    drops = q("SELECT name FROM drops ORDER BY release_date DESC")["name"].tolist()
    drop_name = f1.selectbox("Drop", drops, key="shop_drop")
    delivery = f2.radio("Delivery", ["Courier", "Pickup"], horizontal=True, key="shop_delivery",
                        captions=["from the warehouse, 1–3 days", "Zheltoksan 168A, 11:00–22:00"])
    loc_type = "Warehouse" if delivery == "Courier" else "Pickup point"
    loc = q("SELECT location_id, name FROM locations WHERE location_type = ?", (loc_type,)).iloc[0]
    if st.session_state.shop_cart and st.session_state.shop_cart[0]["location_id"] != int(loc.location_id):
        st.session_state.shop_cart = []      # stock depends on delivery type: start the bag again
        st.toast("Bag cleared: stock differs for courier and pickup")

    products = q("""SELECT p.product_id, p.name, p.category, p.price, d.name AS drop_name
                    FROM products p JOIN drops d USING(drop_id) WHERE d.name = ? ORDER BY p.price DESC""",
                 (drop_name,))
    stock = q("""SELECT product_id, size, quantity - reserved AS available FROM inventory
                 WHERE location_id = ?""", (int(loc.location_id),))
    if st.session_state.shop_cart:
        n = len(st.session_state.shop_cart)
        st.markdown(f'<div class="row">In your bag: <b>{n} item{"s" if n > 1 else ""}</b> · '
                    f'<a href="#your-bag" style="color:{ui.ACCENT}">go to checkout ↓</a></div>',
                    unsafe_allow_html=True)
    shop_col, bag_col = st.columns([3, 1.2], gap="large")
    with shop_col:
        cols = st.columns(3)
        for idx, prod in enumerate(products.itertuples()):
            sizes = stock[stock.product_id == prod.product_id].copy()
            in_bag = [it for it in st.session_state.shop_cart if it["product_id"] == prod.product_id]
            for it in in_bag:                                   # what is already in the bag is not available
                sizes.loc[sizes["size"] == it["size"], "available"] -= it["quantity"]
            sizes["o"] = sizes["size"].map(SIZE_ORDER.index)
            sizes = sizes.sort_values("o")
            chips = "".join(
                f'<span class="chip {"out" if r.available <= 0 else ("low" if r.available <= 2 else "")}">'
                f'{escape(r.size)}</span>' for r in sizes.itertuples())
            with cols[idx % 3]:
                st.markdown(f'<div class="product"><div class="ph">{ui.product_image(prod.category, prod.drop_name, prod.product_id)}'
                            f'<div class="cat">{escape(prod.category)}</div>'
                            f'<div class="drop">{escape(prod.drop_name)}</div></div>'
                            f'<div class="name">{escape(prod.name)}</div>'
                            f'<div class="slogan">BasqaStateofMind. Another Vision.</div>'
                            f'<div class="price">{kzt(prod.price)}</div>{chips}</div>', unsafe_allow_html=True)
                in_stock = sizes[sizes.available > 0]["size"].tolist()
                if in_stock:
                    size = st.selectbox("Size", in_stock, key=f"shop_size_{prod.product_id}",
                                        label_visibility="collapsed")
                    if st.button("Add to bag", key=f"shop_add_{prod.product_id}", type="primary", width="stretch"):
                        st.session_state.shop_cart.append({
                            "product_id": int(prod.product_id), "name": prod.name, "size": size,
                            "location_id": int(loc.location_id), "quantity": 1, "price": int(prod.price)})
                        st.rerun()
                else:
                    st.caption("Sold out")
                st.write("")

    with bag_col:
        with st.container(border=True, key="bag"):
            st.markdown('<div id="your-bag"><b>Your bag</b></div>', unsafe_allow_html=True)
            bag = st.session_state.shop_cart
            if not bag:
                st.caption("Empty. Pick a size and add an item.")
            for i, it in enumerate(bag):
                a, b = st.columns([4, 1], vertical_alignment="center")
                a.markdown(f'<div style="font-size:.85rem"><b>{escape(it["name"]).upper()}</b><br>'
                           f'<span class="muted">size {escape(it["size"])}</span><br>{kzt(it["price"])}</div>',
                           unsafe_allow_html=True)
                if b.button("✕", key=f"shop_rm_{i}", type="tertiary"):
                    bag.pop(i)
                    st.rerun()
            if bag:
                total = sum(it["price"] * it["quantity"] for it in bag)
                pct = core.PROMOS.get(me.loyalty_level, (0, None))[0] if me is not None else 0
                if pct:
                    st.markdown(f'<span class="muted" style="text-decoration:line-through">{kzt(total)}</span> '
                                f'<span class="tag hot">-{pct}%</span>', unsafe_allow_html=True)
                    total = round(total * (100 - pct) / 100)
                st.markdown(f'<div class="page-title" style="font-size:1.7rem">{kzt(total)}</div>',
                            unsafe_allow_html=True)
                with st.form("checkout", border=False):
                    if me is None:
                        name = st.text_input("Full name", max_chars=80)
                        phone = st.text_input("Phone (WhatsApp)", placeholder="+7 7__ ___ ____", max_chars=20)
                        city = st.selectbox("City", list(seed.CITIES))
                    pay = st.radio("Payment (test mode)", ["Card (Robokassa)", "Kaspi 0-0-12"])
                    paid = st.form_submit_button("Pay (test mode)", type="primary", width="stretch")
                if paid:
                    conn = get_conn()
                    try:
                        if me is None:
                            cid = core.find_or_create_customer(conn, name, phone, city)
                        else:
                            cid, phone = int(me.customer_id), me.phone
                        oid = core.create_order(conn, cid, "Website", delivery, bag, apply_promo=True)
                        st.session_state.shop_cart = []
                        st.session_state.shop_last = {"order": oid, "phone": phone.strip()}
                        st.rerun()
                    except (ValueError, core.OutOfStock) as e:
                        st.error(str(e))
                    finally:
                        conn.close()
        last = st.session_state.get("shop_last")
        if last:
            st.success(f"Paid! Order #{last['order']} is saved and your sizes are reserved. "
                       f"We sent the order number to WhatsApp.")
            st.caption(f"Follow it on Track my order with number {last['order']} and phone {last['phone']}.")


# =================================================================== TRACK MY ORDER (public)
elif page == "Track my order":
    ui.effect("hero", 380, title="BASQA", tagline="Streetwear from Central Asia")
    st.markdown('<div class="howto">'
                '<div class="card"><div class="num">01</div><h4>You paid on the website</h4>'
                '<p>Checkout on basqa.kz with Robokassa or Kaspi 0-0-12.</p></div>'
                '<div class="card"><div class="num">02</div><h4>You got the order number</h4>'
                '<p>It comes in WhatsApp (or by email) right after payment.</p></div>'
                '<div class="card"><div class="num">03</div><h4>Follow the status here</h4>'
                '<p>No need to write to a manager. Every step is shown below.</p></div></div>',
                unsafe_allow_html=True)
    ui.header("Track my order", "Enter your order number and the phone you used for the order.",
              eyebrow="BASQA · for customers")
    with st.form("track"):
        t1, t2 = st.columns(2)
        number = t1.number_input("Order number", min_value=1, step=1)
        phone = t2.text_input("Phone", placeholder="+7 7__ ___ ____")
        go = st.form_submit_button("Check status", type="primary")
    if go:
        with get_conn() as conn:
            found = core.track_order(conn, int(number), phone)
        if found is None:
            st.error("No order with this number and phone.")
        else:
            o = found["order"]
            with st.container(border=True):
                st.subheader(f"Order #{o['order_id']}: {o['status']}")
                pickup = o["delivery_type"] == "Pickup"
                steps = [("Paid", o["created_at"]), ("Confirmed", o["confirmed_at"]), ("Packed", o["packed_at"]),
                         ("Ready for pickup" if pickup else "Shipped", o["shipped_at"]),
                         ("Delivered", o["delivered_at"])]
                cancelled = bool(o["cancelled_at"])
                if cancelled:
                    steps.append(("Cancelled", o["cancelled_at"]))
                current = {"New": "Paid", "Delivered": None, "Cancelled": None}.get(o["status"], o["status"])
                ui.timeline(steps, current, cancelled)
                st.markdown("".join(f'<span class="tag">{escape(i["name"])} · {escape(i["size"])} × {i["quantity"]}</span>'
                                    for i in found["items"]), unsafe_allow_html=True)
            ui.section("Messages we sent you")
            for m in found["messages"]:
                ui.row(m["message"], ui.fmt_dt(m["sent_at"]))


# =================================================================== DASHBOARD
elif page == "Dashboard":
    ui.effect("banner", 170, title="Dashboard", subtitle="Weekly review for the owner · synthetic data, 2026")
    st.write("")

    proc = q("""SELECT created_at, (julianday(shipped_at) - julianday(created_at)) * 24 AS hours
                FROM orders WHERE shipped_at IS NOT NULL""")
    proc["with_system"] = proc.created_at >= "2026-09-01"   # simulated start of the system
    before_h = proc.loc[~proc.with_system, "hours"].mean()
    after_h = proc.loc[proc.with_system, "hours"].mean()

    sell = q("""WITH sold AS (SELECT p.drop_id, SUM(oi.quantity) s FROM order_items oi
                  JOIN orders o ON o.order_id=oi.order_id AND o.status<>'Cancelled'
                  JOIN products p USING(product_id) GROUP BY p.drop_id),
                 left_ AS (SELECT p.drop_id, SUM(i.quantity-i.reserved) a FROM inventory i
                  JOIN products p USING(product_id) GROUP BY p.drop_id)
                SELECT d.name AS drop_name, d.release_date, 100.0*s/(s+a) AS sell_through
                FROM drops d JOIN sold USING(drop_id) JOIN left_ USING(drop_id) ORDER BY d.release_date""")
    avg_sell = sell.sell_through.iloc[:-1].mean()   # finished drops (the newest one is still selling)

    so = q("""SELECT size, 100.0*SUM(av=0)/COUNT(*) AS rate FROM
              (SELECT product_id, size, SUM(quantity-reserved) av FROM inventory GROUP BY product_id, size)
              WHERE size <> 'ONE' GROUP BY size""")
    total_so = q("""SELECT 100.0*SUM(av=0)/COUNT(*) FROM
                    (SELECT product_id, size, SUM(quantity-reserved) av FROM inventory GROUP BY product_id, size)""").iloc[0, 0]
    rep = q("""SELECT 100.0*SUM(n>=2)/COUNT(*) AS rate FROM
               (SELECT customer_id, COUNT(*) n FROM orders WHERE status<>'Cancelled' GROUP BY customer_id)""").iloc[0, 0]
    rev = q("""SELECT channel, SUM(total_amount) AS revenue FROM orders WHERE status<>'Cancelled'
               GROUP BY channel ORDER BY revenue DESC""")
    open_orders = q("SELECT COUNT(*) FROM orders WHERE status IN ('New','Confirmed','Packed')").iloc[0, 0]

    with get_conn() as conn:
        low = core.reorder_suggestions(conn)
    if low:
        st.markdown(f'<div class="row"><b>Low-stock alert:</b> {len(low)} product sizes have '
                    f'{core.REORDER_LEVEL} or fewer units left. See Supply chain for the reorder list.</div>',
                    unsafe_allow_html=True)
    ui.kpis([
        {"label": "Order processing time", "value": f"{after_h:.0f} h", "accent": True,
         "note": f'<span class="good">{after_h - before_h:+.0f} h</span> vs before the system (simulated)'},
        {"label": "Sell-through per drop", "value": f"{avg_sell:.0f}%", "note": "finished drops, sold ÷ produced"},
        {"label": "Stock-out rate", "value": f"{total_so:.0f}%", "note": "product sizes with 0 units"},
        {"label": "Repeat customers", "value": f"{rep:.0f}%", "note": "buyers with 2+ orders"},
        {"label": "Revenue 2026", "value": f"{rev.revenue.sum() / 1e6:.1f} M ₸", "note": "non-cancelled orders"},
        {"label": "Open orders", "value": int(open_orders), "note": "New, Confirmed, Packed"},
    ])

    c1, c2 = st.columns(2, gap="medium")
    proc["month"] = proc.created_at.str[:7]
    monthly = proc.groupby(["month", "with_system"], as_index=False)["hours"].mean().sort_values("month")
    monthly["label"] = pd.to_datetime(monthly.month).dt.strftime("%b")
    fig = px.bar(monthly, x="label", y="hours", color="with_system", title="Order processing time by month, hours",
                 color_discrete_map={False: "#4C4C4C", True: ui.WHITE},
                 category_orders={"label": monthly.label.tolist()})
    start_x = (monthly.month < "2026-09").sum() - 0.5   # between Aug and Sep
    fig.add_vline(x=start_x, line_dash="dot", line_color=ui.ACCENT)
    fig.add_annotation(x=start_x, y=monthly.hours.max(), text=" system from Sep (simulated)", showarrow=False,
                       xanchor="left", font=dict(color=ui.ACCENT))
    c1.plotly_chart(dark_chart(fig, "hours"), width="stretch")

    newest = sell.drop_name.iloc[-1]
    best = sell.iloc[:-1].sell_through.max()
    sell["kind"] = ["current" if d == newest else ("best" if v == best else "finished")
                    for d, v in zip(sell.drop_name, sell.sell_through)]
    fig = px.bar(sell, x="drop_name", y="sell_through", color="kind", title="Sell-through per drop, %",
                 color_discrete_map={"finished": ui.WHITE, "best": ui.ACCENT, "current": "#4C4C4C"},
                 text=sell.sell_through.round(0).astype(int).astype(str) + "%",
                 category_orders={"drop_name": sell.drop_name.tolist()})
    fig.update_traces(textposition="outside", cliponaxis=False)
    c2.plotly_chart(dark_chart(fig, "%"), width="stretch")

    c3, c4 = st.columns(2, gap="medium")
    worst = so.rate.max()
    so["kind"] = so.rate.eq(worst).map({True: "worst", False: "other"})
    fig = px.bar(so, x="size", y="rate", color="kind", title="Stock-out rate by size, %",
                 color_discrete_map={"worst": ui.ACCENT, "other": ui.WHITE},
                 text=so.rate.round(0).astype(int).astype(str) + "%",
                 category_orders={"size": [s for s in SIZE_ORDER if s in set(so["size"])]})
    fig.update_traces(textposition="outside", cliponaxis=False)
    c3.plotly_chart(dark_chart(fig, "%"), width="stretch")

    rev["share"] = (100 * rev.revenue / rev.revenue.sum()).round(0).astype(int).astype(str) + "%"
    rev["kind"] = ["top" if i == 0 else "other" for i in range(len(rev))]
    fig = px.bar(rev.sort_values("revenue"), x="revenue", y="channel", orientation="h", color="kind",
                 title="Revenue by channel, ₸", color_discrete_map={"top": ui.ACCENT, "other": ui.WHITE}, text="share")
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig = dark_chart(fig)
    fig.update_xaxes(gridcolor=ui.LINE, range=[0, rev.revenue.max() * 1.15])
    c4.plotly_chart(fig, width="stretch")

    ui.section("Decisions this dashboard supports")
    d1, d2 = st.columns(2, gap="medium")
    with d1:
        ui.card("Which sizes to restock or move this week",
                '<span class="tag hot">operational</span><span class="tag">structured</span>'
                "<p><b>Who:</b> manager, every day or week<br><b>Data:</b> stock-out rate by size, low-stock alerts "
                "(Q3, Q7)<br><b>Rule:</b> 2 or fewer units at the pickup point → move from the warehouse; "
                "sold out everywhere → restock list.</p>", arrow=True)
    with d2:
        ui.card("How many of each size to produce for the next drop",
                '<span class="tag hot">managerial</span><span class="tag">semi-structured</span>'
                "<p><b>Who:</b> owner with the production partner, before each drop<br><b>Data:</b> sell-through, "
                "size share, stock-outs (Q2, Q3, Q8) + AI forecast (Part 4)<br><b>Why semi-structured:</b> the data "
                "gives the size mix, but the owner also judges design, season and budget.</p>", arrow=True)


# =================================================================== NEW ORDER
elif page == "New order":
    ui.header("New order", "Pick the customer, add items from the catalogue and save the paid order. "
                           "Only sizes in stock can be sold.", req="FR-1 · FR-4")
    if "cart" not in st.session_state:
        st.session_state.cart = []

    with st.container(border=True):
        customers = q("SELECT customer_id, full_name, phone, loyalty_level FROM customers ORDER BY full_name")
        col1, col2, col3, col4 = st.columns([2.4, 1, 1, 1])
        mode = col1.radio("Customer", ["Existing", "New"], horizontal=True)
        if mode == "Existing":
            labels = {f"{r.full_name} · {r.phone} · {r.loyalty_level}": r.customer_id for r in customers.itertuples()}
            customer_label = col1.selectbox("Find customer", list(labels))
            customer_id = labels[customer_label]
        else:
            n1, n2, n3 = col1.columns(3)
            new_name = n1.text_input("Full name")
            new_phone = n2.text_input("Phone (WhatsApp)", "+7 7")
            new_city = n3.selectbox("City", list(seed.CITIES))
            customer_id = None
        channel = col2.selectbox("Channel", core.CHANNELS)
        delivery = col3.selectbox("Delivery", ["Courier", "Pickup"])
        notify = col4.selectbox("Notify by", ["WhatsApp", "Email"])

    cat, cart_col = st.columns([3, 1.15], gap="large")
    with cat:
        f1, f2 = st.columns(2)
        drops = q("SELECT drop_id, name FROM drops ORDER BY release_date DESC")
        drop_name = f1.selectbox("Drop", drops["name"])
        locations = q("SELECT location_id, name FROM locations")
        loc_name = f2.selectbox("Take from", locations["name"])
        location_id = int(locations.loc[locations["name"] == loc_name, "location_id"].iloc[0])

        products = q("""SELECT p.product_id, p.name, p.category, p.price, d.name AS drop_name
                        FROM products p JOIN drops d USING(drop_id) WHERE d.name = ? ORDER BY p.price DESC""",
                     (drop_name,))
        stock = q("""SELECT i.product_id, i.size, i.quantity - i.reserved AS available FROM inventory i
                     JOIN products p USING(product_id) JOIN drops d USING(drop_id)
                     WHERE d.name = ? AND i.location_id = ?""", (drop_name, location_id))
        cols = st.columns(4)
        for idx, prod in enumerate(products.itertuples()):
            sizes = stock[stock.product_id == prod.product_id].copy()
            sizes["o"] = sizes["size"].map(SIZE_ORDER.index)
            sizes = sizes.sort_values("o")
            chips = "".join(
                f'<span class="chip {"out" if r.available <= 0 else ("low" if r.available <= 2 else "")}">'
                f'{escape(r.size)} {max(int(r.available), 0)}</span>' for r in sizes.itertuples())
            with cols[idx % 4]:
                st.markdown(f'<div class="product"><div class="ph">{ui.product_image(prod.category, prod.drop_name, prod.product_id)}'
                            f'<div class="cat">{escape(prod.category)}</div>'
                            f'<div class="drop">{escape(prod.drop_name)}</div></div>'
                            f'<div class="name">{escape(prod.name)}</div>'
                            f'<div class="slogan">BasqaStateofMind. Another Vision.</div>'
                            f'<div class="price">{kzt(prod.price)}</div>{chips or "<span class=muted>not stocked here</span>"}'
                            f'</div>', unsafe_allow_html=True)
                in_stock = sizes[sizes.available > 0]["size"].tolist()
                if in_stock:
                    size = st.selectbox("Size", in_stock, key=f"size_{prod.product_id}", label_visibility="collapsed")
                    if st.button("Add", key=f"add_{prod.product_id}", type="primary", width="stretch"):
                        st.session_state.cart.append({
                            "product_id": int(prod.product_id), "name": prod.name, "size": size,
                            "location_id": location_id, "location": loc_name, "quantity": 1,
                            "price": int(prod.price)})
                        st.rerun()
                else:
                    st.caption("Sold out here")
                sold_out = sizes[sizes.available <= 0]["size"].tolist()
                if sold_out and customer_id is not None:
                    with st.popover("Join waitlist", width="stretch"):
                        wait_size = st.selectbox("Size to wait for", sold_out, key=f"wait_{prod.product_id}")
                        if st.button("Notify when back", key=f"waitbtn_{prod.product_id}"):
                            with get_conn() as conn:
                                added = core.add_to_waitlist(conn, customer_id, int(prod.product_id), wait_size)
                            if added:
                                st.success(f"{customer_label.split(' · ')[0]} is on the waitlist for "
                                           f"{prod.name}, size {wait_size}.")
                            else:
                                st.info("This customer is already waiting for this size.")
                st.write("")

    with cart_col:
        with st.container(border=True, key="cart"):
            st.markdown("**Cart**")
            cart = st.session_state.cart
            if not cart:
                st.caption("Empty. Add items from the catalogue.")
            for i, it in enumerate(cart):
                a, b = st.columns([4, 1], vertical_alignment="center")
                a.markdown(f'<div style="font-size:.85rem"><b>{escape(it["name"]).upper()}</b><br>'
                           f'<span class="muted">{escape(it["size"])} · {escape(it["location"])}</span><br>'
                           f'{kzt(it["price"] * it["quantity"])}</div>', unsafe_allow_html=True)
                if b.button("✕", key=f"rm_{i}", type="tertiary"):
                    cart.pop(i)
                    st.rerun()
            if cart:
                total = sum(it["price"] * it["quantity"] for it in cart)
                if customer_id is not None:
                    with get_conn() as conn:
                        pct, promo = core.promo_for(conn, customer_id)
                    if pct:
                        st.markdown(f'<span class="tag hot">{escape(promo)}</span> applied automatically',
                                    unsafe_allow_html=True)
                        total = round(total * (100 - pct) / 100)
                st.markdown(f'<div class="page-title" style="font-size:1.7rem">{kzt(total)}</div>',
                            unsafe_allow_html=True)
                if st.button("Save paid order", type="primary", width="stretch"):
                    conn = get_conn()
                    try:
                        if customer_id is None:
                            if not new_name.strip() or len(new_phone) < 10:
                                st.error("Enter the new customer's name and phone")
                                st.stop()
                            with conn:
                                customer_id = conn.execute(
                                    "INSERT INTO customers (full_name, phone, city, created_at) VALUES (?,?,?,?)",
                                    (new_name.strip(), new_phone.strip(), new_city, core.now())).lastrowid
                        oid = core.create_order(conn, customer_id, channel, delivery, cart, notify_channel=notify,
                                                apply_promo=True)
                        msg = conn.execute("SELECT message FROM notifications WHERE order_id=?", (oid,)).fetchone()[0]
                        st.session_state.cart = []
                        st.session_state.order_id = oid
                        st.success(f"Order #{oid} saved, stock reserved.")
                        st.info(f"Sent to the customer by {notify}: “{msg}”")
                    except core.OutOfStock as e:
                        st.error(f"Not saved: {e}")
                    except Exception as e:  # e.g. duplicate phone
                        st.error(f"Not saved: {e}")
                    finally:
                        conn.close()
                if st.button("Clear cart", width="stretch"):
                    st.session_state.cart = []
                    st.rerun()


# =================================================================== ORDERS
elif page == "Orders":
    ui.header("Orders", "Every paid order moves along one workflow. Each step sends the customer a message.",
              req="FR-2 · FR-3")
    lanes = [("New", ["New"]), ("Confirmed", ["Confirmed"]), ("Packed", ["Packed"]),
             ("Shipped / pickup", ["Shipped", "Ready for pickup"]), ("Delivered", ["Delivered"])]
    allo = q("""SELECT o.order_id, o.created_at, c.full_name AS customer, o.channel, o.delivery_type, o.status,
                       o.total_amount FROM orders o JOIN customers c USING(customer_id)
                ORDER BY o.created_at DESC""")
    open_ids = allo[allo.status.isin(["New", "Confirmed", "Packed"])].order_id
    if "order_id" not in st.session_state or st.session_state.order_id not in set(allo.order_id):
        st.session_state.order_id = int(open_ids.iloc[0]) if len(open_ids) else int(allo.order_id.iloc[0])

    lane_cols = st.columns(len(lanes), gap="small")
    for (title, statuses), col in zip(lanes, lane_cols):
        sub = allo[allo.status.isin(statuses)]
        with col:
            st.markdown(f'<div class="lane-title{" hot" if title == "New" else ""}"><span>{title}</span>'
                        f'<span>{len(sub)}</span></div>', unsafe_allow_html=True)
            for r in sub.head(6).itertuples():
                sel = " sel" if r.order_id == st.session_state.order_id else ""
                st.markdown(f'<div class="ocard{sel}"><div class="top"><span>#{r.order_id}</span>'
                            f'<span>{kzt(r.total_amount)}</span></div><div>{escape(r.customer)}</div>'
                            f'<div class="sub">{escape(r.channel)} · {escape(r.delivery_type)} · '
                            f'{ui.fmt_dt(r.created_at)}</div></div>', unsafe_allow_html=True)
                if st.button("Open →", key=f"open_{r.order_id}", type="tertiary"):
                    st.session_state.order_id = int(r.order_id)
                    st.rerun()
            if sub.empty:
                st.caption("No orders here")
            if len(sub) > 6:
                st.caption(f"+{len(sub) - 6} more")

    st.write("")
    f1, _ = st.columns([1, 3])
    picked = f1.number_input("Open order #", min_value=1, step=1, value=int(st.session_state.order_id))
    if picked != st.session_state.order_id and picked in set(allo.order_id):
        st.session_state.order_id = int(picked)
    oid = int(st.session_state.order_id)
    order = q("SELECT o.*, c.full_name, c.phone FROM orders o JOIN customers c USING(customer_id) WHERE order_id=?",
              (oid,)).iloc[0]
    left, right = st.columns([3, 2], gap="large")
    with left:
        with st.container(border=True):
            st.markdown(f'<div class="page-title" style="font-size:1.6rem">Order #{oid} {ui.badge(order.status)}</div>'
                        f'<div class="muted">{escape(order.full_name)} · {escape(order.phone)} · '
                        f'{escape(order.delivery_type)} · {kzt(order.total_amount)}</div>', unsafe_allow_html=True)
            items = q("""SELECT p.name AS product, oi.size, l.name AS location, oi.quantity, oi.unit_price
                         FROM order_items oi JOIN products p USING(product_id) JOIN locations l USING(location_id)
                         WHERE order_id=?""", (oid,))
            show(items, {"unit_price": st.column_config.NumberColumn("Price, ₸", format="localized")})
            next_steps = core.WORKFLOW[order.status]
            if order.delivery_type == "Courier":
                next_steps = [s for s in next_steps if s != "Ready for pickup"]
            else:
                next_steps = [s for s in next_steps if s != "Shipped"]
            forward = [s for s in next_steps if s != "Cancelled"]
            b1, b2 = st.columns([3, 1])
            for status in forward:
                if b1.button(f"→ {status}", type="primary", width="stretch"):
                    with get_conn() as conn:
                        core.change_status(conn, oid, status)
                    st.toast(f"Order #{oid}: {status}. Customer notified.")
                    st.rerun()
            if "Cancelled" in next_steps and b2.button("Cancel", width="stretch"):
                with get_conn() as conn:
                    core.change_status(conn, oid, "Cancelled")
                st.toast(f"Order #{oid} cancelled. Stock released.")
                st.rerun()
            if not next_steps:
                st.caption("Final status, nothing to do.")
    with right:
        ui.section("Messages to the customer")
        log = q("SELECT sent_at, channel, message FROM notifications WHERE order_id=? ORDER BY notification_id",
                (oid,))
        for r in log.itertuples():
            ui.row(r.message, f"{ui.fmt_dt(r.sent_at)} · {r.channel}")


# =================================================================== STOCK
elif page == "Stock":
    ui.header("Stock", "Units available for sale by product, size and location (on hand minus reserved).", req="FR-4")
    drops = q("SELECT name FROM drops ORDER BY release_date DESC")["name"].tolist()
    c1, c2 = st.columns(2)
    drop = c1.selectbox("Drop", drops)
    loc = c2.selectbox("Location", ["All locations"] + q("SELECT name FROM locations")["name"].tolist())
    sql = """SELECT p.name AS product, i.size, SUM(i.quantity - i.reserved) AS available
             FROM inventory i JOIN products p USING(product_id) JOIN drops d USING(drop_id)
             JOIN locations l USING(location_id)
             WHERE d.name = ? {loc} GROUP BY p.name, i.size"""
    params = [drop]
    if loc != "All locations":
        sql = sql.format(loc="AND l.name = ?")
        params.append(loc)
    else:
        sql = sql.format(loc="")
    data = q(sql, params)
    table = data.pivot(index="product", columns="size", values="available")
    sizes = [s for s in SIZE_ORDER if s in table.columns]
    rows = []
    for product, r in table[sizes].iterrows():
        cells = []
        for s in sizes:
            v = r[s]
            if pd.isna(v):
                cells.append('<td class="ok">–</td>')
            else:
                cls = "out" if v <= 0 else ("low" if v <= 2 else "ok")
                cells.append(f'<td class="{cls}">{int(v)}</td>')
        rows.append(f"<tr><td>{escape(product)}</td>{''.join(cells)}</tr>")
    st.markdown(f'<div class="scroll"><table class="heat"><tr><th>Product</th>{"".join(f"<th>{s}</th>" for s in sizes)}'
                f'</tr>{"".join(rows)}</table></div>'
                '<div style="margin-top:8px"><span class="tag out">sold out</span><span class="tag low">2 or fewer</span></div>',
                unsafe_allow_html=True)

    a, b = st.columns([3, 2], gap="large")
    with a:
        ui.section("Low-stock alerts", "current drops")
        alerts = q("""SELECT p.name AS product, i.size, l.name AS location, i.quantity - i.reserved AS available
                      FROM inventory i JOIN products p USING(product_id) JOIN locations l USING(location_id)
                      JOIN drops d USING(drop_id)
                      WHERE i.quantity - i.reserved <= 2 AND d.release_date >= '2026-09-01'
                      ORDER BY available, product""")
        for r in alerts.head(8).itertuples():
            ui.row(f"{r.product} · {r.size} — {r.available} left", r.location, calm=r.available > 0)
        if len(alerts) > 8:
            with st.expander(f"All {len(alerts)} alerts"):
                show(alerts)
    with b:
        ui.section("Waitlist", drop)
        wait = q("""SELECT p.name AS product, w.size, COUNT(*) AS waiting, MIN(w.created_at) AS since
                    FROM waitlist w JOIN products p USING(product_id) JOIN drops d USING(drop_id)
                    WHERE w.notified_at IS NULL AND d.name = ?
                    GROUP BY p.name, w.size ORDER BY waiting DESC""", (drop,))
        if wait.empty:
            st.caption("Nobody is waiting for this drop.")
        for r in wait.itertuples():
            ui.row(f"{r.product} · {r.size} — {r.waiting} waiting", f"since {ui.fmt_dt(r.since)}")

    ui.section("Receive stock", "manager")
    if role != "manager":
        st.caption("Only a manager can receive stock.")
    else:
        inv = q("""SELECT i.inventory_id, p.name || ' · ' || i.size || ' · ' || l.name AS label
                   FROM inventory i JOIN products p USING(product_id) JOIN locations l USING(location_id)
                   JOIN drops d USING(drop_id) WHERE d.name = ? ORDER BY label""", (drop,))
        with st.container(border=True):
            r1, r2, r3 = st.columns([4, 1, 1], vertical_alignment="bottom")
            target = r1.selectbox("Item", inv["label"])
            add = r2.number_input("Units", 1, 500, 5)
            if r3.button("Add", type="primary", width="stretch"):
                inv_id = int(inv.loc[inv["label"] == target, "inventory_id"].iloc[0])
                with get_conn() as conn:
                    notified = core.receive_stock(conn, inv_id, int(add))
                st.toast(f"+{add} units: {target}" + (f". {notified} waiting customers notified." if notified else ""))
                st.rerun()


# =================================================================== CUSTOMERS
elif page == "Customers":
    ui.header("Customers", "One profile per buyer across the website, Instagram, WhatsApp and pop-ups. "
                           "Automatic promo: Gold members get 10% off every order at checkout.",
              req="FR-5 · FR-7")
    crm = q("""SELECT c.customer_id, c.full_name, c.phone, c.city, c.loyalty_level, c.loyalty_points,
                      COUNT(o.order_id) AS orders, COALESCE(SUM(o.total_amount),0) AS total_spent,
                      MAX(o.created_at) AS last_order
               FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id AND o.status <> 'Cancelled'
               GROUP BY c.customer_id ORDER BY total_spent DESC""")
    ui.kpis([
        {"label": "Customers", "value": len(crm), "accent": True},
        {"label": "Gold", "value": int((crm.loyalty_level == "Gold").sum()), "note": "from 150 000 ₸"},
        {"label": "Silver", "value": int((crm.loyalty_level == "Silver").sum()), "note": "from 50 000 ₸"},
        {"label": "Never ordered", "value": int((crm.orders == 0).sum()), "note": "1 point per 100 ₸"},
    ])
    c1, c2 = st.columns(2)
    level = c1.multiselect("Level", ["Gold", "Silver", "Bronze"], default=["Gold", "Silver", "Bronze"])
    search = c2.text_input("Search name or phone")
    view = crm[crm.loyalty_level.isin(level)]
    if search:
        view = view[view.full_name.str.contains(search, case=False, regex=False)
                    | view.phone.str.contains(search, regex=False)]
    view = view.reset_index(drop=True)

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.caption("Select a row to open the profile.")
        event = show(view[["full_name", "phone", "city", "loyalty_level", "orders", "total_spent"]], height=380,
                     column_config={"total_spent": st.column_config.NumberColumn("Total spent, ₸", format="localized"),
                                    "loyalty_level": "Level"},
                     on_select="rerun", selection_mode="single-row", key="crm_table")
    with right:
        chosen = event.selection.rows if event is not None and hasattr(event, "selection") else []
        if len(view):
            c = view.iloc[chosen[0] if chosen else 0]
            with st.container(border=True):
                st.markdown(f'<div class="page-title" style="font-size:1.5rem">{escape(c.full_name)}'
                            f'<span class="tag hot">{escape(c.loyalty_level)}</span></div>'
                            f'<div class="muted">{escape(c.phone)} · {escape(c.city)}</div>', unsafe_allow_html=True)
                ui.kpis([{"label": "Points", "value": int(c.loyalty_points)},
                         {"label": "Orders", "value": int(c.orders)},
                         {"label": "Spent", "value": kzt(c.total_spent)}], small=True)
                hist = q("""SELECT o.order_id, substr(o.created_at, 1, 10) AS date, o.status, o.total_amount,
                                   GROUP_CONCAT(p.name || ' (' || oi.size || ')', ', ') AS items
                            FROM orders o JOIN order_items oi USING(order_id) JOIN products p USING(product_id)
                            WHERE o.customer_id=? GROUP BY o.order_id ORDER BY o.created_at DESC""",
                         (int(c.customer_id),))
                show(hist, {"order_id": st.column_config.NumberColumn("#", format="%d"),
                            "total_amount": st.column_config.NumberColumn("Total, ₸", format="localized"),
                            "items": st.column_config.TextColumn("Items", width="large")})

    ui.section("Early access for the next drop", "FR-7")
    st.caption("Gold and Silver customers who bought in the last 6 months get a personal early-access link.")
    early = crm[(crm.loyalty_level.isin(["Gold", "Silver"])) & (crm.last_order >= "2026-06-08")]
    ecols = st.columns(4)
    for i, r in enumerate(early.head(8).itertuples()):
        with ecols[i % 4]:
            ui.card(r.full_name, f'<span class="tag hot">{escape(r.loyalty_level)}</span>'
                                 f'<p>{int(r.orders)} orders · {kzt(r.total_spent)}</p>', arrow=True)
    if len(early) > 8:
        st.caption(f"+{len(early) - 8} more customers on the list")


# =================================================================== MY ORDERS (customer)
elif page == "My orders":
    cid = int(st.session_state.customer_id)
    me = q("SELECT full_name, phone, loyalty_level, loyalty_points FROM customers WHERE customer_id=?", (cid,)).iloc[0]
    ui.header("My orders", f"{me.full_name} · {me.loyalty_level} member · {int(me.loyalty_points)} points",
              eyebrow="BASQA · for customers")
    mine = q("""SELECT o.order_id, substr(o.created_at, 1, 10) AS date, o.status, o.total_amount, o.promo,
                       GROUP_CONCAT(p.name || ' (' || oi.size || ')', ', ') AS items
                FROM orders o JOIN order_items oi USING(order_id) JOIN products p USING(product_id)
                WHERE o.customer_id=? GROUP BY o.order_id ORDER BY o.created_at DESC""", (cid,))
    mine["promo"] = mine["promo"].fillna("—")
    if mine.empty:
        st.caption("No orders yet. Your orders from the Shop will appear here.")
    else:
        show(mine, {"order_id": st.column_config.NumberColumn("#", format="%d"),
                    "total_amount": st.column_config.NumberColumn("Total, ₸", format="localized"),
                    "items": st.column_config.TextColumn("Items", width="large")})
        pick = st.selectbox("Order", mine["order_id"].tolist(), format_func=lambda x: f"#{x}")
        with get_conn() as conn:
            found = core.track_order(conn, int(pick), me.phone)
        o = found["order"]
        with st.container(border=True):
            st.subheader(f"Order #{o['order_id']}: {o['status']}")
            pickup = o["delivery_type"] == "Pickup"
            steps = [("Paid", o["created_at"]), ("Confirmed", o["confirmed_at"]), ("Packed", o["packed_at"]),
                     ("Ready for pickup" if pickup else "Shipped", o["shipped_at"]), ("Delivered", o["delivered_at"])]
            cancelled = bool(o["cancelled_at"])
            if cancelled:
                steps.append(("Cancelled", o["cancelled_at"]))
            current = {"New": "Paid", "Delivered": None, "Cancelled": None}.get(o["status"], o["status"])
            ui.timeline(steps, current, cancelled)


# =================================================================== SUPPLY CHAIN
elif page == "Supply chain":
    ui.header("Supply chain", "Low-stock items with a reorder suggestion, and the suppliers who make them.",
              req="Week 3")
    with get_conn() as conn:
        sugg = pd.DataFrame(core.reorder_suggestions(conn))
    sup = q("""SELECT s.name AS supplier, s.supplies, s.country, s.city, s.lead_time_days, s.contact,
                      COUNT(p.product_id) AS products
               FROM suppliers s LEFT JOIN products p USING(supplier_id)
               GROUP BY s.supplier_id ORDER BY products DESC, s.lead_time_days""")
    ui.kpis([
        {"label": "Items to reorder", "value": len(sugg), "accent": True, "note": f"{core.REORDER_LEVEL} or fewer units left"},
        {"label": "Units to order", "value": int(sugg.suggested_qty.sum()) if len(sugg) else 0, "note": "suggested total"},
        {"label": "Suppliers", "value": len(sup), "note": "sewing, fabric, print, delivery"},
        {"label": "Avg lead time", "value": f"{sup.lead_time_days.mean():.0f} days", "note": "order → delivery"},
    ])
    ui.section("Reorder suggestions", "current drops")
    st.caption("Suggested quantity = units sold in the last 30 days + customers waiting (at least "
               f"{core.MIN_BATCH}), minus what is still available.")
    if sugg.empty:
        st.caption("Nothing to reorder right now.")
    else:
        show(sugg[["product", "size", "available", "sold_30d", "waiting", "suggested_qty", "supplier",
                   "lead_time_days", "arrives_by"]],
             {"suggested_qty": st.column_config.NumberColumn("Order now", format="%d"),
              "lead_time_days": st.column_config.NumberColumn("Lead time, days", format="%d"),
              "sold_30d": "Sold, 30 days", "arrives_by": "Arrives by"}, height=360)
    ui.section("Suppliers")
    show(sup, {"lead_time_days": st.column_config.NumberColumn("Lead time, days", format="%d")}, height=420)


# =================================================================== SQL
elif page == "SQL queries":
    ui.header("SQL queries", "Eight business questions answered straight from the order database.")
    text = (core.ROOT / "database" / "queries.sql").read_text(encoding="utf-8")
    parts = re.split(r"^-- (Q\d+): (.*)$", text, flags=re.M)[1:]
    queries = [(parts[i], parts[i + 1], parts[i + 2].strip()) for i in range(0, len(parts), 3)]
    for num, question, sql in queries:
        with st.expander(f"**{num}.** {question}", expanded=(num == "Q1")):
            st.code(sql, language="sql")
            show(q(sql))


# =================================================================== AI FORECAST (Part 4)
elif page == "AI forecast":
    ui.header(
        "AI size forecast",
        "Part 4 proof of concept: Ridge regression trained on sales + waitlist demand predicts "
        "the optimal size mix (XS–XXL) for the next drop.",
        eyebrow="BASQA · Decision Support (Part 4)",
        req="Part 4 · DSS",
    )
    with get_conn() as conn:
        grid = forecast.load_demand_dataset(conn=conn)
    summary_df, per_size_df = forecast.evaluate_drop_holdout(grid, holdout_drop_id=5, alpha=5.0)
    full_model = forecast.fit_ridge_size_model(grid[grid["drop_id"] <= 5], alpha=5.0)

    ai_row = summary_df[summary_df["strategy"] == "AI forecast (Ridge)"].iloc[0]
    cur_row = summary_df[summary_df["strategy"] == "Current BASQA supply"].iloc[0]
    mae_delta = (ai_row["mae_product_size"] - cur_row["mae_product_size"]) * 100
    st_delta = ai_row["sell_through_pct"] - cur_row["sell_through_pct"]

    ui.kpis([
        {"label": "Holdout validation drop", "value": "Born To Hustle",
         "note": "trained on Drops 1–4 (synthetic)"},
        {"label": "Share MAE (product × size)", "value": f"{ai_row['mae_product_size'] * 100:.1f} pp",
         "accent": True, "note": f'<span class="good">{mae_delta:+.1f} pp</span> vs current ({cur_row["mae_product_size"] * 100:.1f} pp)'},
        {"label": "Simulated sell-through", "value": f"{ai_row['sell_through_pct']:.1f}%",
         "note": f'<span class="good">{st_delta:+.1f} pp</span> vs {cur_row["sell_through_pct"]:.1f}% actual'},
        {"label": "Leftovers / unmet demand",
         "value": f"{int(ai_row['leftover_units'])} / {int(ai_row['unmet_waitlist_units'])}",
         "note": f"vs {int(cur_row['leftover_units'])} / {int(cur_row['unmet_waitlist_units'])} current (105 units)"},
    ])

    ui.section("Next drop production planner", "how many units to sew")
    p_left, p_right = st.columns([1.2, 1.3], gap="large")
    with p_left:
        with st.container(border=True):
            c1, c2 = st.columns(2)
            sel_cat = c1.selectbox("Category", forecast.CATEGORIES, index=forecast.CATEGORIES.index("Hoodie"))
            batch_units = int(c2.number_input("Planned batch (units)", min_value=6, max_value=300,
                                              value=forecast.DEFAULT_BATCH_UNITS[sel_cat], step=5))
            mix_df = forecast.predict_category_mix(full_model, [sel_cat])
            ai_shares = {s: float(mix_df[s].iloc[0]) for s in forecast.SIZES}
            ai_alloc = forecast.apportion_units(ai_shares, batch_units)
            cur_alloc = forecast.apportion_units(seed.SUPPLY_BY_SIZE, batch_units)

            plan_cat = pd.DataFrame({
                "Size": forecast.SIZES,
                "AI share, %": [round(ai_shares[s] * 100, 1) for s in forecast.SIZES],
                "AI units to sew": [ai_alloc[s] for s in forecast.SIZES],
                "Current rule units": [cur_alloc[s] for s in forecast.SIZES],
                "Diff": [ai_alloc[s] - cur_alloc[s] for s in forecast.SIZES],
            })
            show(plan_cat)
            fig_plan = px.bar(
                plan_cat.melt(id_vars="Size", value_vars=["AI units to sew", "Current rule units"],
                              var_name="Plan", value_name="Units"),
                x="Size", y="Units", color="Plan", barmode="group",
                title=f"{sel_cat}: AI recommendation vs current rule ({batch_units} units)",
                color_discrete_map={"AI units to sew": ui.ACCENT, "Current rule units": "#4C4C4C"},
                category_orders={"Size": forecast.SIZES},
            )
            fig_plan = dark_chart(fig_plan, "units", height=290)
            fig_plan.update_layout(showlegend=True, legend=dict(orientation="h", y=1.08, x=0, title=None))
            st.plotly_chart(fig_plan, width="stretch")

    with p_right:
        st.markdown("**Full lineup sewing plan (all categories)**")
        full_plan = forecast.next_drop_production_plan(full_model)
        show(full_plan)
        mix_all = forecast.predict_category_mix(full_model).copy()
        for s in forecast.SIZES:
            mix_all[s] = (mix_all[s] * 100).round(1)
        st.markdown("**Predicted size share (%) by category**")
        show(mix_all)

    ui.section("Holdout benchmark on Drop 5 (Born To Hustle)")
    b1, b2 = st.columns([1.15, 1], gap="large")
    with b1:
        show(summary_df)
        fig_val = px.bar(
            per_size_df.melt(id_vars="size", value_vars=["actual_demand", "current_units", "ai_units"],
                             var_name="Series", value_name="Units"),
            x="size", y="Units", color="Series", barmode="group",
            title="Drop 5: True demand (sold + waitlist) vs Supply plans",
            color_discrete_map={"actual_demand": ui.WHITE, "current_units": "#4C4C4C", "ai_units": ui.ACCENT},
            category_orders={"size": forecast.SIZES},
        )
        fig_val = dark_chart(fig_val, "units", height=300)
        fig_val.update_layout(showlegend=True, legend=dict(orientation="h", y=1.08, x=0, title=None))
        st.plotly_chart(fig_val, width="stretch")
    with b2:
        ui.card(
            "Human-in-the-loop decision",
            '<span class="tag hot">advisory</span><span class="tag">owner approves</span>'
            "<p><b>Why the owner still decides:</b> the AI model optimizes size ratios from past orders and "
            "waitlist demand, while the owner adjusts final batch counts for sewing MOQs, fabric roll widths, "
            "oversized vs. fitted cuts, season, and drop budget.</p>",
            arrow=True,
        )
        ui.card(
            "Data, method & limitations",
            '<span class="tag">Ridge (alpha=5.0)</span><span class="tag">synthetic data</span>'
            "<p><b>Data:</b> 491 produced apparel units + 54 waitlist entries across 5 finished drops.<br>"
            "<b>Target:</b> uncensored demand (sold + waitlist) avoids undercounting sold-out M/S sizes.<br>"
            "<b>Limit:</b> small synthetic sample; replace with live post-launch drop data after rollout.</p>",
            arrow=True,
        )


ui.footer()
if role is None:
    st.toggle("Visual effects", value=True, key="effects")
