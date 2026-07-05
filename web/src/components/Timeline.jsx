import React from 'react'

export default function Timeline({ region, timeline, now, horizon, setHorizon,
  playing, setPlaying, inject, setInject, reset }) {
  const stops = timeline?.horizons || []
  const base = region.clock_base_minutes ?? 720
  const clock = (h) => {
    const t = base + Math.round(h * 60)
    return `${String(Math.floor((t / 60) % 24)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`
  }
  const g = Object.keys(region.gauges)[0]
  return (
    <div className="timeline">
      {stops.map((s) => (
        <button key={s.h} className={horizon === s.h ? 'on' : ''}
          onClick={() => setHorizon(s.h)}>
          {s.label}
          <span className="sub">{s.clock} · {s.stages[g]} ft</span>
        </button>
      ))}
      <span style={{ width: 14 }} />
      <button className={playing ? 'on' : ''} onClick={() => setPlaying(!playing)}>
        {playing ? '⏸ Pause' : '▶ Replay'}
      </button>
      <button className={inject > 0 ? 'warn on' : 'warn'}
        title="Test-data injection (+3 ft) — proves the board re-ranks on changing data"
        onClick={() => setInject(inject > 0 ? 0 : 3)}>
        {inject > 0 ? '⚠ Injection ON (+3 ft)' : 'Inject +3 ft test rise'}
      </button>
      <button onClick={reset}>Reset</button>
      <span className="clock">Replay clock <b>{clock(now)}</b> · viewing{' '}
        {horizon === 0 ? 'Now' : `+${horizon}h`}</span>
    </div>
  )
}
