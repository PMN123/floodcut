// The UI can play the first 12 hours. The model covers 24 hours from its start,
// not 24 hours from each frame, so a moving clock shortens the available lookahead.
export const REPLAY_END = 12
export const RECORDING = '2026-07-14'
export const START = { now: 0, horizon: 0, inject: 0 }

export function advance(view) {
  const now = Math.min(REPLAY_END, view.now + 0.25)
  return { ...view, now, horizon: now + view.horizon <= 24 ? view.horizon : 0 }
}

export function duration(hours) {
  if (!Number.isFinite(hours)) return 'Unavailable'
  const total = Math.round(hours * 60)
  if (total < 0) return 'Passed'
  if (total === 0) return 'Now'
  const h = Math.floor(total / 60),
    m = total % 60
  return '+' + [h && h + 'h', m && m + 'm'].filter(Boolean).join(' ')
}

export function utc(stamp) {
  if (!stamp || !Number.isFinite(Date.parse(stamp))) return 'Time unknown'
  return new Date(stamp).toISOString().slice(0, 16).replace('T', ' ') + ' UTC'
}

export const OBS_STATUS = {
  flooding: 'At or above threshold',
  near: 'Near threshold',
  open: 'Below threshold',
  unknown: 'Status unknown',
}

export function observationSummary(board) {
  const known = board.cards.filter((c) => c.status !== 'unknown').length
  if (!known) return 'No recent reading'
  return (
    board.flooding +
    ' of ' +
    known +
    ' at or above threshold' +
    (known < board.count ? ' · ' + (board.count - known) + ' unknown' : '')
  )
}

// The server returns the edges used by Dijkstra, in travel order. For a two-way
// road the stored geometry can still point the other way.
export function routeGeometry(region, route) {
  if (!route?.edges?.length) return null
  const coords = []
  for (const [index, edge] of route.edges.entries()) {
    const a = region.nodes[edge.a],
      b = region.nodes[edge.b]
    const points = edge.geometry || [
      [a.lon, a.lat],
      [b.lon, b.lat],
    ]
    const line = edge.a === route.path[index] ? points : [...points].reverse()
    coords.push(...(index ? line.slice(1) : line))
  }
  return coords
}
