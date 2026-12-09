/** Decide whether the WebGL effects may run at all. */

export function prefersReducedMotion(): boolean {
  try {
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches
  } catch {
    return false
  }
}

export function hasWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas')
    const gl =
      (canvas.getContext('webgl2') as WebGLRenderingContext | null) ||
      (canvas.getContext('webgl') as WebGLRenderingContext | null)
    if (!gl) return false
    // free the probe context right away so it does not count against the page limit
    gl.getExtension('WEBGL_lose_context')?.loseContext()
    return true
  } catch {
    return false
  }
}

export function shouldUseEffects(effectsParam: boolean): boolean {
  return effectsParam && !prefersReducedMotion() && hasWebGL()
}

/** Device pixel ratio capped at 1.5 to keep the shaders smooth on ordinary laptops. */
export function cappedDpr(cap = 1.5): number {
  const dpr = typeof window !== 'undefined' && window.devicePixelRatio ? window.devicePixelRatio : 1
  return Math.min(dpr, cap)
}
