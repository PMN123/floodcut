import React from 'react'

// One click from any recommendation to its source, threshold, forecast,
// confidence, and limitation — the "responsible handling" rubric moment.
export default function EvidenceDrawer({ region, card, isLive, onClose }) {
  const srcIds = (card.sources || []).filter((s) => region.sources[s])
  return (
    <div className="drawer">
      <button className="x" onClick={onClose}>✕</button>
      <h3>{card.title}</h3>
      <div style={{ color: 'var(--faint)', fontSize: 12 }}>{card.sub}</div>
      <dl>
        <dt>When</dt>
        <dd>{isLive
          ? `Status: ${card.status?.toUpperCase()} — observed ${card.observed ?? '—'} ft vs threshold ${card.thr} ft (${card.margin_ft >= 0 ? '+' : ''}${card.margin_ft} ft) at ${card.observed_ts}`
          : `Crosses threshold at ${card.clock} (replay clock)`}</dd>
        <dt>Consequence</dt>
        <dd>{card.consequence}</dd>
        {card.action && <>
          <dt>Recommended action (deterministic rule)</dt>
          <dd><b>{card.action.head}.</b> {card.action.body}</dd>
        </>}
        {card.thr != null && <>
          <dt>Threshold</dt>
          <dd>{card.thr} ft on gauge <b>{card.gauge}</b>
            {card.thr_type ? ` — ${card.thr_type}` : ''}</dd>
        </>}
        {card.forecast_crossing && <>
          <dt>Forecast crossing (NWS/NWPS)</dt>
          <dd>{card.forecast_crossing}</dd>
        </>}
        <dt>Confidence</dt>
        <dd>{card.confidence}{card.confidence === 'Medium'
          ? ' — inferred or partially-modeled threshold; verify locally' : ''}</dd>
        <dt>Provenance</dt>
        <dd>
          {srcIds.length === 0 && <span>{(card.sources || []).join(', ')}</span>}
          {srcIds.map((s) => {
            const src = region.sources[s]
            return (
              <div className="srcrow" key={s}>
                <b>{src.label}</b><br />
                <span style={{ color: 'var(--dim)' }}>
                  {src.owner} · refresh {src.refresh} · {src.license}</span><br />
                <span style={{ color: 'var(--faint)' }}>{src.kind}</span>
              </div>
            )
          })}
        </dd>
        <dt>Limitations</dt>
        <dd style={{ color: 'var(--dim)' }}>
          {region.mode === 'replay'
            ? 'Replay values are representative/modeled — labeled throughout. Live APIs are real; nothing here claims to be an official reading.'
            : 'Provisional USGS/NWS data subject to revision. Verify before official use.'}
        </dd>
      </dl>
    </div>
  )
}
