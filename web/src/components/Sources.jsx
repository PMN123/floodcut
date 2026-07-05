import React, { useEffect, useState } from 'react'
import { api } from '../api.js'

const ST_COLOR = { fresh: 'var(--green)', aging: 'var(--yellow)',
  stale: 'var(--orange)', never: 'var(--faint)', unknown: 'var(--faint)' }

export default function Sources({ region }) {
  const [data, setData] = useState(null)
  useEffect(() => { api.sources(region.id).then(setData).catch(() => {}) }, [region.id])
  if (!data) return <div className="loading">Loading…</div>
  return (
    <div className="pane">
      <h2 style={{ fontSize: 13, color: 'var(--faint)', textTransform: 'uppercase',
        letterSpacing: '.8px', marginBottom: 10 }}>Ingestion freshness</h2>
      <table className="tbl" style={{ marginBottom: 26 }}>
        <thead><tr><th>Worker</th><th>Status</th><th>Last run</th><th>Detail</th></tr></thead>
        <tbody>
          {data.runs.map((r, i) => (
            <tr key={i}>
              <td><b>{r.source}</b></td>
              <td><span className="dot" style={{ background: ST_COLOR[r.staleness] }} />
                {r.status} · {r.staleness}</td>
              <td>{r.fetched_at}</td>
              <td style={{ color: 'var(--dim)', fontSize: 12 }}>{JSON.stringify(r.detail)}</td>
            </tr>
          ))}
          {data.runs.length === 0 && <tr><td colSpan={4} style={{ color: 'var(--faint)' }}>
            No ingestion runs yet — run <code>python ingest/scheduler.py</code></td></tr>}
        </tbody>
      </table>
      <h2 style={{ fontSize: 13, color: 'var(--faint)', textTransform: 'uppercase',
        letterSpacing: '.8px', marginBottom: 10 }}>Source registry</h2>
      <table className="tbl">
        <thead><tr><th>Source</th><th>Owner</th><th>Refresh</th><th>Fields</th>
          <th>Kind</th><th>License</th></tr></thead>
        <tbody>
          {Object.entries(data.registry).map(([id, s]) => (
            <tr key={id}>
              <td><b>{s.label}</b></td>
              <td>{s.owner}</td>
              <td>{s.refresh}</td>
              <td style={{ color: 'var(--dim)', fontSize: 12 }}>{s.fields}</td>
              <td style={{ fontSize: 12 }}>{s.kind}</td>
              <td style={{ color: 'var(--faint)', fontSize: 11.5 }}>{s.license}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p style={{ marginTop: 14, fontSize: 12, color: 'var(--faint)', maxWidth: 720 }}>
        {data.integrity}</p>
    </div>
  )
}
