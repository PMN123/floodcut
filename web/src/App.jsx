import React, { useEffect, useState } from 'react'
import { api } from './api.js'
import { advance, observationSummary, RECORDING, REPLAY_END, START, utc } from './view.js'
import Timeline from './components/Timeline.jsx'
import ActionBoard from './components/ActionBoard.jsx'
import LiveBoard from './components/LiveBoard.jsx'
import MapView from './components/MapView.jsx'
import EvidenceDrawer from './components/EvidenceDrawer.jsx'
import RouteMode, { RouteSummary, useRoute } from './components/RouteMode.jsx'
import Facilities from './components/Facilities.jsx'
import Sources from './components/Sources.jsx'
import Briefing from './components/Briefing.jsx'

const REGION_LABELS = { erwin_tn: 'Erwin, TN', monroe_in: 'Monroe Lake, IN' }

function LoadError({ message, retry }) {
  return (
    <section className="err" role="alert">
      <h2>Data unavailable</h2>
      <p>{message}</p>
      <p>Check that the local FloodCut API is running, then try again.</p>
      <button className="btn" onClick={retry}>
        Retry connection
      </button>
      {__CALIFORNIA__ && (
        <p>
          <a href="/california/">California gauges</a>
        </p>
      )}
    </section>
  )
}

export default function App() {
  const [regions, setRegions] = useState([])
  const [regionId, setRegionId] = useState('erwin_tn')
  const [region, setRegion] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    Promise.all([api.regions(signal), api.region(regionId, signal)])
      .then(([list, value]) => {
        if (!signal.aborted) {
          setRegions(list)
          setRegion(value)
        }
      })
      .catch((e) => {
        if (!signal.aborted) setError(e.message)
      })
    return () => controller.abort()
  }, [regionId])

  if (error) return <LoadError message={error} retry={() => window.location.reload()} />
  if (region?.id !== regionId)
    return (
      <p role="status" className="loading">
        Loading FloodCut…
      </p>
    )

  return <Workspace key={regionId} region={region} regions={regions} changeRegion={setRegionId} />
}

// Publish a replay frame as one unit. A delayed or failed request must never
// place old cards under a new clock, test increment, or observation date.
function useBoard(region, view, snapshot, refresh) {
  const [frame, setFrame] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    const request =
      region.mode === 'live'
        ? Promise.all([api.live(region.id, snapshot, signal)])
        : Promise.all([
            api.actions(region.id, view, signal),
            api.timeline(region.id, { now: view.now, inject: view.inject }, signal),
          ])
    setError(null)
    request
      .then(([board, timeline]) => {
        if (signal.aborted) return
        if ((board.snapshot ?? '') !== snapshot)
          throw new Error('The observation date did not match the request.')
        setFrame({ view, board, snapshot, timeline })
      })
      .catch((e) => {
        if (!signal.aborted) setError(e.message)
      })
    return () => controller.abort()
  }, [region, view, snapshot, refresh])
  return { frame: frame?.snapshot === snapshot ? frame : null, error }
}

function Workspace({ region, regions, changeRegion }) {
  const gauges = region.mode === 'live'
  const [snapshot, setSnapshot] = useState(region.id === 'monroe_in' ? RECORDING : '')
  const [tab, setTab] = useState('Overview')
  const [view, setView] = useState(START)
  const [playing, setPlaying] = useState(false)
  const [briefing, setBriefing] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const { frame, error } = useBoard(region, view, snapshot, refresh)
  const tabs = gauges ? ['Overview', 'Sources'] : ['Overview', 'Routes', 'Facilities', 'Sources']
  const label = !gauges ? 'Modeled replay' : snapshot ? 'Recorded data' : 'Latest stored data'
  const retry = () => setRefresh((n) => n + 1)

  // The poll reads the local store. Only a separately run ingestion worker
  // can bring in a newer value. A dated recording never polls.
  useEffect(() => {
    if (!gauges || snapshot) return
    const timer = setInterval(() => setRefresh((n) => n + 1), 60_000)
    return () => clearInterval(timer)
  }, [gauges, snapshot])

  useEffect(() => {
    if (!playing || view !== frame?.view) return
    if (view.now >= REPLAY_END) {
      setPlaying(false)
      return
    }
    const timer = setTimeout(() => setView(advance), 600)
    return () => clearTimeout(timer)
  }, [playing, view, frame])

  function toggleReplay() {
    if (view.now >= REPLAY_END) setView({ ...START, inject: view.inject })
    setPlaying(!playing)
  }

  return (
    <div className="app">
      <header className="hdr">
        <a
          className="brand"
          href="#"
          onClick={(e) => {
            e.preventDefault()
            setTab('Overview')
          }}
          aria-label="FloodCut overview"
        >
          <svg viewBox="0 0 32 32" aria-hidden="true">
            <path d="M5 22c5-8 8-15 11-17 3 3 8 12 11 17" />
            <path d="M5 24c4-4 7 4 11 0s7 4 11 0" />
          </svg>
          FloodCut
        </a>
        <div className="region-picker">
          <select
            className="sel"
            aria-label="Region"
            value={region.id}
            onChange={(e) => changeRegion(e.target.value)}
          >
            {regions.map((r) => (
              <option key={r.id} value={r.id}>
                {REGION_LABELS[r.id] || r.name}
              </option>
            ))}
          </select>
        </div>
        <nav className="tabs" aria-label="Workspace">
          {tabs.map((t) => (
            <button key={t} aria-current={tab === t ? 'page' : undefined} onClick={() => setTab(t)}>
              {t}
            </button>
          ))}
          {__CALIFORNIA__ && (
            <a href="/california/" aria-label="California gauges">
              California<span className="gauge-label"> gauges</span> <span aria-hidden="true">↗</span>
            </a>
          )}
        </nav>
        <div className="header-actions">
          <details className="integrity" key={label}>
            <summary>
              {label} <span aria-hidden="true">ⓘ</span>
            </summary>
            <div className="integrity-content">{frame?.board.integrity || label}</div>
          </details>
          {gauges ? (
            <div className="seg" role="group" aria-label="Data period">
              {region.id === 'monroe_in' && (
                <button aria-pressed={!!snapshot} onClick={() => setSnapshot(RECORDING)}>
                  14 Jul 2026
                </button>
              )}
              <button aria-pressed={!snapshot} onClick={() => setSnapshot('')}>
                Latest
              </button>
            </div>
          ) : (
            <button
              className="btn"
              disabled={!frame || !!error}
              onClick={() => {
                setPlaying(false)
                setBriefing(true)
              }}
            >
              Export briefing
            </button>
          )}
        </div>
      </header>
      {error ? (
        <LoadError message={error} retry={retry} />
      ) : !frame ? (
        <p className="loading" role="status">
          Loading {label.toLowerCase()}…
        </p>
      ) : (
        <>
          {gauges ? (
            <ObservationBar data={frame.board} refresh={retry} />
          ) : (
            <Timeline
              region={region}
              timeline={frame.timeline}
              view={frame.view}
              setView={setView}
              playing={playing}
              toggleReplay={toggleReplay}
              reset={() => {
                setPlaying(false)
                setView(START)
              }}
            />
          )}
          {(tab === 'Overview' || tab === 'Routes') && (
            <MapWorkspace
              key={tab}
              region={region}
              frame={frame}
              gauges={gauges}
              showRoutes={tab === 'Routes'}
              compare={() => setTab('Routes')}
              pause={() => setPlaying(false)}
            />
          )}
          {tab === 'Facilities' && <Facilities region={region} {...frame.view} />}
          {tab === 'Sources' && <Sources region={region} recorded={!!snapshot} />}
          {briefing && (
            <Briefing
              regionId={region.id}
              now={frame.view.now}
              inject={frame.view.inject}
              onClose={() => setBriefing(false)}
            />
          )}
        </>
      )}
    </div>
  )
}

function ObservationBar({ data, refresh }) {
  const recorded = data.mode === 'recorded'
  return (
    <section className="strip" aria-label="Gauge comparison">
      <strong>{recorded ? 'Historical observation' : 'Latest stored observation'}</strong>
      {Object.entries(data.observations)
        .filter(([, o]) => Number.isFinite(o?.value))
        .map(([id, o]) => (
          <span key={id}>
            {o.value} ft · {utc(o.ts)}
          </span>
        ))}
      <span>{observationSummary(data)}</span>
      {recorded ? (
        <span>Retrieved {utc(data.snapshot_retrieved)}</span>
      ) : (
        <button className="btn" onClick={refresh}>
          Reload local data
        </button>
      )}
    </section>
  )
}

function MapWorkspace({ region, frame, gauges, showRoutes, compare, pause }) {
  const { board, timeline, view } = frame
  const [selectedId, setSelectedId] = useState(null)
  const selected = board.cards.find((c) => c.id === selectedId)
  const select = (id) => {
    pause()
    setSelectedId(id)
  }
  const route = useRoute(region, view)
  const clock = timeline?.horizons.find((s) => s.h === view.horizon)?.clock
  const Board = gauges ? LiveBoard : ActionBoard
  return (
    <main className="main">
      <aside className="board" aria-label={showRoutes ? 'Route comparison' : 'Impacts'}>
        {showRoutes ? (
          <RouteMode region={region} clock={clock} route={route} />
        ) : (
          <Board data={board} onSelect={select} clock={clock} />
        )}
      </aside>
      <div className="mapwrap">
        <MapView
          region={region}
          actions={board}
          isLive={gauges}
          selected={selected}
          onSelect={select}
          route={showRoutes ? route.line : null}
        />
        {!gauges && (
          <RouteSummary route={route} region={region} compare={showRoutes ? null : compare} clock={clock} />
        )}
      </div>
      {selected && (
        <EvidenceDrawer
          region={region}
          card={selected}
          isLive={gauges}
          recorded={!!frame.snapshot}
          onClose={() => setSelectedId(null)}
        />
      )}
    </main>
  )
}
