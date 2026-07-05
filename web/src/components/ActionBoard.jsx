import React from 'react'
import { SEV_COLOR } from '../api.js'

const TAG = { flooded: 'FLOODED', unsafe: 'LIKELY UNSAFE', watch: 'WATCH', info: 'WATCH' }

export function fmtDur(h) {
  if (h == null) return '—'
  if (h <= 0) return 'NOW'
  const H = Math.floor(h), M = Math.round((h - H) * 60)
  return '+' + (H ? `${H}h ` : '') + (M ? `${M}m` : H ? '' : '0m')
}

export default function ActionBoard({ data, selected, onSelect }) {
  return (
    <aside className="board">
      <h2>Action board — {data.count} issues · {data.urgent} urgent</h2>
      {data.cards.map((c) => {
        const col = SEV_COLOR[c.sev] || SEV_COLOR.info
        return (
          <div key={c.id}
            className={'card' + (selected?.id === c.id ? ' sel' : '')}
            style={{ borderLeftColor: col }}
            onClick={() => onSelect(c)}>
            <div className="row1">
              <span className="tag" style={{ background: col + '33', color: col }}>
                {TAG[c.kind] || 'WATCH'}</span>
              <span className="ttt">{fmtDur(c.ttt)}<br />
                <small>{c.clock}</small></span>
            </div>
            <h3>{c.title}</h3>
            <p className="cons">{c.consequence}</p>
            <div className="act"><b>▸ {c.action.head}.</b> {c.action.body}</div>
            <div className="meta">
              <span style={{ color: SEV_COLOR[c.confidence === 'High' ? 'open' : 'watch'] }}>
                ● {c.confidence} confidence</span>
              <span>·</span>
              <span>{c.fac_node ? 'route + gauge analysis' : 'USGS RTFI + gauge'}</span>
            </div>
          </div>
        )
      })}
    </aside>
  )
}
