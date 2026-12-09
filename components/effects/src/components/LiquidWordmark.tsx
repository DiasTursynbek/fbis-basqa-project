import { LiquidMetal } from '@paper-design/shaders-react'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { cappedDpr } from '../capabilities'
import { renderWordmarkImage, type WordmarkImage } from '../wordmark'

interface Props {
  text: string
  maxHeight: number
}

/** "BASQA" wordmark in liquid metal (@paper-design/shaders-react, Apache-2.0). */
export function LiquidWordmark({ text, maxHeight }: Props) {
  const [img, setImg] = useState<WordmarkImage | null>(null)
  const [failed, setFailed] = useState(false)
  const boxRef = useRef<HTMLDivElement>(null)
  const [box, setBox] = useState({ w: 0, h: 0 })

  useEffect(() => {
    let alive = true
    renderWordmarkImage(text)
      .then((r) => alive && setImg(r))
      .catch((e) => {
        console.warn('[basqa-effects] wordmark render failed:', e)
        if (alive) setFailed(true)
      })
    return () => {
      alive = false
    }
  }, [text])

  useLayoutEffect(() => {
    const el = boxRef.current
    if (!el) return
    const update = () => {
      const r = el.getBoundingClientRect()
      setBox({ w: Math.round(r.width), h: Math.round(r.height) })
    }
    update()
    const ro = new ResizeObserver(update)
    ro.observe(el)
    return () => ro.disconnect()
  }, [img])

  if (failed) {
    return (
      <p className="bq-wordmark-text" style={{ fontSize: Math.round(maxHeight * 0.55) }}>
        {text}
      </p>
    )
  }

  const aspect = img?.aspect ?? 4.5
  const dpr = cappedDpr(1.5)
  // ShaderMount otherwise renders at >= 2x; cap the drawing buffer to ~1.5x the box.
  const maxPixelCount = Math.max(1, Math.round(box.w * box.h * dpr * dpr))

  return (
    <div
      ref={boxRef}
      className={`bq-wordmark-metal${img ? ' is-ready' : ''}`}
      style={{
        height: `min(${maxHeight}px, calc(min(88vw, 980px) / ${aspect.toFixed(4)}))`,
        width: 'auto',
        aspectRatio: String(aspect),
      }}
      aria-hidden="true"
    >
      {img && box.w > 0 && (
        <LiquidMetal
          style={{ width: '100%', height: '100%' }}
          image={img.url}
          colorBack="#00000000"
          colorTint="#FFFFFF"
          shape="none"
          fit="contain"
          scale={1}
          speed={0.6}
          repetition={2.2}
          softness={0.12}
          shiftRed={0.25}
          shiftBlue={0.25}
          distortion={0.08}
          contour={0.45}
          angle={70}
          minPixelRatio={1}
          maxPixelCount={maxPixelCount}
        />
      )}
    </div>
  )
}
