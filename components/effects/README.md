# BASQA effects (WebGL hero + banner)

Two self-contained HTML pages for the Streamlit app, embedded with
`st.components.v1.html(html, height=H)`:

| File | What it shows |
| --- | --- |
| `dist/hero.html` | Animated ShaderGradient background, "BASQA" wordmark in liquid metal, tagline in a glass pill |
| `dist/banner.html` | Calmer ShaderGradient strip with a page title and optional subtitle (bottom-left) |

Everything (JS, CSS, fonts) is inlined into each file, so the pages work offline.
The built `dist/` files are committed; rebuild only after changing `src/`.

## Build

```bash
cd components/effects
npm install
npm run build      # type-check, then dist/hero.html and dist/banner.html
```

Requires Node 18+. Stack: Vite + React + TypeScript + `vite-plugin-singlefile`.

## Parameters (contract with Python)

Each built file contains, in a `<script>` in `<head>`, the exact text

```js
window.__BASQA_PARAMS__ = {};
```

Python replaces that string (it occurs exactly once) with the JSON params:

```python
import json
from pathlib import Path
import streamlit.components.v1 as components

PLACEHOLDER = "window.__BASQA_PARAMS__ = {};"

def render_effect(page: str, **params):
    html = Path(f"components/effects/dist/{page}.html").read_text(encoding="utf-8")
    payload = json.dumps(params, ensure_ascii=False).replace("</", "<\\/")
    html = html.replace(PLACEHOLDER, f"window.__BASQA_PARAMS__ = {payload};", 1)
    components.html(html, height=params.get("height", 420 if page == "hero" else 180))

render_effect("hero", title="BASQA", tagline="Streetwear from Central Asia", height=420)
render_effect("banner", title="Dashboard", subtitle="Sales overview", height=180)
```

| Page | Key | Default | Notes |
| --- | --- | --- | --- |
| hero | `title` | `"BASQA"` | rendered uppercase as the liquid-metal wordmark |
| hero | `tagline` | `"Streetwear from Central Asia"` | empty string hides the pill |
| hero | `height` | `420` | px, clamped to 60..2000; pass the same value to `components.html` |
| hero | `effects` | `true` | `false` = static fallback |
| banner | `title` | `"Dashboard"` | |
| banner | `subtitle` | `""` | empty string hides it |
| banner | `height` | `180` | px, clamped to 60..2000 |
| banner | `effects` | `true` | `false` = static fallback |

The static fallback (CSS gradients in the same colours + plain text, no WebGL
canvas at all) is used when `effects` is `false`, when WebGL is unavailable,
when the OS asks for reduced motion (`prefers-reduced-motion: reduce`), or if a
WebGL component throws at runtime.

## Notes

- Hero uses 2 WebGL canvases (gradient + liquid metal), banner uses 1.
  Pixel ratio is capped at 1.5.
- `three` is pinned to 0.169.0: newer three releases removed shader chunks that
  ShaderGradient 2.4.x still includes, and the gradient then fails to compile.
- ShaderGradient renders without sRGB output encoding, so brand colours are
  pre-encoded in `src/components/GradientBackground.tsx` (`brand()`), otherwise
  `#FE572A` would render as a darker red.
- The liquid-glass pill from `dashersw/liquid-glass-js` was evaluated and not
  used (see `LICENSES.md`); the pill is plain CSS `backdrop-filter`.

## Layout

```
hero.html, banner.html        Vite entry pages (contain the params placeholder)
src/hero.tsx, src/banner.tsx  page roots
src/params.ts                 params reading + defaults
src/capabilities.ts           WebGL / reduced-motion checks, DPR cap
src/wordmark.ts               draws the wordmark into a PNG mask for the shader
src/components/               GradientBackground, LiquidWordmark, ErrorBoundary
src/base.css, src/fonts.css   styles and self-hosted fonts (woff2, latin + cyrillic)
```
