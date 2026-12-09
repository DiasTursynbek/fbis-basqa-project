/**
 * Renders a wordmark (Unbounded 600, uppercase, wide tracking) into a PNG data URL
 * with a transparent background. The PNG is the shape mask for the liquid-metal shader.
 * Own implementation; nothing here is taken from paper-design/liquid-logo.
 */
export interface WordmarkImage {
  url: string
  aspect: number
}

const FONT_SIZE = 220
const TRACKING_EM = 0.14
const FONT_WAIT_MS = 2500

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))

/**
 * A canvas does not trigger @font-face loading by itself, and calling
 * document.fonts.load() before the first style pass can match no faces at all.
 * So: put the text in a hidden DOM node with the same font (forces the face to
 * be requested), then wait until document.fonts.check() confirms it is ready.
 */
async function ensureFont(font: string, family: string, text: string): Promise<boolean> {
  const probe = document.createElement('span')
  probe.textContent = text
  probe.setAttribute('aria-hidden', 'true')
  probe.style.cssText =
    `position:absolute;left:-9999px;top:0;visibility:hidden;white-space:nowrap;` +
    `font-family:${family};font-weight:600;font-size:40px;`
  document.body.appendChild(probe)
  try {
    void probe.offsetWidth // force a style + layout pass
    const deadline = performance.now() + FONT_WAIT_MS
    while (performance.now() < deadline) {
      try {
        await document.fonts.load(font, text)
      } catch {
        /* ignore and poll */
      }
      if (document.fonts.check(font, text)) return true
      await sleep(50)
    }
    return document.fonts.check(font, text)
  } finally {
    probe.remove()
  }
}

export async function renderWordmarkImage(text: string): Promise<WordmarkImage> {
  const word = text.trim().toUpperCase() || 'BASQA'
  const font = `600 ${FONT_SIZE}px Unbounded`
  const ok = await ensureFont(font, "'Unbounded'", word)
  if (!ok) console.warn('[basqa-effects] Unbounded not ready, wordmark uses a fallback font')

  const canvas = document.createElement('canvas')
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('2D canvas not available')

  ctx.font = font
  const chars = Array.from(word)
  const spacing = TRACKING_EM * FONT_SIZE
  const widths = chars.map((ch) => ctx.measureText(ch).width)
  const textWidth = widths.reduce((a, b) => a + b, 0) + spacing * (chars.length - 1)
  const metrics = ctx.measureText(word)
  const ascent = Math.ceil(metrics.actualBoundingBoxAscent || FONT_SIZE * 0.75)
  const descent = Math.ceil(metrics.actualBoundingBoxDescent || 0)
  const pad = Math.round(FONT_SIZE * 0.14)

  canvas.width = Math.ceil(textWidth + pad * 2)
  canvas.height = Math.ceil(ascent + descent + pad * 2)

  // resizing the canvas resets the context state
  ctx.font = font
  ctx.fillStyle = '#000000'
  ctx.textBaseline = 'alphabetic'
  let x = pad
  chars.forEach((ch, i) => {
    ctx.fillText(ch, x, pad + ascent)
    x += widths[i] + spacing
  })

  return { url: canvas.toDataURL('image/png'), aspect: canvas.width / canvas.height }
}
