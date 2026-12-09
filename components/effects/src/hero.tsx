import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './base.css'
import { shouldUseEffects } from './capabilities'
import { EffectsErrorBoundary } from './components/ErrorBoundary'
import { GradientBackground } from './components/GradientBackground'
import { LiquidWordmark } from './components/LiquidWordmark'
import { HERO_DEFAULTS, readParams, type HeroParams } from './params'

function StaticHero({ p }: { p: HeroParams }) {
  return (
    <>
      <div className="bq-layer bq-static-hero" aria-hidden="true" />
      <div className="bq-hero-center">
        <p className="bq-wordmark-text" style={{ fontSize: `min(${Math.round(p.height * 0.2)}px, 11vw)` }}>
          {p.title}
        </p>
        {p.tagline && <span className="bq-glass-pill">{p.tagline}</span>}
      </div>
    </>
  )
}

function LiveHero({ p }: { p: HeroParams }) {
  return (
    <>
      <GradientBackground variant="hero" />
      <div className="bq-layer bq-veil-hero" aria-hidden="true" />
      <div className="bq-hero-center">
        <LiquidWordmark text={p.title} maxHeight={Math.round(p.height * 0.4)} />
        {p.tagline && <span className="bq-glass-pill">{p.tagline}</span>}
      </div>
    </>
  )
}

function Hero() {
  const p = readParams(HERO_DEFAULTS)
  const live = shouldUseEffects(p.effects)
  return (
    <div className="bq-root" style={{ height: `${p.height}px` }} data-mode={live ? 'webgl' : 'static'}>
      <h1 className="bq-sr-only">{p.title}</h1>
      {live ? (
        <EffectsErrorBoundary fallback={<StaticHero p={p} />}>
          <LiveHero p={p} />
        </EffectsErrorBoundary>
      ) : (
        <StaticHero p={p} />
      )}
    </div>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Hero />
  </StrictMode>,
)
