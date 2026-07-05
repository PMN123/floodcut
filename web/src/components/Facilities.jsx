import React, { useEffect, useState } from 'react'
import { api } from '../api.js'

export default function Facilities({ region, now, horizon, inject }) {
  const [data, setData] = useState(null)
  useEffect(() => {
    api.facilities(region.id, { now, horizon, inject }).then(setData).catch(() => {})
  }, [region.id, now, horizon, inject])
  if (!region.facilities?.length) return <div className="pane">
    <p style={{ color: 'var(--dim)' }}>No tracked facilities in this region — the
    live-proof region tracks RTFI reference points directly.</p></div>
  if (!data) return <div className="loading">Loading…</div>
  return (
    <div className="pane">
      <table className="tbl">
        <thead><tr>
          <th>Facility</th><th>Type</th><th>Isolation</th>
          <th>Reachable @ view</th><th>Route (min)</th><th>Vulnerability context</th>
        </tr></thead>
        <tbody>
          {data.facilities.map((f) => (
            <tr key={f.node}>
              <td><b>{f.name}</b><br />
                <span style={{ color: 'var(--faint)', fontSize: 11.5 }}>{f.note}</span></td>
              <td>{f.type}</td>
              <td style={{ color: f.isolation_hour == null ? 'var(--green)' : 'var(--orange)' }}>
                {f.isolation_clock}</td>
              <td>{f.reachable_at_view
                ? <span style={{ color: 'var(--green)' }}>✓ yes</span>
                : <span style={{ color: 'var(--red)' }}>✗ NO GROUND ROUTE</span>}</td>
              <td>{f.route_min_at_view ?? '—'}</td>
              <td style={{ color: 'var(--dim)', fontSize: 12.5 }}>{f.vuln}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p style={{ marginTop: 12, fontSize: 11.5, color: 'var(--faint)' }}>
        Vulnerability context is aggregate (HHS emPOWER tract-level, FEMA NRI) —
        never an individual registry. No PII anywhere in FloodCut.</p>
    </div>
  )
}
