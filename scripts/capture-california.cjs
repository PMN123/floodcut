// Produce the small, read-only comparison fixture from saved public NOAA responses.
// Input folder: <lid>.json and <lid>_stageflow.json per station, lowercase as in the example.
// Usage: node scripts/capture-california.cjs ./responses 2026-12-31T19:36:40Z
'use strict'
const { readFileSync } = require('node:fs')
const { join } = require('node:path')
const assert = require('node:assert/strict')
const D = require('../california/data.js')

const [, , dir, captured] = process.argv
const at = Date.parse(captured)
assert.ok(dir && Number.isFinite(at) && captured.endsWith('Z'), 'Supply a folder and UTC capture time')
const load = (name) => JSON.parse(readFileSync(join(dir, name + '.json'), 'utf8'))
const stations = {}
for (const station of D.gauges) {
  const key = station.id.toLowerCase()
  const meta = D.metadata(load(key), station, at)
  const detail = D.series(load(key + '_stageflow'), meta, at)
  assert.ok(detail && D.fresh(detail.point, at) && detail.observed.length > 1, key)
  stations[station.id] = detail
}
console.log('// Archived NOAA NWPS gauge stages, in feet. No alerts or current conditions in this file.')
console.log('globalThis.FloodArchive = ' + JSON.stringify({ at, stations }))
