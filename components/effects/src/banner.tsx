import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './base.css'
import { shouldUseEffects } from './capabilities'
import { EffectsErrorBoundary } from './components/ErrorBoundary'
import { GradientBackground } from './components/GradientBackground'
import { BANNER_DEFAULTS, readParams, type BannerParams } from './params'

function BannerText({ p }: { p: BannerParams }) {
  return (
    <div className="bq-banner-text">
      <h1 className="bq-banner-title">{p.title}</h1>
      {p.subtitle && <p className="bq-banner-subtitle">{p.subtitle}</p>}
    </div>
  )
}

const StaticBg = () => <div className="bq-layer bq-static-banner" aria-hidden="true" />

function Banner() {
  const p = readParams(BANNER_DEFAULTS)
  const live = shouldUseEffects(p.effects)
  return (
    <div className="bq-root" style={{ height: `${p.height}px` }} data-mode={live ? 'webgl' : 'static'}>
      {live ? (
        <EffectsErrorBoundary fallback={<StaticBg />}>
          <GradientBackground variant="banner" />
          <div className="bq-layer bq-veil-banner" aria-hidden="true" />
        </EffectsErrorBoundary>
      ) : (
        <StaticBg />
      )}
      <BannerText p={p} />
    </div>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Banner />
  </StrictMode>,
)
