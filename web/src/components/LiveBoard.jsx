import React from 'react'
import { SEV_COLOR } from '../api.js'
import { OBS_STATUS, utc } from '../view.js'

export default function LiveBoard({ data, onSelect }) {
  const recorded = data.mode === 'recorded'
  const missing = data.cards.every((c) => c.status === 'unknown')
  return (
    <>
      <div className="board-heading">
        <span className="eyebrow">Monroe Lake · NOAA / USGS</span>
        <h1>Impact thresholds</h1>
        <p>
          {recorded ? 'Recorded levels on 14 July 2026. ' : ''}
          {data.count} surveyed points. A threshold crossing alone cannot confirm a road closure.
        </p>
        {missing && (
          <p className="notice">
            No recent reading in the local store. Use the July recording to explore the surveyed thresholds, or
            run ingestion to retrieve newer observations.
          </p>
        )}
      </div>
      {data.cards.map((c) => (
        <button
          key={c.id}
          aria-haspopup="dialog"
          className="card"
          style={{ '--severity': SEV_COLOR[c.status] }}
          onClick={() => onSelect(c.id)}
        >
          <span className="row1">
            <span className="tag">{OBS_STATUS[c.status]}</span>
            {c.status !== 'unknown' && c.margin_ft != null && (
              <span className="ttt">
                {c.margin_ft >= 0 ? '+' : ''}
                {c.margin_ft} ft
              </span>
            )}
          </span>
          <strong className="card-title">{c.title}</strong>
          <span className="cons">
            Threshold {c.thr} ft{c.observed != null && ' · Last reading ' + c.observed + ' ft'}
          </span>
          {c.forecast_crossing && <span className="act">Forecast crossing {utc(c.forecast_crossing)}</span>}
          <span className="meta">
            <span>
              {recorded ? 'Recorded observation' : c.observed_ts ? utc(c.observed_ts) : 'No observation time'}
            </span>
            <span className="evidence-link">Evidence →</span>
          </span>
        </button>
      ))}
    </>
  )
}
