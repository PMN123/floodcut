import React from 'react'
import { SEV_COLOR } from '../api.js'
import { duration } from '../view.js'

const TAG = { flooded: 'Flooded', unsafe: 'Within forecast', watch: 'Watch', open: 'Open' }

export default function ActionBoard({ data, onSelect, clock }) {
  return (
    <>
      <div className="board-heading">
        <span className="eyebrow">Erwin · Hurricane Helene · 2024</span>
        <h1>Access outlook</h1>
        <p>
          {data.urgent} of {data.count} impacts by {clock} · modeled
        </p>
      </div>
      {data.cards.map((c) => (
        <button
          key={c.id}
          aria-haspopup="dialog"
          className="card"
          style={{ '--severity': SEV_COLOR[c.sev] }}
          onClick={() => onSelect(c.id)}
        >
          <span className="row1">
            <span className="tag">{c.fac_node && c.sev === 'flooded' ? 'Isolated' : TAG[c.sev]}</span>
            {!c.fac_node && <span className="ref">{c.id}</span>}
            <span className="ttt">
              {duration(c.ttt)} <small>{c.clock}</small>
            </span>
          </span>
          <strong className="card-title">{c.title}</strong>
          <span className="cons">{c.consequence}</span>
          <span className="act">{c.action.head}</span>
          <span className="meta">
            <span>{c.confidence} scenario confidence</span>
            <span className="evidence-link">Evidence →</span>
          </span>
        </button>
      ))}
      {!data.cards.length && <p className="notice">No modeled crossings within the replay window.</p>}
    </>
  )
}
