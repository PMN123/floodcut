import React, { useEffect, useState } from 'react'
import { api } from '../api.js'

const ST_COLOR = {
  fresh: 'var(--green)',
  aging: 'var(--yellow)',
  stale: 'var(--orange)',
  never: 'var(--faint)',
  unknown: 'var(--faint)',
}

export default function Sources({ region, recorded }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    let active = true
    setData(null)
    setError(false)
    api
      .sources(region.id)
      .then((value) => {
        if (active) setData(value)
      })
      .catch(() => {
        if (active) setError(true)
      })
    return () => {
      active = false
    }
  }, [region.id])
  if (error)
    return (
      <div className="pane notice" role="alert">
        Source status could not be loaded. Reopen this view to retry.
      </div>
    )
  if (!data) return <div className="loading">Loading…</div>
  return (
    <main className="pane">
      <div className="pane-heading">
        <span className="eyebrow">Data provenance</span>
        <h1>Sources</h1>
        <p>
          {recorded
            ? 'The July 14 recording contains one historical NOAA observation. Current ingestion runs do not change it.'
            : region.mode === 'replay'
              ? 'The Erwin replay uses modeled values. Ingestion runs do not change this scenario.'
              : 'Retrieval times show when the worker ran. Inspect the observation time separately.'}
        </p>
      </div>
      {!recorded && (
        <>
          <h2>Ingestion history</h2>
          <div className="table-scroll">
            <table className="tbl" style={{ marginBottom: 26 }}>
              <thead>
                <tr>
                  <th>Worker</th>
                  <th>Status</th>
                  <th>Last run</th>
                  <th>Detail</th>
                </tr>
              </thead>
              <tbody>
                {data.runs.map((r, i) => (
                  <tr key={i}>
                    <td>
                      <b>{r.source}</b>
                    </td>
                    <td>
                      <span className="dot" style={{ background: ST_COLOR[r.staleness] }} />
                      {r.status} · {r.staleness}
                    </td>
                    <td>{r.fetched_at}</td>
                    <td style={{ color: 'var(--dim)', fontSize: 12 }}>
                      {typeof r.detail === 'object' && r.detail
                        ? Object.entries(r.detail)
                            .map(
                              ([key, value]) =>
                                `${key.replaceAll('_', ' ')}: ${typeof value === 'object' ? JSON.stringify(value) : value}`,
                            )
                            .join(' · ')
                        : String(r.detail ?? '—')}
                    </td>
                  </tr>
                ))}
                {data.runs.length === 0 && (
                  <tr>
                    <td colSpan={4} style={{ color: 'var(--faint)' }}>
                      No retrieval history available. Live freshness has not been established.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </>
      )}
      <h2>Source registry</h2>
      <div className="table-scroll">
        <table className="tbl">
          <thead>
            <tr>
              <th>Source</th>
              <th>Owner</th>
              <th>Refresh</th>
              <th>Fields</th>
              <th>Kind</th>
              <th>License</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(data.registry).map(([id, s]) => (
              <tr key={id}>
                <td>
                  {/^https?:\/\//.test(s.url || '') ? (
                    <a href={s.url} target="_blank" rel="noreferrer">
                      {s.label} ↗
                    </a>
                  ) : (
                    <b>{s.label}</b>
                  )}
                </td>
                <td>{s.owner}</td>
                <td>{s.refresh}</td>
                <td style={{ color: 'var(--dim)', fontSize: 12 }}>{s.fields}</td>
                <td style={{ fontSize: 12 }}>{s.kind}</td>
                <td style={{ color: 'var(--faint)', fontSize: 11.5 }}>{s.license}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p style={{ marginTop: 14, fontSize: 12, color: 'var(--faint)', maxWidth: 720 }}>
        {!recorded && data.integrity}
      </p>
    </main>
  )
}
