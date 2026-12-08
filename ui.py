"""Look and feel of the BASQA app: brand styles and small HTML building blocks.

Colours and fonts live in .streamlit/config.toml; this file adds what the theme can't do
(menu, KPI cards, status badges, order timeline). All customer data is escaped before it goes into HTML.
"""
from html import escape

import streamlit as st

INK = "#111111"
ACCENT = "#E8590C"
MUTED = "#8C8A84"
LINE = "#E2DFD6"

# status -> (text colour, background)
STATUS_COLORS = {
    "New": ("#1D4ED8", "#E0E9FF"),
    "Confirmed": ("#6D28D9", "#EDE5FF"),
    "Packed": ("#B45309", "#FDEFD5"),
    "Shipped": ("#0E7490", "#DDF3F7"),
    "Ready for pickup": ("#0E7490", "#DDF3F7"),
    "Delivered": ("#15803D", "#DDF5E4"),
    "Cancelled": ("#6B6B6B", "#ECEBE6"),
}

CSS = f"""
<style>
/* page width and top spacing */
.block-container {{ padding-top: 2.2rem; max-width: 1280px; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* sidebar menu: the radio looks like a nav list */
section[data-testid="stSidebar"] [role="radiogroup"] {{ gap: 2px; width: 100%; margin-top: .6rem; align-items: stretch; }}
section[data-testid="stSidebar"] [data-testid="stElementContainer"]:has([data-testid="stRadio"]),
section[data-testid="stSidebar"] [data-testid="stRadio"],
section[data-testid="stSidebar"] [data-testid="stRadioGroup"],
section[data-testid="stSidebar"] [data-testid="stRadioGroup"] > div {{ width: 100% !important; }}
section[data-testid="stSidebar"] [data-testid="stRadioOption"] {{ width: 100%; margin: 0; }}
section[data-testid="stSidebar"] [role="radiogroup"] label {{
    padding: 9px 12px; border-radius: 8px; width: 100%; cursor: pointer; transition: background .15s;
}}
section[data-testid="stSidebar"] [role="radiogroup"] label:hover {{ background: #1E1E1E; }}
section[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] {{
    background: #262626; box-shadow: inset 3px 0 0 {ACCENT}; }}
section[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] p {{ color: #fff; font-weight: 600; }}
section[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child:not([data-testid]) {{ display: none; }}
section[data-testid="stSidebar"] [role="radiogroup"] p {{ color: #BDBAB2; font-size: 0.95rem; }}

.brand {{ font-family: 'Space Grotesk', sans-serif; font-weight: 700; font-size: 2rem; letter-spacing: .3em;
         color: #fff; line-height: 1; }}
.brand-sub {{ color: #8C8A84; font-size: .7rem; letter-spacing: .16em; text-transform: uppercase; margin: .55rem 0 .6rem; }}
.who {{ background: #1E1E1E; border: 1px solid #2C2C2C; border-radius: 10px; padding: 10px 12px; font-size: .85rem; color: #BDBAB2; }}
.who b {{ color: #fff; }}
.role {{ display: inline-block; margin-left: 6px; padding: 1px 8px; border-radius: 999px; background: {ACCENT};
        color: #fff; font-size: .7rem; font-weight: 600; text-transform: uppercase; letter-spacing: .05em; }}

/* page header */
.eyebrow {{ color: {ACCENT}; font-size: .75rem; font-weight: 600; letter-spacing: .16em; text-transform: uppercase; }}
.page-title {{ font-family: 'Space Grotesk', sans-serif; font-size: 2.3rem; font-weight: 700; margin: .15rem 0 .25rem;
              line-height: 1.1; color: {INK}; }}
.page-sub {{ color: #5C5A55; font-size: 1rem; margin-bottom: 1.4rem; max-width: 760px; }}

/* KPI cards */
.kpis {{ display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); gap: 12px; margin: .3rem 0 1.4rem; }}
@media (max-width: 1100px) {{ .kpis {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }} }}
@media (max-width: 640px) {{ .kpis {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
.kpi {{ background: #fff; border: 1px solid {LINE}; border-radius: 14px; padding: 16px 18px; }}
.kpi .label {{ color: #5C5A55; font-size: .72rem; min-height: 2.1em; font-weight: 500; text-transform: uppercase; letter-spacing: .06em; }}
.kpi .value {{ font-family: 'Space Grotesk', sans-serif; font-size: 1.75rem; font-weight: 700; margin-top: 6px; color: {INK}; }}
.kpi .note {{ color: {MUTED}; font-size: .8rem; margin-top: 2px; }}
.kpi .good {{ color: #15803D; font-weight: 600; }}
.kpi .bad {{ color: #B91C1C; font-weight: 600; }}
.kpi.dark {{ background: {INK}; border-color: {INK}; }}
.kpi.dark .label, .kpi.dark .note {{ color: #BDBAB2; }}
.kpi.dark .value {{ color: #fff; }}

/* status badge */
.badge {{ display: inline-block; padding: 3px 11px; border-radius: 999px; font-size: .8rem; font-weight: 600; }}

/* cards */
.card {{ background: #fff; border: 1px solid {LINE}; border-radius: 14px; padding: 18px 20px; margin-bottom: 12px; }}
.card h4 {{ margin: 0 0 6px; font-family: 'Space Grotesk', sans-serif; }}
.tag {{ display: inline-block; padding: 2px 9px; margin: 0 6px 6px 0; border-radius: 999px; background: #EFEDE6;
        font-size: .75rem; font-weight: 600; color: #3A3935; }}
.muted {{ color: {MUTED}; }}

/* order timeline */
.timeline {{ display: flex; gap: 0; margin: 18px 0 8px; }}
.step {{ flex: 1; position: relative; text-align: center; }}
.step .dot {{ width: 30px; height: 30px; border-radius: 50%; margin: 0 auto 8px; display: flex; align-items: center;
             justify-content: center; font-size: .85rem; font-weight: 700; background: #EFEDE6; color: {MUTED};
             position: relative; z-index: 1; border: 2px solid #EFEDE6; }}
.step.done .dot {{ background: {INK}; color: #fff; border-color: {INK}; }}
.step.now .dot {{ background: {ACCENT}; color: #fff; border-color: {ACCENT}; box-shadow: 0 0 0 5px #E8590C22; }}
.step.cancel .dot {{ background: #B91C1C; color: #fff; border-color: #B91C1C; }}
.step::before {{ content: ""; position: absolute; top: 15px; left: -50%; width: 100%; height: 2px; background: #E2DFD6; }}
.step:first-child::before {{ display: none; }}
.step.done::before, .step.now::before {{ background: {INK}; }}
.step .name {{ font-weight: 600; font-size: .85rem; }}
.step .time {{ color: {MUTED}; font-size: .75rem; }}

.msg {{ border-left: 3px solid {ACCENT}; background: #fff; padding: 10px 14px; border-radius: 0 10px 10px 0;
        margin-bottom: 8px; font-size: .9rem; }}
.msg .when {{ color: {MUTED}; font-size: .75rem; }}

/* buttons */
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primaryFormSubmit"] {{ font-weight: 600; }}
</style>
"""


def setup():
    st.markdown(CSS, unsafe_allow_html=True)


def sidebar_brand():
    st.sidebar.markdown('<div class="brand">BASQA</div><div class="brand-sub">Order system · prototype</div>',
                        unsafe_allow_html=True)


def sidebar_user(user, role):
    st.sidebar.markdown(f'<div class="who">Logged in as <b>{escape(user)}</b><span class="role">{escape(role)}</span></div>',
                        unsafe_allow_html=True)


def header(title, subtitle="", eyebrow="BASQA · order system"):
    st.markdown(f'<div class="eyebrow">{escape(eyebrow)}</div><div class="page-title">{escape(title)}</div>'
                + (f'<div class="page-sub">{subtitle}</div>' if subtitle else ""), unsafe_allow_html=True)


def kpis(cards):
    """cards: list of dicts {label, value, note, dark}. 'note' may contain trusted HTML (built here, not user data)."""
    html = "".join(
        f'<div class="kpi{" dark" if c.get("dark") else ""}"><div class="label">{escape(c["label"])}</div>'
        f'<div class="value">{escape(str(c["value"]))}</div><div class="note">{c.get("note", "")}</div></div>'
        for c in cards)
    st.markdown(f'<div class="kpis" style="--n:{len(cards)}">{html}</div>', unsafe_allow_html=True)


def badge(status):
    fg, bg = STATUS_COLORS.get(status, (INK, "#EFEDE6"))
    return f'<span class="badge" style="color:{fg};background:{bg}">{escape(status)}</span>'


def status_style(value):
    """For pandas Styler: colour the status column like the badges."""
    fg, bg = STATUS_COLORS.get(value, (INK, "transparent"))
    return f"color:{fg}; background-color:{bg}; font-weight:600"


def timeline(steps, current, cancelled=False):
    """steps: list of (name, time or None)."""
    parts = []
    for i, (name, when) in enumerate(steps, start=1):
        if cancelled and name == "Cancelled":
            cls, mark = "cancel", "✕"
        elif name == current and not cancelled:
            cls, mark = "now", str(i)
        elif when:
            cls, mark = "done", "✓"
        else:
            cls, mark = "", str(i)
        time = escape(when[:16]) if when else "—"
        parts.append(f'<div class="step {cls}"><div class="dot">{mark}</div>'
                     f'<div class="name">{escape(name)}</div><div class="time">{time}</div></div>')
    st.markdown(f'<div class="timeline">{"".join(parts)}</div>', unsafe_allow_html=True)


def message(when, text):
    st.markdown(f'<div class="msg"><div class="when">{escape(when[:16])}</div>{escape(text)}</div>',
                unsafe_allow_html=True)


def card(title, body_html):
    st.markdown(f'<div class="card"><h4>{escape(title)}</h4>{body_html}</div>', unsafe_allow_html=True)
