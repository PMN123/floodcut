import React, { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api.js'
import Timeline from './components/Timeline.jsx'
import ActionBoard from './components/ActionBoard.jsx'
import LiveBoard from './components/LiveBoard.jsx'
import MapView from './components/MapView.jsx'
import EvidenceDrawer from './components/EvidenceDrawer.jsx'
import RouteMode from './components/RouteMode.jsx'
import Facilities from './components/Facilities.jsx'
import Sources from './components/Sources.jsx'
import Briefing from './components/Briefing.jsx'

const TABS = ['Overview', 'Routes', 'Facilities', 'Sources']

export default function App() {
  const [regions, setRegions] = useState([])
  const [regionId, setRegionId] = useState('erwin_tn')
  const [region, setRegion] = useState(null)
  const [now, setNow] = useState(0)
  const [horizon, setHorizon] = useState(0)
  const [inject, setInject] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [tab, setTab] = useState('Overview')
  const [actions, setActions] = useState(null)
  const [timeline, setTimeline] = useState(null)
  const [selected, setSelected] = useState(null)
  const [route, setRoute] = useState(null)
  const [briefing, setBriefing] = useState(false)
  const [error, setError] = useState(null)
  const playTimer = useRef(null)

  useEffect(() => {
    api.regions().then(setRegions).catch((e) => setError(String(e)))
  }, [])

  useEffect(() => {
    setSelected(null); setRoute(null); setNow(0); setHorizon(0); setInject(0)
    setPlaying(false)
    api.region(regionId).then(setRegion).catch((e) => setError(String(e)))
  }, [regionId])

  const isLive = region?.mode === 'live'

  const refresh = useCallback(() => {
    if (!region) return
    const p = { now, horizon, inject }
    ;(isLive ? api.live(regionId) : api.actions(regionId, p))
      .then(setActions).catch((e) => setError(String(e)))
    if (!isLive) api.timeline(regionId, { now, inject }).then(setTimeline).catch(() => {})
  }, [region, regionId, now, horizon, inject, isLive])

  useEffect(() => { refresh() }, [refresh])

  // live regions poll every 60 s — real-time responsiveness, honestly
  useEffect(() => {
    if (!isLive) return
    const t = setInterval(refresh, 60_000)
    return () => clearInterval(t)
  }, [isLive, refresh])

  // replay play loop
  useEffect(() => {
    if (!playing) { clearInterval(playTimer.current); return }
    playTimer.current = setInterval(() =>
      setNow((n) => (n >= 12 ? (setPlaying(false), n) : Math.round((n + 0.25) * 100) / 100)),
      600)
    return () => clearInterval(playTimer.current)
  }, [playing])

  if (error) return <div className="err">FloodCut API unreachable: {error}.<br />
    Start it with: <code>cd api && uvicorn floodcut.main:app</code></div>
  if (!region || !actions) return <div className="loading">Loading FloodCut…</div>

  const stage = timeline?.horizons?.[0]?.stages
  const viewStage = timeline?.horizons?.find((h) => h.h === horizon)?.stages
  const gaugeMain = Object.keys(region.gauges)[0]

  return (
    <div className="app">
      <header className="hdr">
        <h1>Flood<span>Cut</span> <small style={{ color: 'var(--faint)', fontWeight: 400 }}>
          Lifeline Access Graph</small></h1>
        <select className="sel" value={regionId} onChange={(e) => setRegionId(e.target.value)}>
          {regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
        </select>
        <div className={'banner' + (isLive ? ' live' : '')}>{region.integrity_banner}</div>
        <button className="btn" style={{ marginLeft: 'auto' }}
          onClick={() => setBriefing(true)}>12-hr briefing</button>
      </header>

      <div className="strip">
        {!isLive && stage && <>
          <span><span className="k">{region.gauges[gaugeMain].name.split('(')[0]}</span>
            <span className="v">{stage[gaugeMain]} ft ▲</span></span>
          <span><span className="k">Forecast @ {horizon === 0 ? 'Now' : `+${horizon}h`}</span>
            <span className="v">{viewStage?.[gaugeMain]} ft</span></span>
          <span><span className="k">Board</span>
            <span className="v">{actions.count} issues · {actions.urgent} urgent</span></span>
          {inject > 0 && <span style={{ color: 'var(--yellow)', fontWeight: 700 }}>
            ⚠ TEST INJECTION +{inject} ft</span>}
        </>}
        {isLive && <>
          <span><span className="k">Flooding now</span>
            <span className="v" style={{ color: 'var(--red)' }}>
              {actions.flooding} / {actions.count} reference points</span></span>
          {Object.entries(actions.observations || {}).map(([g, o]) => (
            <span key={g}><span className="k">{g} observed</span>
              <span className="v">{o.value} ft</span>
              <span className="k"> @ {o.ts} ({o.source})</span></span>
          ))}
        </>}
      </div>

      <nav className="tabs">
        {TABS.map((t) => (
          <button key={t} className={tab === t ? 'on' : ''}
            onClick={() => setTab(t)}>{t}</button>
        ))}
      </nav>

      {!isLive && (
        <Timeline region={region} timeline={timeline} now={now} horizon={horizon}
          setHorizon={setHorizon} playing={playing} setPlaying={setPlaying}
          inject={inject} setInject={setInject}
          reset={() => { setNow(0); setHorizon(0); setInject(0); setPlaying(false) }} />
      )}

      {tab === 'Overview' && (
        <div className="main">
          {isLive
            ? <LiveBoard data={actions} selected={selected} onSelect={setSelected} />
            : <ActionBoard data={actions} selected={selected} onSelect={setSelected} />}
          <div className="mapwrap">
            <MapView region={region} actions={actions} isLive={isLive}
              selected={selected} onSelect={setSelected} route={route} />
            {selected && (
              <EvidenceDrawer region={region} card={selected} isLive={isLive}
                onClose={() => setSelected(null)} />
            )}
          </div>
        </div>
      )}
      {tab === 'Routes' && (
        <RouteMode region={region} now={now} horizon={horizon} inject={inject}
          onRoute={setRoute} />
      )}
      {tab === 'Facilities' && (
        <Facilities region={region} now={now} horizon={horizon} inject={inject} />
      )}
      {tab === 'Sources' && <Sources region={region} />}

      {briefing && (
        <Briefing regionId={regionId} now={now} inject={inject}
          onClose={() => setBriefing(false)} />
      )}
    </div>
  )
}
