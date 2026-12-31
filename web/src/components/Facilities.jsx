import React, { useEffect, useState } from 'react'
import { api } from '../api.js'

export default function Facilities({ region, now, horizon, inject }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    if (!region.facilities.length) return
    let active = true
    setData(null)
    setError(false)
    api
      .facilities(region.id, { now, horizon, inject })
      .then((value) => {
        if (active) setData(value)
      })
      .catch(() => {
        if (active) setError(true)
      })
    return () => {
      active = false
    }
  }, [region.id, now, horizon, inject])
  if (!region.facilities.length) return <p className="pane">No tracked facilities in this region.</p>
  if (error)
    return (
      <div className="pane notice" role="alert">
        Facility data could not be loaded. Reopen this view to retry.
      </div>
    )
  if (!data) return <div className="loading">Loading…</div>
  return (
    <main className="pane">
      <div className="pane-heading">
        <span className="eyebrow">Modeled replay</span>
        <h1>Facility access · {horizon === 0 ? 'now' : `+${horizon}h`}</h1>
        <p>
          The first isolation check runs on a 15-minute grid. The route comparison uses 3-minute flood estimates
          and may show an earlier loss of access.
        </p>
      </div>
      <div className="table-scroll" role="region" aria-label="Facility access comparison" tabIndex={0}>
        <table className="tbl">
          <thead>
            <tr>
              <th>Facility</th>
              <th>Type</th>
              <th>First isolation check</th>
              <th>Ground access</th>
              <th>Minutes</th>
              <th>Vulnerability context</th>
            </tr>
          </thead>
          <tbody>
            {data.facilities.map((f) => (
              <tr key={f.node}>
                <td>
                  <b>{f.name}</b>
                  <br />
                  <span style={{ color: 'var(--faint)', fontSize: 11.5 }}>{f.note}</span>
                </td>
                <td>{f.type}</td>
                <td style={{ color: f.isolation_hour == null ? 'var(--green)' : 'var(--orange)' }}>
                  {f.isolation_clock}
                </td>
                <td>
                  {f.reachable_at_view ? (
                    <span style={{ color: 'var(--green)' }}>✓ yes</span>
                  ) : (
                    <span style={{ color: 'var(--red)' }}>✗ NO GROUND ROUTE</span>
                  )}
                </td>
                <td>{f.route_min_at_view ?? '—'}</td>
                <td style={{ color: 'var(--dim)', fontSize: 12.5 }}>{f.vuln}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p style={{ marginTop: 12, fontSize: 11.5, color: 'var(--faint)' }}>
        Vulnerability descriptions are illustrative planning context, not a verified local population inventory.
        No individual records are used in this view.
      </p>
    </main>
  )
}
