import React, { useEffect, useState } from 'react'
import { api } from '../api.js'

export default function RouteMode({ region, now, horizon, inject, onRoute }) {
  const dests = (region.facilities || []).map((f) => f.node)
  const [dest, setDest] = useState(dests[0] || null)
  const [data, setData] = useState(null)
  const origin = region.ems_origin

  useEffect(() => {
    if (!origin || !dest) return
    api.routes(region.id, { from: origin, to: dest, now, horizon, inject })
      .then((d) => {
        setData(d)
        const path = d.forecast?.edges?.length ? d.forecast : d.normal
        onRoute?.(null) // route drawn on Overview map only when navigating back
      })
      .catch(() => setData(null))
  }, [region.id, origin, dest, now, horizon, inject])

  if (!origin) return <div className="pane">
    <p style={{ color: 'var(--dim)' }}>Route Mode applies to replay regions with a
    routing graph. The live-proof region tracks point closures against live data
    instead.</p></div>

  const fmt = (r) => r?.time == null ? 'NO GROUND ROUTE' : `${r.time} min`
  const names = (r) => (r?.edges || []).map((e) => e.name).join(' → ') || '—'

  return (
    <div className="pane">
      <p style={{ marginBottom: 12 }}>
        From <b>{region.nodes[origin].label}</b> to{' '}
        <select className="sel" value={dest} onChange={(e) => setDest(e.target.value)}>
          {dests.map((d) => <option key={d} value={d}>{region.nodes[d].label}</option>)}
        </select>
        {'  '}viewing <b>{horizon === 0 ? 'Now' : `+${horizon}h`}</b>
        {inject > 0 && <span style={{ color: 'var(--yellow)' }}> · injection +{inject} ft</span>}
      </p>

      {data && <>
        <div className="routebox">
          <h3>Normal route (no closures)</h3>
          <div className="big">{fmt(data.normal)}</div>
          <div style={{ color: 'var(--dim)', fontSize: 12.5 }}>{names(data.normal)}</div>
        </div>
        <div className="routebox">
          <h3>Current-safe route (closures as of now)</h3>
          <div className="big" style={{ color: data.current?.time == null ? 'var(--red)' : undefined }}>
            {fmt(data.current)}</div>
          <div style={{ color: 'var(--dim)', fontSize: 12.5 }}>{names(data.current)}</div>
        </div>
        <div className="routebox">
          <h3>Forecast-safe route (closures by {horizon === 0 ? 'now' : `+${horizon}h`})</h3>
          <div className="big" style={{ color: data.forecast?.time == null ? 'var(--red)' : undefined }}>
            {fmt(data.forecast)}</div>
          <div style={{ color: 'var(--dim)', fontSize: 12.5 }}>{names(data.forecast)}</div>
          {data.added_delay_min != null && data.added_delay_min > 0 && (
            <div style={{ marginTop: 6, color: 'var(--orange)' }}>
              +{data.added_delay_min} min vs normal</div>)}
        </div>
        {data.last_reliable_departure && (
          <div className="dep">⏱ <b>Last reliable departure: {data.last_reliable_departure}</b>
            {' '}— after this, the forecast shows no ground route from{' '}
            {region.nodes[origin].label}. Departing earlier keeps a margin for error.</div>
        )}
      </>}
    </div>
  )
}
