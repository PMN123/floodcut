'use strict'
const test = require('node:test')
const assert = require('node:assert/strict')
const D = require('../california/data.js')
require('../california/snapshot.js')
const { at, stations } = globalThis.FloodArchive
const station = D.gauges[0]
const iso = (hours) => new Date(at + hours * D.HOUR).toISOString()
const feed = {
  lid: station.id,
  state: { abbreviation: 'CA' },
  inService: { enabled: true },
  flood: { stageUnits: 'ft', categories: { minor: { stage: 55 } } },
  status: { observed: { primary: 53, primaryUnit: 'ft', validTime: iso(-1) } },
}

test('the archive includes six real stations and a saved forecast where available', () => {
  assert.equal(new Date(at).toISOString(), '2026-12-31T19:36:40.000Z')
  assert.deepEqual(
    D.gauges.map((s) => s.id),
    Object.keys(stations)
  )
  for (const r of Object.values(stations)) {
    assert.ok(D.fresh(r.point, at))
    assert.deepEqual(r.point, r.observed.at(-1))
    assert.ok(r.observed.every(([t]) => t <= at))
    assert.ok(r.forecast.every(([t]) => t > at && t <= at + 24 * D.HOUR))
  }
  assert.deepEqual(stations.MWEC1.point, [Date.parse('2026-12-31T18:45:00Z'), 57.7])
  assert.equal(stations.MWEC1.flood, 55)
  assert.equal(stations.MCNC1.point[1], 41.46)
  assert.equal(stations.MCNC1.flood, 41.2)
  assert.equal(D.peak(stations.ASNC1.forecast), null)
})
test('the displayed threshold crossing is a forecast sample, with no interpolation', () => {
  const r = stations.MWEC1
  const change = D.firstChange(r.point, r.flood, r.forecast)
  assert.deepEqual(change, [Date.parse('2027-01-01T13:00:00Z'), 54.94])
  assert.ok(r.forecast.includes(change))
  assert.deepEqual(
    D.firstChange([0, 2], 3, [
      [1, 2],
      [2, 3],
      [3, 4],
    ]),
    [2, 3]
  )
  assert.equal(
    D.firstChange([0, 3], 3, [
      [1, 4],
      [2, 3],
    ]),
    null
  )
  assert.equal(D.firstChange(null, 3, [[1, 4]]), null)
})
test('reject another site, an outage, a missing threshold and flow in place of stage', () => {
  assert.equal(D.metadata(feed, station, at).point[1], 53)
  for (const patch of [
    { lid: 'MCNC1' },
    { state: { abbreviation: 'HI' } },
    { inService: { enabled: false } },
    { flood: {} },
    { flood: { ...feed.flood, stageUnits: 'kcfs' } },
    { flood: { ...feed.flood, categories: { minor: { stage: -999 } } } },
  ]) {
    assert.equal(D.metadata({ ...feed, ...patch }, station, at), null)
  }
})
test('missing, ambiguous or future observations cannot imply current conditions', () => {
  for (const patch of [
    { primary: -9999 },
    { primary: null },
    { primary: '' },
    { primaryUnit: 'm' },
    { validTime: iso(1) },
    { validTime: '2026-12-31T19:00:00' },
  ]) {
    const data = { ...feed, status: { observed: { ...feed.status.observed, ...patch } } }
    assert.equal(D.metadata(data, station, at).point, null)
  }
  assert.ok(D.fresh([at - 2 * D.HOUR, 0], at))
  assert.equal(D.fresh([at - 2 * D.HOUR - 1, 0], at), false)
  assert.equal(D.fresh([at + 1, 0], at), false)
})
test('sort samples and choose the newer observation, independently of message arrival order', () => {
  const metadata = D.metadata(feed, station, at)
  const line = (primary, h) => ({ primary, validTime: iso(h) })
  const observed = {
    primaryUnits: 'ft',
    primaryName: 'Stage',
    data: [line(54, -0.25), line(100, 1), line(47, -3), line(-999, -0.1), line(53, -0.25), line(54, -0.25)],
  }
  const sample = D.series({ observed }, metadata, at)
  assert.deepEqual(sample.observed, [
    [at - 3 * D.HOUR, 47],
    [at - D.HOUR / 4, 54],
  ])
  assert.equal(sample.point[1], 54)
  assert.equal(D.series({ observed: { ...observed, data: [line(50, -3)] } }, metadata, at).point[1], 53)
})
test('forecast values have a separate 24-hour window and a 12-hour issue limit', () => {
  const data = [-1, 0, 1, 24, 25].map((h, i) => ({ validTime: iso(h), primary: i }))
  const forecast = { data, primaryUnits: 'ft', primaryName: 'Stage', issuedTime: iso(-1) }
  const read = (patch) =>
    D.series({ forecast: { ...forecast, ...patch } }, D.metadata(feed, station, at), at)
  assert.equal(D.peak(read({}).forecast)[1], 3)
  assert.equal(read({}).point[1], 53)
  for (const patch of [
    { issuedTime: iso(-13) },
    { issuedTime: iso(1) },
    { primaryName: 'Flow' },
    { primaryUnits: 'm' },
  ]) {
    assert.deepEqual(read(patch).forecast, [])
  }
})
test('USGS secondary reading requires exact matching site, parameter, units and time', () => {
  const base = {
    monitoring_location_id: 'USGS-11466800',
    parameter_code: '00065',
    unit_of_measure: 'ft',
    time: iso(-1),
    value: '57.70',
  }
  const check = (patch) => D.usgsReading({ features: [{ properties: { ...base, ...patch } }] }, station, at)
  assert.equal(check({})[1], 57.7)
  for (const p of [
    { monitoring_location_id: 'USGS-11467002' },
    { value: ' ' },
    { value: null },
    { parameter_code: '00060' },
    { time: iso(-4) },
    { unit_of_measure: 'in' },
  ])
    assert.equal(check(p), null)
})
test('warnings are distinct from watches, exclude expired, canceled and non-flood events', () => {
  const bulletin = {
    id: 'a',
    status: 'Actual',
    event: 'Flash Flood Warning',
    areaDesc: 'Test area',
    effective: iso(-1),
    expires: iso(2),
    ends: iso(1),
  }
  const features = [
    {},
    {},
    { id: 'b', event: 'Flood Watch' },
    { id: 'c', event: 'Wind Advisory' },
    { id: 'd', expires: iso(-1) },
    { id: 'e', status: 'Test' },
    { id: 'f', messageType: 'Cancel' },
    { id: 'g', ends: iso(-1) },
    { id: 'h', effective: iso(1) },
    { id: 'i', event: 'Coastal Flood Advisory' },
  ].map((patch) => ({ properties: { ...bulletin, ...patch } }))
  const result = D.alerts({ features, updated: iso(0) }, at)
  assert.deepEqual(
    result.rows.map((r) => r.kind),
    ['Warning', 'Watch', 'Advisory']
  )
  assert.equal(result.rows[0].until, at + D.HOUR)
  assert.equal(D.alerts({ features, updated: iso(-2) }, at), null)
  assert.equal(D.alerts(null, at), null)
  assert.deepEqual(D.alerts({ features: [], updated: iso(0) }, at).rows, [])
})
