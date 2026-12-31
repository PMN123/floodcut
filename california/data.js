/* Pure data adapters. All times are UTC milliseconds. Both browser modes use these checks. */
;(function (root) {
  'use strict'
  const HOUR = 3600000
  const gauges = [
    ['MWEC1', 'Mark West Creek', 'Mirabel Heights', 'Sonoma', '11466800'],
    ['MCNC1', 'Cosumnes River', 'McConnell', 'Sacramento', ''],
    ['GUEC1', 'Russian River', 'Guerneville', 'Sonoma', '11467002'],
    ['BTEC1', 'San Lorenzo River', 'Big Trees', 'Santa Cruz', '11160500'],
    ['SPRC1', 'Salinas River', 'Spreckels', 'Monterey', '11152500'],
    ['ASNC1', 'Arroyo Simi', 'Simi Valley', 'Ventura', ''],
  ].map(([id, river, place, county, usgs]) => ({ id, river, place, county, usgs }))
  const time = (value) =>
    typeof value === 'string' && /(?:Z|[+-]\d\d:\d\d)$/.test(value) ? Date.parse(value) : NaN
  const height = (value) => Number.isFinite(value) && value > -100 && value < 500
  // These six stations report gauge height in feet. Discard NWPS fill values such as -999.
  const fresh = (point, now) => !!point && point[0] <= now && now - point[0] <= 2 * HOUR
  function metadata(response, station, now) {
    if (
      response?.lid !== station.id ||
      response.state?.abbreviation !== 'CA' ||
      response.inService?.enabled !== true ||
      response.flood?.stageUnits !== 'ft'
    )
      return null
    const levels = response.flood.categories
    const flood = levels?.minor?.stage
    if (!height(flood) || flood <= 0) return null
    const reading = response.status?.observed
    const ts = time(reading?.validTime)
    const point =
      reading?.primaryUnit === 'ft' && height(reading.primary) && ts > now - 30 * 24 * HOUR && ts <= now
        ? [ts, reading.primary]
        : null
    return { id: station.id, flood, point }
  }

  function samples(series, start, end) {
    if (series?.primaryName !== 'Stage' || series.primaryUnits !== 'ft' || !Array.isArray(series.data))
      return []
    const byTime = new Map()
    for (const item of series.data) {
      const ts = time(item?.validTime)
      if (ts >= start && ts <= end && height(item?.primary)) byTime.set(ts, item.primary)
    }
    return [...byTime].sort((a, b) => a[0] - b[0])
  }

  // The station summary and the hydrograph can update in a different order.
  function series(response, stationData, now) {
    if (!stationData) return null
    const observed = samples(response?.observed, now - 25 * HOUR, now)
    const issued = time(response?.forecast?.issuedTime)
    const forecast =
      issued <= now && issued > now - 12 * HOUR ? samples(response.forecast, now + 1, now + 24 * HOUR) : []
    let point = stationData.point
    const last = observed.at(-1)
    if (last && (!point || last[0] >= point[0])) point = last
    else if (point && point[0] >= now - 25 * HOUR) observed.push(point)
    return { ...stationData, observed, forecast, point, issued: forecast.length ? issued : null }
  }

  function usgsReading(response, station, now) {
    if (!station.usgs || !Array.isArray(response?.features)) return null
    const points = []
    for (const item of response.features) {
      const p = item?.properties
      if (
        p?.monitoring_location_id !== 'USGS-' + station.usgs ||
        p.parameter_code !== '00065' ||
        p.unit_of_measure !== 'ft' ||
        !/^-?\d+(\.\d+)?$/.test(String(p.value))
      )
        continue
      const point = [time(p.time), Number(p.value)]
      if (fresh(point, now) && height(point[1])) points.push(point)
    }
    return points.sort((a, b) => b[0] - a[0])[0] || null
  }

  function alerts(response, now) {
    const stamp = time(response?.updated)
    if (
      !Array.isArray(response?.features) ||
      !Number.isFinite(stamp) ||
      stamp > now + 5 * 60000 ||
      stamp < now - HOUR
    )
      return null
    const active = new Map()
    for (const row of response.features) {
      const p = row?.properties
      if (
        !p ||
        p.status !== 'Actual' ||
        p.messageType === 'Cancel' ||
        !/\bflood(?:ing)?\b/i.test(p.event) ||
        !p.id ||
        typeof p.areaDesc !== 'string'
      )
        continue
      const expiry = time(p.expires)
      const end = time(p.ends)
      const until = Number.isFinite(end) ? Math.min(end, expiry) : expiry
      if (!(until > now) || time(p.effective) > now) continue
      const kind = /warning/i.test(p.event) ? 'Warning' : /watch/i.test(p.event) ? 'Watch' : 'Advisory'
      active.set(p.id, {
        kind,
        event: p.event,
        area: p.areaDesc,
        until,
        id: p.id,
        headline: typeof p.headline === 'string' ? p.headline : p.event,
        description: typeof p.description === 'string' ? p.description : '',
      })
    }
    return { rows: [...active.values()].sort((a, b) => a.until - b.until), stamp }
  }
  // Cite the first sample on the other side. Never interpolate a crossing or infer road status.
  function firstChange(point, level, forecast) {
    if (!point || !Number.isFinite(level)) return null
    const startedHigh = point[1] >= level
    return forecast.find(([ts, value]) => ts > point[0] && value >= level !== startedHigh) || null
  }
  function peak(points) {
    return points?.reduce((best, p) => (!best || p[1] > best[1] ? p : best), null) || null
  }
  const api = { HOUR, gauges, fresh, metadata, series, usgsReading, alerts, peak, firstChange }
  if (typeof module !== 'undefined' && module.exports) module.exports = api
  else root.FloodData = api
})(globalThis)
