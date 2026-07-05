import React from 'react'
import { SEV_COLOR } from '../api.js'

const LABEL = { flooding: 'FLOODING NOW', near: 'NEAR THRESHOLD', open: 'OPEN', unknown: 'NO DATA' }

export default function LiveBoard({ data, selected, onSelect }) {
  return (
    <aside className="board">
      <h2>Live RTFI reference points — {data.flooding} flooding / {data.count}</h2>
      {data.cards.map((c) => {
        const col = SEV_COLOR[c.status]
        return (
          <div key={c.id}
            className={'card' + (selected?.id === c.id ? ' sel' : '')}
            style={{ borderLeftColor: col }}
            onClick={() => onSelect(c)}>
            <div className="row1">
              <span className="tag" style={{ background: col + '33', color: col }}>
                {LABEL[c.status]}</span>
              <span className="ttt">
                {c.margin_ft != null && (c.margin_ft >= 0 ? `+${c.margin_ft}` : c.margin_ft)} ft
                <br /><small>vs threshold</small></span>
            </div>
            <h3>{c.title}</h3>
            <p className="cons">{c.consequence}</p>
            <div className="meta">
              <span>threshold {c.thr} ft</span><span>·</span>
              <span>observed {c.observed ?? '—'} ft</span><span>·</span>
              <span>{c.observed_ts} ({c.observed_source})</span>
              {c.forecast_crossing && <><span>·</span>
                <span style={{ color: 'var(--orange)' }}>
                  forecast crossing {c.forecast_crossing}</span></>}
            </div>
          </div>
        )
      })}
    </aside>
  )
}
