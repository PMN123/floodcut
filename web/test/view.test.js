import assert from 'node:assert/strict'
import test from 'node:test'
import { advance, duration, observationSummary, routeGeometry, START, utc } from '../src/view.js'
import { api } from '../src/api.js'

test('replay never asks for a forecast outside the 24-hour model', () => {
  for (const horizon of [0, 3, 6, 12, 24]) {
    let frame = { ...START, horizon, inject: 3 }
    for (let tick = 1; tick <= 49; tick++) {
      frame = advance(frame)
      assert.equal(frame.now, Math.min(12, tick / 4))
      assert.equal(frame.inject, 3)
      assert.equal(frame.horizon, horizon === 24 ? 0 : horizon)
      assert.ok(frame.horizon + frame.now <= 24)
    }
  }
})

test('time labels distinguish past events and carry rounded minutes into hours', () => {
  assert.equal(duration(1.999), '+2h')
  assert.equal(duration(7.05), '+7h 3m')
  assert.equal(duration(0.25), '+15m')
  assert.equal(duration(0), 'Now')
  assert.equal(duration(-0.25), 'Passed')
  assert.equal(duration(null), 'Unavailable')
  assert.equal(utc('2026-07-14T15:25:00-04:00'), '2026-07-14 19:25 UTC')
  assert.equal(utc(null), 'Time unknown')
})

test('unobserved and stale impacts are never counted as below threshold', () => {
  const summary = (...states) =>
    observationSummary({
      cards: states.map((status) => ({ status })),
      count: states.length,
      flooding: states.filter((s) => s === 'flooding').length,
    })
  assert.equal(summary('unknown', 'unknown'), 'No recent reading')
  assert.equal(summary('open', 'unknown'), '0 of 1 at or above threshold · 1 unknown')
  assert.equal(summary('flooding', 'near', 'open'), '1 of 3 at or above threshold')
})

test('the line uses the exact parallel edge chosen by the backend, in travel order', () => {
  const nodes = { A: { lon: 1, lat: 1 }, B: { lon: 2, lat: 2 }, C: { lon: 3, lat: 3 } }
  const via = [
    [2, 2],
    [1.5, 1.6],
    [1, 1],
  ]
  const region = { nodes, edges: [{ a: 'A', b: 'B' }] }
  const edges = [
    { a: 'B', b: 'A', geometry: via },
    { a: 'B', b: 'C' },
  ]
  assert.deepEqual(routeGeometry(region, { path: ['A', 'B', 'C'], edges }), [
    [1, 1],
    [1.5, 1.6],
    [2, 2],
    [3, 3],
  ])
  assert.deepEqual(via[0], [2, 2])
  assert.equal(routeGeometry(region, { path: [], edges: [] }), null)
})

test('recordings and the latest reading have distinct request URLs', async (t) => {
  const calls = []
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push(new URL(url).search)
    options.signal.throwIfAborted()
    return Response.json({})
  })
  await api.live('monroe_in', '2026-07-14')
  await api.live('monroe_in', '')
  await assert.rejects(api.live('monroe_in', '', AbortSignal.abort()), { name: 'AbortError' })
  assert.deepEqual(calls, ['?snapshot=2026-07-14', '', ''])
})
