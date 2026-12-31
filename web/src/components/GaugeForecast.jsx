import React from 'react'

const timeLabel = (value) =>
  new Date(value).toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    timeZoneName: 'short',
  })

export default function GaugeForecast({ card }) {
  const now = Date.now()
  const issued = Date.parse(card.forecast?.issued)
  const points = (card.forecast?.series || [])
    .map((p) => ({ t: Date.parse(p.validTime), y: p.primary == null ? NaN : Number(p.primary) }))
    .filter((p) => Number.isFinite(p.t) && Number.isFinite(p.y) && p.y > -900 && p.t >= now)
    .sort((a, b) => a.t - b.t)
  const threshold = Number(card.thr)
  const usable =
    card.forecast_usable === true &&
    Number.isFinite(issued) &&
    issued <= now &&
    now - issued <= 24 * 3600000 &&
    Number.isFinite(threshold) &&
    points.length >= 2
  const box = { padding: '14px', border: '1px solid var(--line, #334155)', borderRadius: 12, margin: '16px 0' }
  if (!usable)
    return (
      <section style={box} aria-label="Official forecast availability">
        <h4 style={{ margin: '0 0 8px' }}>Official gauge forecast</h4>
        <p style={{ margin: 0, fontSize: 13 }}>
          {card.forecast_limitation || 'No usable current forecast curve is available.'} A crossing time cannot
          be inferred from the last observation alone.
        </p>
        {card.forecast?.issued && (
          <p style={{ fontSize: 12 }}>
            Last issued: {timeLabel(card.forecast.issued)}. Historical data is not shown as a current forecast.
          </p>
        )}
      </section>
    )
  const observationTime = Date.parse(card.observed_ts)
  const observed = Number(card.observed)
  const showObservation =
    card.observed != null &&
    Number.isFinite(observed) &&
    Number.isFinite(observationTime) &&
    observationTime <= now &&
    now - observationTime < 2 * 3600000
  const values = [...points.map((p) => p.y), threshold, ...(showObservation ? [observed] : [])]
  const span = Math.max(0.6, Math.max(...values) - Math.min(...values))
  const low = Math.min(...values) - span * 0.15
  const high = Math.max(...values) + span * 0.2
  const start = Math.min(points[0].t, ...(showObservation ? [observationTime] : []))
  const end = points[points.length - 1].t
  const x = (t) => 48 + ((t - start) / Math.max(1, end - start)) * 306
  const y = (v) => 145 - ((v - low) / (high - low)) * 118
  const path = points.map((p) => `${x(p.t).toFixed(2)},${y(p.y).toFixed(2)}`).join(' ')
  const peak = Math.max(...points.map((p) => p.y))
  const margin = threshold - peak
  return (
    <section style={box} aria-label="Official gauge forecast compared with surveyed threshold">
      <h4 style={{ margin: '0 0 5px' }}>Forecast → impact threshold</h4>
      <p style={{ margin: '0 0 8px', fontSize: 12, color: 'var(--dim)' }}>
        NWS/NWPS · feet · gauge-specific elevation reference
      </p>
      <svg
        viewBox="0 0 380 185"
        role="img"
        aria-label={`Official forecast peak ${peak.toFixed(2)} feet compared with surveyed impact threshold ${threshold.toFixed(2)} feet. ${margin > 0 ? 'Remains below threshold over the available forecast.' : 'Forecast reaches or exceeds threshold.'}`}
        style={{ display: 'block', width: '100%', overflow: 'visible' }}
      >
        {[low, (low + high) / 2, high].map((v) => (
          <g key={v}>
            <line x1="48" x2="354" y1={y(v)} y2={y(v)} stroke="#64748b" opacity="0.25" />
            <text x="41" y={y(v) + 4} textAnchor="end" fontSize="10" fill="#63717e">
              {v.toFixed(1)}
            </text>
          </g>
        ))}
        <line x1="48" x2="354" y1={y(threshold)} y2={y(threshold)} stroke="#b85a14" strokeDasharray="5 4" />
        <text x="354" y={y(threshold) - 6} textAnchor="end" fontSize="10" fill="#a45417">
          Impact {threshold.toFixed(2)} ft
        </text>
        <polyline points={path} fill="none" stroke="#007aff" strokeWidth="2.5" />
        {showObservation && (
          <circle
            cx={x(observationTime)}
            cy={y(observed)}
            r="4"
            fill="#f8fafc"
            stroke="#0f172a"
            strokeWidth="1.5"
          >
            <title>
              Observed {observed.toFixed(2)} ft at {timeLabel(card.observed_ts)}
            </title>
          </circle>
        )}
        <text x="48" y="166" fontSize="10" fill="#63717e">
          {new Date(start).toLocaleDateString([], { month: 'short', day: 'numeric' })}
        </text>
        <text x="354" y="166" textAnchor="end" fontSize="10" fill="#63717e">
          {new Date(end).toLocaleDateString([], { month: 'short', day: 'numeric' })}
        </text>
      </svg>
      <p style={{ fontSize: 13, margin: '0 0 8px', fontWeight: 600 }}>
        {margin === 0
          ? 'Forecast peak reaches the threshold.'
          : margin > 0
            ? `Forecast peak stays ${margin.toFixed(2)} ft below this impact threshold.`
            : `Forecast peak exceeds this impact threshold by ${Math.abs(margin).toFixed(2)} ft.`}
      </p>
      {card.forecast_crossing && (
        <p style={{ fontSize: 13 }}>
          First forecast point at/above threshold: {timeLabel(card.forecast_crossing)}
        </p>
      )}
      <dl style={{ fontSize: 12, margin: 0, display: 'grid', gridTemplateColumns: '70px 1fr', gap: '5px 8px' }}>
        <dt>Issued</dt>
        <dd style={{ margin: 0 }}>{timeLabel(card.forecast.issued)}</dd>
        <dt>Coverage</dt>
        <dd style={{ margin: 0 }}>
          {timeLabel(points[0].t)} – {timeLabel(end)}
        </dd>
        <dt>Legend</dt>
        <dd style={{ margin: 0 }}>
          Blue: official forecast · orange: surveyed threshold
          {showObservation ? ' · white: recent observation' : ''}
        </dd>
      </dl>
      <p style={{ margin: '10px 0 0', fontSize: 11, color: 'var(--dim)' }}>
        The line connects official forecast points; it is not an uncertainty interval. Below threshold does not
        confirm a road is safe. Values must share the same gauge and elevation reference.
      </p>
    </section>
  )
}
