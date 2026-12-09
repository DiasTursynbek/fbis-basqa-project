import { ShaderGradient, ShaderGradientCanvas } from '@shadergradient/react'
import { useEffect, useState } from 'react'
import { cappedDpr } from '../capabilities'

type GradientProps = Parameters<typeof ShaderGradient>[0]

/**
 * ShaderGradient renders with `linear` + `flat` (no sRGB output encoding) while
 * three's ColorManagement converts hex input from sRGB to linear. Net effect: the
 * brand colours come out darker / redder than specified. Pre-encode them so the
 * pixels on screen match the brand hex values (#FE572A stays orange-red).
 */
function brand(hex: string): string {
  const enc = (c: number) => {
    const x = c / 255
    const y = x <= 0.0031308 ? 12.92 * x : 1.055 * Math.pow(x, 1 / 2.4) - 0.055
    return Math.round(Math.min(1, Math.max(0, y)) * 255)
      .toString(16)
      .padStart(2, '0')
  }
  const h = hex.replace('#', '')
  return `#${enc(parseInt(h.slice(0, 2), 16))}${enc(parseInt(h.slice(2, 4), 16))}${enc(parseInt(h.slice(4, 6), 16))}`
}

// Shared base: dark BASQA palette, 3D lights only (no HDR environment download,
// so nothing is fetched from the network), grain on.
const BASE: GradientProps = {
  control: 'props',
  type: 'plane',
  animate: 'on',
  shader: 'defaults',
  lightType: '3d',
  envPreset: 'city',
  grain: 'on',
  wireframe: false,
  range: 'disabled',
  color1: brand('#FE572A'),
  color2: brand('#292929'),
  color3: brand('#080808'),
  cAzimuthAngle: 180,
  cPolarAngle: 90,
  cameraZoom: 1,
  positionY: 0,
  positionZ: 0,
  rotationX: 0,
  reflection: 0.1,
  enableTransition: false,
  zoomOut: false,
}

const PRESETS: Record<'hero' | 'banner', GradientProps> = {
  // noticeable but tasteful
  hero: {
    ...BASE,
    uSpeed: 0.12,
    uStrength: 2.6,
    uDensity: 1.2,
    uFrequency: 5.5,
    uAmplitude: 1,
    brightness: 1.0,
    cDistance: 3.4,
    positionX: -1.2,
    rotationY: 10,
    rotationZ: 50,
  },
  // calmer, slower, lower intensity
  banner: {
    ...BASE,
    uSpeed: 0.06,
    uStrength: 1.6,
    uDensity: 1.0,
    uFrequency: 4.0,
    uAmplitude: 0.6,
    brightness: 0.85,
    cDistance: 1.1,
    positionX: 0,
    rotationY: 0,
    rotationZ: 0,
  },
}

// The gradient is drawn on a 10x10 plane. On very wide, short strips (a banner is
// ~7:1) the plane edge would show, so the camera moves closer as the aspect grows.
// k = how many "plane units" of half-width we allow the view to span (fov 45deg).
const COVER_K: Record<'hero' | 'banner', number> = { hero: 11, banner: 7.2 }

function useViewportAspect(): number {
  const read = () => {
    const w = window.innerWidth || document.documentElement.clientWidth || 1
    const h = window.innerHeight || document.documentElement.clientHeight || 1
    return w / Math.max(1, h)
  }
  const [aspect, setAspect] = useState(read)
  useEffect(() => {
    const onResize = () => setAspect(read())
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [])
  return aspect
}

export function GradientBackground({ variant }: { variant: 'hero' | 'banner' }) {
  const aspect = useViewportAspect()
  const preset = PRESETS[variant]
  const cDistance = Math.min(preset.cDistance ?? 3, COVER_K[variant] / Math.max(1, aspect))
  return (
    <div className="bq-layer" aria-hidden="true">
      <ShaderGradientCanvas
        style={{ position: 'absolute', inset: 0 }}
        pixelDensity={cappedDpr(1.5)}
        fov={45}
        lazyLoad={false}
        pointerEvents="none"
        powerPreference="low-power"
      >
        <ShaderGradient {...preset} cDistance={Number(cDistance.toFixed(2))} />
      </ShaderGradientCanvas>
    </div>
  )
}
