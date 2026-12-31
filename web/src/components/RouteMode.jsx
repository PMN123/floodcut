import React, { useEffect, useMemo, useState } from 'react'
import { api } from '../api.js'
import { routeGeometry } from '../view.js'

const OPTIONS = [
  ['forecast', 'Selected horizon'],
  ['current', 'Replay clock'],
  ['normal', 'Without closures'],
]

export function useRoute(region, view) {
  const [dest, setDest] = useState(region.facilities[0]?.node)
  const [key, setKey] = useState('forecast')
  const [result, setResult] = useState(null)
  const [attempt, setAttempt] = useState(0)
  const origin = region.ems_origin
  useEffect(() => {
    if (!origin || !dest) return
    const controller = new AbortController()
    const { signal } = controller
    api
      .routes(region.id, { from: origin, to: dest, ...view }, signal)
      .then((data) => {
        if (!signal.aborted) setResult({ dest, view, data })
      })
      .catch(() => {
        if (!signal.aborted) setResult({ dest, view, error: true })
      })
    return () => controller.abort()
  }, [region.id, dest, origin, view, attempt])
  const match = result?.dest === dest && result?.view === view
  const data = match ? result.data : null
  const line = useMemo(() => routeGeometry(region, data?.[key]), [region, data, key])
  return {
    dest,
    setDest,
    data,
    key,
    setKey,
    line,
    error: match && result.error,
    retry: () => {
      setResult(null)
      setAttempt((n) => n + 1)
    },
  }
}

function routeTime(path) {
  return path?.time == null ? 'No ground route' : path.time + ' min'
}

export function RouteSummary({ region, route, compare, clock }) {
  const { dest, data, key, error } = route
  if (!dest) return null
  const label = key === 'normal' ? 'Baseline' : key === 'current' ? 'Replay clock' : clock
  return (
    <div className="route-summary">
      <strong>{region.nodes[dest].label}</strong>
      {error ? (
        <span>Route unavailable</span>
      ) : !data ? (
        <span>Calculating route…</span>
      ) : (
        <span>
          {label} · <b>{routeTime(data[key])}</b>
          {data.access_loss_time && (
            <>
              {' '}
              · Modeled loss at <b>{data.access_loss_time}</b>
            </>
          )}
        </span>
      )}
      {compare && <button onClick={compare}>Compare routes →</button>}
    </div>
  )
}

export default function RouteMode({ region, route, clock }) {
  const { dest, setDest, data, error, key, setKey, retry } = route
  const originLabel = region.nodes[region.ems_origin].label
  return (
    <>
      <div className="board-heading">
        <span className="eyebrow">Modeled routes · {clock}</span>
        <h1>From {originLabel}</h1>
        <label className="route-dest">
          Destination
          <select
            className="sel"
            value={dest}
            onChange={(e) => {
              setDest(e.target.value)
              setKey('forecast')
            }}
          >
            {region.facilities.map((f) => (
              <option key={f.node} value={f.node}>
                {region.nodes[f.node].label}
              </option>
            ))}
          </select>
        </label>
      </div>
      {error ? (
        <div className="notice" role="alert">
          Route comparison unavailable.{' '}
          <button className="btn" onClick={retry}>
            Retry
          </button>
        </div>
      ) : !data ? (
        <p className="loading" role="status">
          Comparing routes…
        </p>
      ) : (
        <div className="route-body">
          {data.access_loss_time && (
            <div className="loss">
              <h2>Modeled access loss at {data.access_loss_time}</h2>
              <p>
                At this time the last path closes. Routes use 3-minute flood estimates. The facility board
                checks for isolation every 15 minutes.
              </p>
            </div>
          )}
          <div className="route-options" role="group" aria-label="Path on map">
            {OPTIONS.map(([id, title]) => (
              <button key={id} aria-pressed={key === id} onClick={() => setKey(id)}>
                <span>{title}</span>
                <strong className={data[id]?.time == null ? 'blocked' : ''}>{routeTime(data[id])}</strong>
              </button>
            ))}
          </div>
          <p className="route-path">
            {data[key]?.edges.map((e) => e.name).join(' → ') ||
              'No connected path remains in this modeled road network.'}
          </p>
          {data.added_delay_min > 0 && (
            <p className="notice">The forecast adds {data.added_delay_min} minutes to the baseline route.</p>
          )}
          <p className="footnote">
            These estimates describe connectivity only. They cannot establish a safe route or a departure
            deadline.
          </p>
        </div>
      )}
    </>
  )
}
