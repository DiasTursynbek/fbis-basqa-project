"""Look and feel of the BASQA app, in the style of basqa.kz.

Theme colours and fonts: .streamlit/config.toml (dark, Inter Tight, square corners, accent #FE572A).
This file adds what the theme can't do: header and footer, KPI cards, status badges, order timeline,
product cards, and the WebGL effects from components/effects/dist (with a CSS fallback).
Customer data is always escaped before it goes into HTML.
"""
import json
from datetime import datetime
from html import escape
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parent
EFFECTS_DIR = ROOT / "components" / "effects" / "dist"

BG, CARD, CARD2, LINE = "#080808", "#111111", "#1B1B1B", "#292929"
WHITE, GREY, DIM = "#FFFFFF", "#BDBDBD", "#838383"
ACCENT, ACCENT_SOFT = "#FE572A", "#FF8562"

# status -> (text colour, background)
STATUS_COLORS = {
    "New": ("#080808", "#FFFFFF"),
    "Confirmed": ("#FFFFFF", "#3A3A3A"),
    "Packed": ("#FFD2C4", "#4A2418"),
    "Shipped": ("#FFFFFF", "#FE572A"),
    "Ready for pickup": ("#FFFFFF", "#FE572A"),
    "Delivered": ("#9BE7B0", "#16301E"),
    "Cancelled": ("#838383", "#1B1B1B"),
}

CSS = f"""
<style>
@font-face {{ font-family: 'Unbounded'; font-weight: 200 900; font-display: swap;
  src: url('app/static/fonts/Unbounded-latin-wght-normal.woff2') format('woff2'); }}
@font-face {{ font-family: 'Inter Tight'; font-weight: 100 900; font-display: swap;
  src: url('app/static/fonts/InterTight-latin-wght-normal.woff2') format('woff2'); }}

/* no sidebar: navigation lives in the header, like on basqa.kz */
section[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"] {{ display: none !important; }}
header[data-testid="stHeader"] {{ background: transparent; height: 0; }}
.block-container {{ padding-top: 3.6rem; padding-bottom: 0; max-width: 1320px; }}  /* room for the Streamlit Cloud toolbar */
h1, h2, h3, h4 {{ letter-spacing: -0.01em; }}

/* ---------- header ---------- */
.st-key-topbar {{ border-bottom: 1px solid {LINE}; padding-bottom: .6rem; margin-bottom: 1.4rem; }}
.wordmark {{ font-family: 'Unbounded', 'Arial Black', sans-serif; font-weight: 600;
            font-size: clamp(1rem, 2.1vw, 1.55rem);  /* smaller on mid-size windows, so it never runs into the menu */
            letter-spacing: .14em; color: {WHITE}; line-height: 1; white-space: nowrap; }}
.st-key-nav [role="radiogroup"] {{ gap: 4px 26px; flex-wrap: wrap; }}
.st-key-nav [data-testid="stRadioOption"] > div > div:first-child:not([data-testid]) {{ display: none; }}
.st-key-nav [data-testid="stRadioOption"] {{ padding: 6px 0; margin: 0; border-bottom: 2px solid transparent; cursor: pointer; }}
.st-key-nav [data-testid="stRadioOption"] p {{ font-size: 14px; color: {GREY}; white-space: nowrap; }}
.st-key-nav [data-testid="stRadioOption"]:hover p {{ color: {WHITE}; }}
.st-key-nav [data-testid="stRadioOption"][data-selected="true"] {{ border-bottom-color: {ACCENT}; }}
.st-key-nav [data-testid="stRadioOption"][data-selected="true"] p {{ color: {WHITE}; font-weight: 600; }}
/* the grey header button, like the WhatsApp button on basqa.kz */
.st-key-account button {{ background: #DFDFDF !important; color: #4C4C4C !important; border: none !important;
                         font-weight: 600; }}
.st-key-account button p {{ color: #4C4C4C !important; }}

/* ---------- page header ---------- */
.eyebrow {{ color: {ACCENT}; font-size: .72rem; font-weight: 600; letter-spacing: .18em; text-transform: uppercase; }}
.page-title {{ font-size: 2.6rem; font-weight: 600; margin: .2rem 0 .3rem; line-height: 1.05; color: {WHITE};
              display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }}
.req {{ font-size: .7rem; font-weight: 600; letter-spacing: .06em; color: {DIM}; border: 1px solid {LINE};
       padding: 3px 8px; vertical-align: middle; white-space: nowrap; }}
.page-sub {{ color: {GREY}; font-size: 1rem; margin-bottom: 1.5rem; max-width: 720px; }}
.section {{ display: flex; align-items: center; gap: 10px; margin: 1.6rem 0 .7rem; font-size: 1.25rem; font-weight: 600; }}

/* ---------- glass + cards ---------- */
.glass {{ background: rgba(255,255,255,.06); backdrop-filter: blur(18px) saturate(140%);
         -webkit-backdrop-filter: blur(18px) saturate(140%); border: 1px solid rgba(255,255,255,.12); }}
[data-testid="stForm"] {{ background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.12) !important; }}
.kpis {{ display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); gap: 10px; margin: .2rem 0 1.4rem; }}
@media (max-width: 1100px) {{ .kpis {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }} }}
@media (max-width: 640px) {{ .kpis {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} .wordmark {{ font-size: 1.55rem; }} }}
.kpi {{ padding: 16px 18px; background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.10); }}
.kpi .label {{ color: {DIM}; font-size: .7rem; font-weight: 600; text-transform: uppercase; letter-spacing: .08em; min-height: 2.2em; }}
.kpi .value {{ font-size: 2rem; font-weight: 600; margin-top: 4px; color: {WHITE}; white-space: nowrap; }}
.kpi .note {{ color: {DIM}; font-size: .8rem; margin-top: 2px; }}
.kpi .up {{ color: {ACCENT}; font-weight: 600; }}
.kpi .good {{ color: #6FDC8C; font-weight: 600; }}
.kpi.accent {{ border-color: {ACCENT}; }}
.kpis.small .value {{ font-size: 1.25rem; }}
.kpis.small .label {{ min-height: 0; }}
.tag.low {{ background: #4A2418; border-color: #4A2418; color: {ACCENT_SOFT}; }}
.tag.out {{ background: {ACCENT}; border-color: {ACCENT}; color: #fff; }}

.card {{ background: {CARD}; border: 1px solid {LINE}; padding: 18px 20px; margin-bottom: 10px; position: relative; }}
.card h4 {{ margin: 0 0 8px; font-size: 1.05rem; font-weight: 600; padding-right: 40px; }}
.card p {{ color: {GREY}; font-size: .9rem; margin: 6px 0 0; }}
.arrow {{ position: absolute; top: 16px; right: 16px; width: 32px; height: 32px; border-radius: 50%;
         border: 1px solid {LINE}; display: flex; align-items: center; justify-content: center; color: {WHITE}; }}
.tag {{ display: inline-block; padding: 2px 9px; margin: 0 6px 6px 0; background: {CARD2}; border: 1px solid {LINE};
        font-size: .72rem; font-weight: 600; color: {GREY}; white-space: nowrap; }}
.tag.hot {{ border-color: {ACCENT}; color: {ACCENT}; }}
.muted {{ color: {DIM}; }}
.badge {{ display: inline-block; padding: 2px 10px; font-size: .75rem; font-weight: 600; white-space: nowrap; }}
.howto {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin: .4rem 0 1.4rem; }}
@media (max-width: 760px) {{ .howto {{ grid-template-columns: 1fr; }} }}
.howto .card .num {{ font-family: 'Unbounded', sans-serif; color: {ACCENT}; font-size: 1.6rem; font-weight: 600; }}

/* list rows with an orange bar (alerts, messages, early access) */
.row {{ border-left: 3px solid {ACCENT}; background: {CARD}; padding: 10px 14px; margin-bottom: 6px; font-size: .9rem; }}
.row .when {{ color: {DIM}; font-size: .75rem; }}
.row.calm {{ border-left-color: {LINE}; }}

/* ---------- order timeline: horizontal on desktop, vertical on phones ---------- */
.timeline {{ display: flex; margin: 18px 0 10px; }}
.step {{ flex: 1; position: relative; text-align: center; padding: 0 4px; }}
.step .dot {{ width: 30px; height: 30px; margin: 0 auto 8px; display: flex; align-items: center; justify-content: center;
             font-size: .8rem; font-weight: 700; background: {CARD2}; color: {DIM}; position: relative; z-index: 1;
             border: 1px solid {LINE}; }}
.step.done .dot {{ background: {WHITE}; color: {BG}; border-color: {WHITE}; }}
.step.now .dot {{ background: {ACCENT}; color: {WHITE}; border-color: {ACCENT}; box-shadow: 0 0 0 5px rgba(254,87,42,.18); }}
.step.cancel .dot {{ background: #7A1F1F; color: #fff; border-color: #7A1F1F; }}
.step::before {{ content: ""; position: absolute; top: 15px; left: -50%; width: 100%; height: 1px; background: {LINE}; }}
.step:first-child::before {{ display: none; }}
.step.done::before, .step.now::before {{ background: {WHITE}; }}
.step .name {{ font-weight: 600; font-size: .85rem; white-space: nowrap; }}
.step .time {{ color: {DIM}; font-size: .75rem; white-space: nowrap; }}
@media (max-width: 640px) {{
  .timeline {{ flex-direction: column; gap: 14px; }}
  .step {{ display: flex; align-items: center; gap: 12px; text-align: left; }}
  .step .dot {{ margin: 0; flex: none; }}
  .step::before {{ left: 15px; top: -14px; width: 1px; height: 14px; }}
}}

/* ---------- catalogue (New order) ---------- */
.product .ph {{ aspect-ratio: 3 / 4; background: radial-gradient(120% 80% at 70% 15%, #2a2a2a 0%, #111 55%, #080808 100%);
               border: 1px solid {LINE}; display: flex; flex-direction: column; justify-content: space-between; padding: 14px; }}
.product .ph .drop {{ font-family: 'Unbounded', sans-serif; font-weight: 600; font-size: 1.25rem; letter-spacing: .08em;
                     color: {WHITE}; text-transform: uppercase; line-height: 1.1; }}
.product .ph .cat {{ color: {DIM}; font-size: .72rem; letter-spacing: .16em; text-transform: uppercase; }}
.product .ph {{ position: relative; overflow: hidden; }}
.product .ph svg {{ position: absolute; inset: 0; width: 100%; height: 100%; }}
.product .ph .cat, .product .ph .drop {{ position: relative; z-index: 1; }}
.product .ph:hover svg .garment {{ transform: translateY(-4px); }}
.product .ph svg .garment {{ transition: transform .25s ease; }}
.product .name {{ font-weight: 500; font-size: 1rem; text-transform: uppercase; margin-top: 10px; letter-spacing: .02em; }}
.product .slogan {{ color: {DIM}; font-size: .72rem; }}
.product .price {{ color: {ACCENT_SOFT}; font-weight: 600; margin: 4px 0 6px; white-space: nowrap; }}
.chip {{ display: inline-block; padding: 1px 7px; margin: 0 4px 4px 0; border: 1px solid {LINE}; font-size: .72rem;
        font-weight: 600; color: {WHITE}; white-space: nowrap; }}
.chip.low {{ border-color: {ACCENT_SOFT}; color: {ACCENT_SOFT}; }}
.chip.out {{ color: #555; text-decoration: line-through; }}

/* ---------- kanban (Orders) ---------- */
.lane-title {{ display: flex; justify-content: space-between; font-size: .75rem; font-weight: 600; text-transform: uppercase;
              letter-spacing: .08em; color: {GREY}; border-bottom: 2px solid {LINE}; padding-bottom: 6px; margin-bottom: 8px; }}
.lane-title.hot {{ border-bottom-color: {ACCENT}; color: {WHITE}; }}
.ocard {{ background: {CARD}; border: 1px solid {LINE}; padding: 10px 12px 4px; margin-top: 6px; font-size: .85rem; }}
.ocard.sel {{ border-color: {ACCENT}; }}
.ocard .top {{ display: flex; justify-content: space-between; font-weight: 600; }}
.ocard .sub {{ color: {DIM}; font-size: .75rem; }}
[class*="st-key-open_"] button {{ min-height: 0; padding: 2px 12px 6px; justify-content: flex-start; color: {ACCENT} !important; }}

/* ---------- stock heatmap ---------- */
.heat {{ width: 100%; border-collapse: collapse; font-size: .9rem; }}
.heat th {{ color: {DIM}; font-weight: 600; text-align: center; padding: 8px; border-bottom: 1px solid {LINE}; }}
.heat th:first-child, .heat td:first-child {{ text-align: left; text-transform: uppercase; font-weight: 500; }}
.heat td {{ padding: 10px 8px; text-align: center; border-bottom: 1px solid {CARD2}; }}
.heat td.out {{ background: {ACCENT}; color: #fff; font-weight: 700; }}
.heat td.low {{ background: #4A2418; color: {ACCENT_SOFT}; font-weight: 700; }}
.heat td.ok {{ background: {CARD}; color: {GREY}; }}
.scroll {{ overflow-x: auto; }}

/* ---------- hero fallback (no WebGL) ---------- */
.hero-fallback {{ height: var(--h); display: flex; flex-direction: column; align-items: center; justify-content: center;
                 background: radial-gradient(60% 70% at 50% 110%, rgba(254,87,42,.55) 0%, rgba(254,87,42,0) 70%),
                             radial-gradient(80% 90% at 15% 0%, #292929 0%, #080808 65%); border: 1px solid {LINE}; }}
.hero-fallback .wm {{ font-family: 'Unbounded', sans-serif; font-weight: 600; font-size: clamp(2.6rem, 9vw, 6.5rem);
                     letter-spacing: .12em; color: {WHITE}; line-height: 1; }}
.hero-fallback .tl {{ color: {GREY}; margin-top: .8rem; letter-spacing: .04em; }}
.banner-fallback {{ height: var(--h); display: flex; flex-direction: column; justify-content: flex-end; padding: 22px 24px;
                   background: radial-gradient(70% 120% at 85% 0%, rgba(254,87,42,.35) 0%, rgba(254,87,42,0) 60%),
                               linear-gradient(135deg, #1B1B1B 0%, #080808 70%); border: 1px solid {LINE}; }}
.banner-fallback .t {{ font-size: 2.6rem; font-weight: 600; line-height: 1; }}
.banner-fallback .s {{ color: {GREY}; margin-top: .4rem; }}
iframe[title="st.iframe"], iframe[title="streamlit_components_v1.html"] {{ display: block; }}

/* ---------- footer ---------- */
.footer {{ margin-top: 4rem; border-top: 1px solid {LINE}; padding-top: 1.6rem; }}
.footer .cols {{ display: flex; justify-content: space-between; gap: 20px; flex-wrap: wrap; color: {GREY}; font-size: .85rem; }}
.footer .av {{ font-size: 1.6rem; font-weight: 600; color: {WHITE}; }}
.footer .big {{ font-family: 'Unbounded', sans-serif; font-weight: 700; font-size: 19vw; line-height: .8;
               letter-spacing: .04em; color: {CARD2}; text-align: center; margin: 1.6rem 0 -0.6rem; user-select: none;
               overflow: hidden; white-space: nowrap; }}
@media (min-width: 1400px) {{ .footer .big {{ font-size: 260px; }} }}

/* buttons: square, primary = orange with white text */
.stButton button, .stFormSubmitButton button, .stPopover button {{ font-weight: 600; letter-spacing: .02em; }}
</style>
"""


def setup():
    st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------- product images
# Our own flat garment drawings (no BASQA photos are used). viewBox 300 x 400 = the 3:4 card.
DROP_COLORS = {          # one colourway per drop
    "Zaman": "#1d1d1f", "Alem": "#e8e2d4", "Basqa Qala": "#4a5a43",
    "Club": "#7a2230", "Born To Hustle": "#26364f", "Dala": "#b38b5d",
}
GARMENTS = {
    "T-shirt": ("M96 112 L58 128 L26 186 L66 206 L88 174 L88 340 L212 340 L212 174 L234 206 L274 186 "
                "L242 128 L204 112 C194 134 174 144 150 144 C126 144 106 134 96 112 Z",
                "M96 112 C106 134 126 144 150 144 C174 144 194 134 204 112"),
    "Sweatshirt": ("M94 112 L58 130 L30 286 L64 294 L88 188 L88 344 L212 344 L212 188 L236 294 L270 286 "
                   "L242 130 L206 112 C196 132 176 140 150 140 C124 140 104 132 94 112 Z",
                   "M94 112 C104 132 124 140 150 140 C176 140 196 132 206 112 M88 330 L212 330 "
                   "M33 270 L63 277 M267 270 L237 277"),
    "Hoodie": ("M94 116 L58 134 L30 290 L64 298 L88 192 L88 348 L212 348 L212 192 L236 298 L270 290 "
               "L242 134 L206 116 C210 70 186 52 150 52 C114 52 90 70 94 116 Z",
               "M104 118 C104 80 122 66 150 66 C178 66 196 80 196 118 C186 136 168 142 150 142 C132 142 114 136 104 118 Z "
               "M140 142 L136 190 M160 142 L164 190 M112 262 L188 262 L200 312 L100 312 Z M88 334 L212 334 "
               "M33 274 L63 281 M267 274 L237 281"),
    "Bomber": ("M90 116 L54 134 L28 280 L62 288 L86 192 L86 330 L214 330 L214 192 L238 288 L272 280 "
               "L246 134 L210 116 C198 128 178 132 150 132 C122 132 102 128 90 116 Z",
               "M90 116 C102 128 122 132 150 132 C178 132 198 128 210 116 M150 132 L150 330 M86 314 L214 314 "
               "M31 264 L61 271 M269 264 L239 271 M224 160 L240 156 L244 176 L228 180 Z"),
    "Pants": ("M98 70 L202 70 L218 350 L166 350 L150 168 L134 350 L82 350 Z",
              "M98 86 L202 86 M150 86 L150 168 M104 86 C112 112 128 118 140 116 M196 86 C188 112 172 118 160 116"),
    "Cap": ("M84 240 C84 170 118 140 150 140 C182 140 216 170 216 240 Z "
            "M200 232 C236 226 266 234 276 248 C254 260 216 258 188 248 Z",
            "M150 140 L150 240 M116 152 C126 182 128 212 126 240 M184 152 C174 182 172 212 174 240 "
            "M84 228 L216 228 M146 140 C146 134 154 134 154 140"),
    "Bottle": ("M134 70 L166 70 L166 92 L172 100 L172 112 C192 120 196 132 196 150 L196 326 C196 342 184 350 168 350 "
               "L132 350 C116 350 104 342 104 326 L104 150 C104 132 108 120 128 112 L128 100 L134 92 Z",
               "M104 190 L196 190 M104 280 L196 280 M134 92 L166 92"),
}
PRINT_Y = {"T-shirt": 190, "Sweatshirt": 192, "Hoodie": 214, "Bomber": 182, "Pants": None, "Cap": 206, "Bottle": 240}


def _shade(hex_color, amount):
    """Lighten (amount > 0) or darken (amount < 0) a #rrggbb colour."""
    c = [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]
    c = [round(v + (255 - v) * amount) if amount > 0 else round(v * (1 + amount)) for v in c]
    return "#" + "".join(f"{max(0, min(255, v)):02x}" for v in c)


def product_image(category, drop, uid):
    """Inline SVG of the garment in the drop's colour (uid keeps gradient ids unique on the page)."""
    color = DROP_COLORS.get(drop, "#2a2a2a")
    shape, details = GARMENTS.get(category, GARMENTS["T-shirt"])
    light = sum(int(color[i:i + 2], 16) for i in (1, 3, 5)) > 450
    line = _shade(color, -0.35) if light else _shade(color, 0.22)
    ink = "#111111" if light else "#f5f2ea"
    y = PRINT_Y.get(category)
    word = (f'<text x="150" y="{y}" text-anchor="middle" font-family="Unbounded, Arial Black, sans-serif" '
            f'font-weight="700" font-size="{13 if category in ("Cap", "Bottle") else 15}" letter-spacing="3" '
            f'fill="{ink}" opacity=".9">BASQA</text>') if y else ""
    g = f"g{uid}"
    return (f'<svg viewBox="0 0 300 400" preserveAspectRatio="xMidYMid meet" aria-hidden="true">'
            f'<defs><radialGradient id="bg{g}" cx="50%" cy="38%" r="70%"><stop offset="0" stop-color="#363636"/>'
            f'<stop offset="1" stop-color="#0b0b0b"/></radialGradient>'
            f'<linearGradient id="fl{g}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{_shade(color, .12)}"/>'
            f'<stop offset="1" stop-color="{_shade(color, -.22)}"/></linearGradient></defs>'
            f'<rect width="300" height="400" fill="url(#bg{g})"/>'
            f'<ellipse cx="150" cy="342" rx="92" ry="10" fill="#000" opacity=".45"/>'
            f'<g class="garment" transform="translate(0 -16)">'
            f'<path d="{shape}" fill="url(#fl{g})" stroke="{line}" stroke-width="2.2" stroke-linejoin="round"/>'
            f'<path d="{details}" fill="none" stroke="{line}" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round" opacity=".85"/>{word}</g></svg>')


def kzt(x):
    """16000 -> '16 000 ₸' (thin spaces don't break, the ₸ sign stays on the same line)."""
    return f"{int(x):,}".replace(",", " ") + " ₸"


def fmt_dt(value):
    """'2026-12-08 11:00:03' -> '8 Dec, 11:00'."""
    if not value:
        return "—"
    try:
        d = datetime.strptime(str(value)[:16], "%Y-%m-%d %H:%M")
    except ValueError:
        return escape(str(value))
    return f"{d.day} {d.strftime('%b')}, {d.strftime('%H:%M')}"


def header(title, subtitle="", eyebrow="BASQA · order system", req=""):
    tag = f'<span class="req">{escape(req)}</span>' if req else ""
    st.markdown(f'<div class="eyebrow">{escape(eyebrow)}</div><div class="page-title">{escape(title)}{tag}</div>'
                + (f'<div class="page-sub">{escape(subtitle)}</div>' if subtitle else ""), unsafe_allow_html=True)


def section(title, req=""):
    tag = f'<span class="req">{escape(req)}</span>' if req else ""
    st.markdown(f'<div class="section">{escape(title)}{tag}</div>', unsafe_allow_html=True)


def kpis(cards, small=False):
    """cards: list of dicts {label, value, note, accent}. 'note' may hold trusted HTML built in app.py."""
    html = "".join(
        f'<div class="kpi{" accent" if c.get("accent") else ""}"><div class="label">{escape(c["label"])}</div>'
        f'<div class="value">{escape(str(c["value"]))}</div><div class="note">{c.get("note", "")}</div></div>'
        for c in cards)
    st.markdown(f'<div class="kpis{" small" if small else ""}" style="--n:{len(cards)}">{html}</div>',
                unsafe_allow_html=True)


def badge(status):
    fg, bg = STATUS_COLORS.get(status, (WHITE, CARD2))
    return f'<span class="badge" style="color:{fg};background:{bg}">{escape(status)}</span>'


def timeline(steps, current, cancelled=False):
    """steps: list of (name, time or None); current: the step to highlight (None = nothing in progress)."""
    parts = []
    for i, (name, when) in enumerate(steps, start=1):
        if cancelled and name == "Cancelled":
            cls, mark = "cancel", "✕"
        elif name == current:
            cls, mark = "now", str(i)
        elif when:
            cls, mark = "done", "✓"
        else:
            cls, mark = "", str(i)
        parts.append(f'<div class="step {cls}"><div class="dot">{mark}</div><div>'
                     f'<div class="name">{escape(name)}</div><div class="time">{fmt_dt(when) if when else "—"}</div>'
                     f'</div></div>')
    st.markdown(f'<div class="timeline">{"".join(parts)}</div>', unsafe_allow_html=True)


def row(text, when=None, calm=False):
    head = f'<div class="when">{escape(when)}</div>' if when else ""
    st.markdown(f'<div class="row{" calm" if calm else ""}">{head}{escape(text)}</div>', unsafe_allow_html=True)


def card(title, body_html, arrow=False):
    icon = '<div class="arrow">↗</div>' if arrow else ""
    st.markdown(f'<div class="card">{icon}<h4>{escape(title)}</h4>{body_html}</div>', unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def _effect_html(name):
    path = EFFECTS_DIR / f"{name}.html"
    return path.read_text(encoding="utf-8") if path.exists() else None


def effect(name, height, **params):
    """Show a WebGL effect from components/effects/dist/<name>.html, or a CSS version of it.

    The CSS version is used when effects are switched off or the built file is missing,
    so the demo never depends on WebGL.
    """
    params = {"height": height, "effects": True, **params}
    html = _effect_html(name)
    if st.session_state.get("effects", True) and html:
        payload = json.dumps(params, ensure_ascii=False).replace("</", "<\\/")
        html = html.replace("window.__BASQA_PARAMS__ = {};", f"window.__BASQA_PARAMS__ = {payload};", 1)
        if hasattr(st, "iframe"):      # Streamlit 1.5x+: components.v1.html is being removed
            st.iframe(html, height=height)
        else:
            components.html(html, height=height)
        return
    if name == "hero":
        st.markdown(f'<div class="hero-fallback" style="--h:{height}px"><div class="wm">'
                    f'{escape(params.get("title", "BASQA"))}</div><div class="tl">'
                    f'{escape(params.get("tagline", ""))}</div></div>', unsafe_allow_html=True)
    else:
        sub = params.get("subtitle", "")
        st.markdown(f'<div class="banner-fallback" style="--h:{height}px"><div class="t">'
                    f'{escape(params.get("title", ""))}</div>' + (f'<div class="s">{escape(sub)}</div>' if sub else "")
                    + "</div>", unsafe_allow_html=True)


def footer():
    st.markdown(
        '<div class="footer"><div class="cols"><div><div class="av">Another Vision</div>'
        '<div>Streetwear from Central Asia</div></div>'
        '<div>Pickup point: Zheltoksan 168A, Almaty<br>Managers online 11:00–22:00</div>'
        '<div>Course prototype (INFT3106)<br>Demo data is synthetic (illustrative)</div></div>'
        '<div class="big">BASQA</div></div>', unsafe_allow_html=True)
