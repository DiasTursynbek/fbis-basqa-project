/**
 * Parameter contract with the Python (Streamlit) side.
 *
 * The built HTML contains, in a <script> in <head>, the exact text
 *   window.__BASQA_PARAMS__ = {};
 * Python replaces that string with `window.__BASQA_PARAMS__ = {...json...};`.
 * Unknown keys are ignored; missing / invalid values fall back to defaults.
 */
declare global {
  interface Window {
    __BASQA_PARAMS__?: Record<string, unknown>
  }
}

export interface HeroParams {
  title: string
  tagline: string
  height: number
  effects: boolean
}

export interface BannerParams {
  title: string
  subtitle: string
  height: number
  effects: boolean
}

export const HERO_DEFAULTS: HeroParams = {
  title: 'BASQA',
  tagline: 'Streetwear from Central Asia',
  height: 420,
  effects: true,
}

export const BANNER_DEFAULTS: BannerParams = {
  title: 'Dashboard',
  subtitle: '',
  height: 180,
  effects: true,
}

const MIN_HEIGHT = 60
const MAX_HEIGHT = 2000

function toBool(v: unknown, fallback: boolean): boolean {
  if (typeof v === 'boolean') return v
  if (v === 0 || v === '0' || v === 'false' || v === 'False' || v === 'off') return false
  if (v === 1 || v === '1' || v === 'true' || v === 'True' || v === 'on') return true
  return fallback
}

export function readParams<T extends object>(defaults: T): T {
  const raw = typeof window !== 'undefined' ? window.__BASQA_PARAMS__ : undefined
  const out = { ...defaults } as Record<string, unknown>
  if (!raw || typeof raw !== 'object') return out as T

  for (const key of Object.keys(defaults)) {
    const v = (raw as Record<string, unknown>)[key]
    if (v === undefined || v === null) continue
    const d = (defaults as Record<string, unknown>)[key]
    if (typeof d === 'number') {
      const n = Number(v)
      if (Number.isFinite(n)) out[key] = Math.round(Math.min(MAX_HEIGHT, Math.max(MIN_HEIGHT, n)))
    } else if (typeof d === 'boolean') {
      out[key] = toBool(v, d)
    } else {
      out[key] = String(v)
    }
  }
  return out as T
}
