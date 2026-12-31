import React from 'react'

export default function Timeline({ region, timeline, view, setView, playing, toggleReplay, reset }) {
  const { inject, now, horizon } = view
  const gauge = Object.keys(region.gauges)[0]
  const base = region.clock_base_minutes ?? 720
  return (
    <section className="timeline" aria-label="Modeled flood replay">
      <div className="gauge">
        <span className="eyebrow">Modeled river stage</span>
        <strong>{region.gauges[gauge].name.split(' at ')[0]}</strong>
      </div>
      <div className="horizons" role="group" aria-label="Forecast horizon">
        {timeline.horizons
          .filter((s) => now + s.h <= 24)
          .map((s) => {
            const tomorrow = base + (now + s.h) * 60 >= 24 * 60 && base + now * 60 < 24 * 60
            return (
              <button
                key={s.h}
                aria-pressed={horizon === s.h}
                onClick={() => setView((v) => (v.now + s.h <= 24 ? { ...v, horizon: s.h } : v))}
              >
                <b>{s.label}</b>
                <span className="clock">
                  {s.clock}
                  {tomorrow && <sup title="Next day">+1</sup>}
                </span>
                <span>{s.stages[gauge]} ft</span>
              </button>
            )
          })}
      </div>
      <div className="playback" role="group" aria-label="Replay controls">
        <button className="btn" aria-pressed={playing} onClick={toggleReplay}>
          <span aria-hidden="true">{playing ? 'Ⅱ' : '▶'}</span> {playing ? 'Pause' : 'Replay'}
        </button>
        <button
          className="btn inject"
          aria-pressed={inject > 0}
          title="Raise the modeled main river by 3 feet, with a smaller rise on the tributary."
          onClick={() => setView((v) => ({ ...v, inject: v.inject ? 0 : 3 }))}
        >
          {inject ? 'Test rise on (+3 ft)' : 'Test +3 ft rise'}
        </button>
        <button className="btn" onClick={reset}>
          Reset
        </button>
      </div>
    </section>
  )
}
