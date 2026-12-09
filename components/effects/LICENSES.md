# Third-party licences

## Shipped inside `dist/hero.html` and `dist/banner.html`

| Library | Version | Licence | Source | Used for |
| --- | --- | --- | --- | --- |
| @shadergradient/react (ShaderGradient) | 2.4.20 | MIT | https://github.com/ruucm/shadergradient | animated gradient background |
| @paper-design/shaders-react | 0.0.84 | Apache-2.0 | https://github.com/paper-design/shaders | `LiquidMetal` React component (hero only) |
| @paper-design/shaders | 0.0.84 | Apache-2.0 | https://github.com/paper-design/shaders | liquid-metal fragment shader (hero only) |
| three | 0.169.0 | MIT | https://github.com/mrdoob/three.js | WebGL renderer under ShaderGradient |
| @react-three/fiber | 9.8.2 | MIT | https://github.com/pmndrs/react-three-fiber | React renderer for three |
| react, react-dom | 19.3.1 | MIT | https://github.com/react/react | UI |
| scheduler | 0.28.0 | MIT | https://github.com/react/react | dependency of react-dom |
| use-sync-external-store | 1.7.0 | MIT | https://github.com/react/react | dependency of zustand / fiber |
| zustand | 5.1.0 | MIT | https://github.com/pmndrs/zustand | dependency of @react-three/fiber |
| its-fine | 2.1.1 | MIT | https://github.com/pmndrs/its-fine | dependency of @react-three/fiber |
| suspend-react | 0.1.3 | MIT | https://github.com/pmndrs/suspend-react | dependency of @react-three/fiber |
| react-use-measure | 2.1.7 | MIT | https://github.com/pmndrs/react-use-measure | dependency of @react-three/fiber |
| Unbounded font, weight 600 (via @fontsource/unbounded 5.3.1) | 5.3.1 | SIL OFL 1.1 | https://github.com/googlefonts/unbounded, https://github.com/fontsource/font-files | wordmark and banner title (substitute for the BASQA logo grotesque) |
| Inter Tight font, weight 500 (via @fontsource/inter-tight 5.3.1) | 5.3.1 | SIL OFL 1.1 | https://github.com/rsms/inter, https://github.com/fontsource/font-files | tagline and subtitle |

Notes:

- **ShaderGradient licence check.** The repository `ruucm/shadergradient` has no
  LICENSE file at its root (GitHub shows no detected licence), but its README
  ends with "License: MIT © ruucm, stone-skipper" and the published npm package
  `@shadergradient/react` declares `"license": "MIT"`. MIT is recorded here on
  that basis.
- **paper-design.** Only the Apache-2.0 packages above are used. Nothing is
  copied from `paper-design/liquid-logo` (PolyForm Shield licence); the wordmark
  mask is drawn by our own code in `src/wordmark.ts`.
- Fonts are bundled as woff2 (latin, cyrillic and cyrillic-ext subsets only).
  The OFL allows bundling and embedding; the fonts are not sold on their own.

## Installed but not shipped

| Library | Version | Licence | Source | Why it is installed |
| --- | --- | --- | --- | --- |
| three-stdlib | 2.36.1 | MIT | https://github.com/pmndrs/three-stdlib | listed as a peer in the ShaderGradient README; not imported by the bundle |
| camera-controls | 3.1.2 | MIT | https://github.com/yomotsu/camera-controls | listed as a peer in the ShaderGradient README; not imported by the bundle |

## Build tools (not shipped)

| Tool | Version | Licence | Source |
| --- | --- | --- | --- |
| vite | 8.4.2 | MIT | https://github.com/vitejs/vite |
| vite-plugin-singlefile | 2.3.4 | MIT | https://github.com/richardtallent/vite-plugin-singlefile |
| @vitejs/plugin-react | 6.3.1 | MIT | https://github.com/vitejs/vite-plugin-react |
| typescript | 5.9.3 | Apache-2.0 | https://github.com/microsoft/TypeScript |

## Evaluated, not used

| Library | Licence | Source | Decision |
| --- | --- | --- | --- |
| liquid-glass-js (dashersw) | MIT | https://github.com/dashersw/liquid-glass-js | Not used, not vendored. It takes one static `html2canvas` snapshot of `document.body` at start-up and refracts that image. Behind it is a live, animated WebGL gradient, so the glass would show a frozen (or, for a WebGL canvas without `preserveDrawingBuffer`, blank) copy of the background. It would also add a third WebGL context with a heavy blur loop per pixel. The tagline pill uses CSS `backdrop-filter` instead, which blurs the live background. |
