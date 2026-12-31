/* FloodCut | California. Static client, direct reads from the three public providers. */
;(() => {
  'use strict'
  const D = window.FloodData
  const archive = window.FloodArchive
  const $ = (id) => document.getElementById(id)
  const el = (tag, text) => {
    const node = document.createElement(tag)
    if (text != null) node.textContent = text
    return node
  }
  const fmt = (options) => new Intl.DateTimeFormat('en-US', { timeZone: 'America/Los_Angeles', ...options })
  const dateTime = fmt({ month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
  const now = () => (replay ? archive.at : Date.now())
  const station = () => D.gauges.find((g) => g.id === selected)
  const feed = (id) => 'https://api.water.noaa.gov/nwps/v1/gauges/' + id
  const stationLink = (id) => 'https://water.noaa.gov/gauges/' + id.toLowerCase()
  const nws = 'https://api.weather.gov/alerts/active?area=CA'
  const usgs = (site) =>
    'https://api.waterdata.usgs.gov/ogcapi/v0/collections/latest-continuous/items?monitoring_location_id=USGS-' +
    site +
    '&parameter_code=00065&f=json'
  let replay = false,
    busy = false,
    epoch = 0
  let selected = 'MWEC1',
    updated = 0,
    lastAttempt = 0
  let readings = {},
    warnings = null,
    group = 'Warning',
    expand = false
  const controllers = new Set()
  const stationButtons = new Map()
  let redraw = null
  let alertLoading = false

  async function load(url) {
    const controller = new AbortController()
    controllers.add(controller)
    const timer = setTimeout(() => controller.abort(), 12000)
    try {
      const response = await fetch(url, {
        signal: controller.signal,
        credentials: 'omit',
        referrerPolicy: 'no-referrer',
      })
      if (!response.ok) return null
      return await response.json()
    } catch {
      return null
    } finally {
      clearTimeout(timer)
      controllers.delete(controller)
    }
  }

  for (const g of D.gauges) {
    const option = el('option', g.river)
    option.value = g.id
    $('choose').append(option)
    const button = el('button')
    const value = el('strong')
    const delta = el('small')
    button.append(el('b', g.river), value, el('small', g.place), delta)
    button.onclick = () => select(g.id)
    $('stations').append(button)
    stationButtons.set(g.id, { button, value, delta, option })
  }

  function distance(point, level) {
    const diff = point[1] - level
    return Math.abs(diff) < 0.005
      ? 'At flood stage'
      : Math.abs(diff).toFixed(2) + ' ft ' + (diff > 0 ? 'above' : 'below')
  }

  function list() {
    let current = 0
    for (const g of D.gauges) {
      const r = readings[g.id]
      const { button, value, delta, option } = stationButtons.get(g.id)
      const ok = D.fresh(r?.point, now())
      if (ok) current++
      button.setAttribute('aria-pressed', String(g.id === selected))
      value.textContent = ok ? r.point[1].toFixed(2) : '—'
      const condition = ok
        ? distance(r.point, r.flood)
        : r?.point
          ? 'Stale'
          : busy
            ? 'Checking'
            : 'Unavailable'
      button.title = r?.point ? 'Observed ' + dateTime.format(r.point[0]) + ' PT' : condition
      button.setAttribute(
        'aria-description',
        ok ? 'Height in feet relative to local flood stage. ' + button.title : condition
      )
      delta.className = 'relative' + (ok && r.point[1] >= r.flood ? ' above' : '')
      delta.textContent = condition
      option.textContent = g.river + ' · ' + (ok ? value.textContent + ' ft' : condition)
    }
    $('choose').value = selected
    $('latest').setAttribute('aria-pressed', String(!replay))
    $('replay').setAttribute('aria-pressed', String(replay))
    $('refresh').disabled = busy
    $('refresh').hidden = replay
    $('status').className = replay || (!busy && current < 6) ? 'note' : ''
    if (replay)
      $('status').textContent =
        'Historical replay · December 31, 2026 at 11:36 AM PST. All readings and forecasts below are archived.'
    else if (busy) $('status').textContent = 'Checking NOAA observations…'
    else if (!current) {
      const link = el('button', 'Open the Dec 31, 2026 replay')
      link.onclick = showArchive
      $('status').replaceChildren('No fresh readings available. ', link, '.')
    } else
      $('status').textContent =
        'Checked ' +
        dateTime.format(updated) +
        ' PT · ' +
        current +
        ' of 6 stations reporting within two hours. Gauge heights do not confirm road closures.'
  }

  function number(id, value) {
    $(id).replaceChildren(...(Number.isFinite(value) ? [value.toFixed(2), el('small', 'ft')] : ['—']))
  }
  function detail() {
    const g = station(),
      r = readings[selected],
      at = now()
    const current = D.fresh(r?.point, at)
    $('name').textContent = g.river
    $('place').textContent = g.place + ' · ' + g.county + ' County · ' + g.id
    $('noaa').href = stationLink(g.id)
    $('noaa').textContent = 'NOAA ↗'
    $('noaa').setAttribute('aria-label', g.river + ' gauge at NOAA')
    number('observed', current ? r.point[1] : null)
    $('at').textContent = current
      ? dateTime.format(r.point[0])
      : r?.point
        ? 'Stale · ' + dateTime.format(r.point[0])
        : busy
          ? 'Checking…'
          : 'Unavailable'
    number('threshold', r?.flood)
    $('delta').textContent = current ? distance(r.point, r.flood) : 'No comparison'
    $('delta').className = current && r.point[1] >= r.flood ? 'above' : ''
    const future = r?.issued && at - r.issued <= 12 * D.HOUR ? r.forecast.filter((p) => p[0] > at) : []
    const peak = D.peak(future)
    const change = current ? D.firstChange(r.point, r.flood, future) : null
    $('crossing').hidden = !change
    if (change) {
      const direction = change[1] < r.flood ? 'below' : 'at or above'
      $('crossing').replaceChildren(
        'The first forecast reading ' + direction + ' flood stage is ',
        el('b', change[1].toFixed(2) + ' ft'),
        ' at ' + dateTime.format(change[0]) + ' PT.'
      )
    }
    number('forecast', peak?.[1])
    $('peak').textContent = peak
      ? dateTime.format(peak[0])
      : busy || r?.loading
        ? 'Checking…'
        : 'No recent forecast'
    $('issued').textContent = peak ? 'Issued ' + dateTime.format(r.issued) + ' PT' : ''
    $('comparison').replaceChildren()
    if (g.usgs && !replay) {
      const link = el('a', 'USGS ' + g.usgs + ' ↗')
      link.href = 'https://waterdata.usgs.gov/monitoring-location/USGS-' + g.usgs + '/'
      const check = r?.check
      $('comparison').append(
        link,
        D.fresh(check, at)
          ? ' reported ' + check[1].toFixed(2) + ' ft at ' + dateTime.format(check[0]) + ' PT.'
          : ' · View the station record at USGS.'
      )
    } else if (replay)
      $('comparison').textContent =
        'From the saved NOAA hydrograph. Dashed values are forecasts made at the time.'
    else
      $('comparison').textContent =
        'NOAA National Water Prediction Service · Station heights are measured from a local reference.'
    const observed = (r?.observed || []).filter((p) => p[0] >= at - 24 * D.HOUR)
    redraw = () => plot(observed, future, r?.flood, at, !!r?.loading || (busy && !r), current)
    redraw()
  }
  function select(id) {
    selected = id
    list()
    detail()
    if (!replay) fetchSeries(id, epoch)
  }
  async function fetchSeries(id, token) {
    const row = readings[id]
    if (!row || row.loading || row.complete) return
    row.loading = true
    const g = D.gauges.find((s) => s.id === id)
    if (selected === id) detail()
    if (g.usgs) {
      load(usgs(g.usgs)).then((data) => {
        if (epoch !== token || !readings[id]) return
        readings[id].check = D.usgsReading(data, g, Date.now())
        if (id === selected) detail()
      })
    }
    const hydro = await load(feed(id) + '/stageflow')
    if (epoch !== token) return
    readings[id] = { ...D.series(hydro, row, Date.now()), loading: false, complete: !!hydro }
    list()
    if (id === selected) detail()
  }
  function reset() {
    epoch++
    for (const controller of controllers) controller.abort()
    readings = {}
    warnings = null
    expand = false
    busy = alertLoading = false
  }
  function showArchive() {
    reset()
    replay = true
    readings = archive.stations
    list()
    detail()
    drawAlerts()
  }
  async function refresh() {
    reset()
    const token = epoch
    replay = false
    busy = alertLoading = true
    lastAttempt = Date.now()
    list()
    detail()
    drawAlerts()
    load(nws).then((obj) => {
      if (epoch !== token) return
      warnings = D.alerts(obj, Date.now())
      alertLoading = false
      group = warnings?.rows.find((a) => a.kind === 'Warning')?.kind || warnings?.rows[0]?.kind || 'Warning'
      drawAlerts()
    })
    await Promise.all(
      D.gauges.map(async (g) => {
        const obj = await load(feed(g.id))
        if (epoch !== token) return
        readings[g.id] = D.metadata(obj, g, Date.now())
        if (selected === g.id) fetchSeries(g.id, token)
        list()
      })
    )
    if (token !== epoch) return
    updated = Date.now()
    busy = false
    list()
    detail()
  }

  function drawAlerts() {
    const visibleAlerts = [...$('alert-list').querySelectorAll('details[open]')].map((n) => n.dataset.id)
    $('alert-list').replaceChildren()
    $('filters').replaceChildren()
    $('more').hidden = true
    const info = $('alert-note')
    if (replay) {
      info.textContent = 'The replay contains gauge history only. Use the NWS for current warnings.'
      return
    }
    if (alertLoading) {
      info.textContent = 'Checking NWS bulletins…'
      return
    }
    if (!warnings || Date.now() - warnings.stamp > D.HOUR) {
      info.textContent = 'Current alert status unavailable. Check the National Weather Service directly.'
      return
    }
    const active = warnings.rows.filter((a) => a.until > Date.now())
    if (!active.length) {
      info.textContent =
        'The NWS feed returned no active California flood bulletins at ' +
        dateTime.format(warnings.stamp) +
        ' PT.'
      return
    }
    if (!active.some((a) => a.kind === group)) group = active[0].kind
    info.textContent =
      'Statewide bulletins as of ' +
      dateTime.format(warnings.stamp) +
      ' PT. Each covers its own area. Times show when this bulletin expires.'
    for (const type of ['Warning', 'Watch', 'Advisory']) {
      const count = active.filter((a) => a.kind === type).length
      const b = el(
        'button',
        { Warning: 'Warnings', Watch: 'Watches', Advisory: 'Advisories' }[type] + ' ' + count
      )
      b.setAttribute('aria-pressed', String(type === group))
      b.disabled = !count
      b.onclick = () => {
        group = type
        expand = false
        drawAlerts()
        $('filters').querySelector('[aria-pressed=true]').focus()
      }
      $('filters').append(b)
    }
    const rows = active.filter((a) => a.kind === group)
    for (const row of rows.slice(0, expand ? rows.length : 5)) {
      const li = el('li')
      const details = el('details')
      details.dataset.id = row.id
      details.open = visibleAlerts.includes(row.id)
      const summary = el('summary')
      const title = el('b', row.event)
      if (row.kind === 'Warning') title.className = 'above'
      const time = el('time', dateTime.format(row.until) + ' PT')
      time.dateTime = new Date(row.until).toISOString()
      summary.append(title, el('span', row.area), time)
      const source = el('a', 'NWS source data ↗')
      source.href = 'https://api.weather.gov/alerts/' + encodeURIComponent(row.id).replaceAll('%3A', ':')
      details.append(summary, el('b', row.headline), el('p', row.description), source)
      li.append(details)
      $('alert-list').append(li)
    }
    $('more').hidden = rows.length <= 5
    $('more').textContent = expand ? 'Show fewer' : 'Show all ' + rows.length
    $('more').onclick = () => {
      expand = !expand
      drawAlerts()
    }
  }

  function plot(observed, forecast, level, at, loading, fresh) {
    const chart = $('chart'),
      tooltip = $('tooltip')
    const W = Math.round(chart.clientWidth),
      H = Math.round(chart.clientHeight)
    chart.setAttribute('viewBox', [0, 0, W, H].join(' '))
    chart.replaceChildren()
    chart.removeAttribute('tabindex')
    chart.onkeydown = chart.onpointermove = chart.onpointerdown = chart.onfocus = null
    tooltip.hidden = true
    function draw(tag, attrs, content, parent = chart) {
      const n = document.createElementNS(chart.namespaceURI, tag)
      for (const [key, value] of Object.entries(attrs)) n.setAttribute(key, value)
      if (content !== undefined) n.textContent = content
      parent.append(n)
      return n
    }
    const from = at - 24 * D.HOUR
    const history = observed.filter((p) => p[0] >= from && p[0] <= at)
    const points = history.concat(forecast)
    if (points.length < 2 || !W) {
      const message = loading ? 'Loading the hydrograph…' : 'No recent series available.'
      chart.setAttribute('aria-label', message)
      draw('text', { x: W / 2, y: H / 2, 'text-anchor': 'middle' }, message)
      $('guide').textContent = 'Check the station at NOAA for more details.'
      return
    }
    const left = 39,
      right = W - 10,
      top = 24,
      bottom = H - 31
    const values = points.map((p) => p[1]).concat(level)
    const low = Math.min(...values),
      high = Math.max(...values)
    const range = Math.max(0.8, high - low)
    const scale = [0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200].find((n) => n >= range / 4) || 200
    const min = low - range * 0.15,
      max = high + range * 0.15
    const x = (t) => left + ((right - left) * (t - from)) / (48 * D.HOUR)
    const y = (n) => bottom - ((bottom - top) * (n - min)) / (max - min)
    const coords = (p) => x(p[0]).toFixed(1) + ',' + y(p[1]).toFixed(1)
    const axis = '#cad6cf'
    for (let n = Math.ceil(min / scale) * scale; n <= max; n += scale) {
      draw('line', { x1: left, x2: right, y1: y(n), y2: y(n), stroke: axis, 'stroke-width': 0.7 })
      draw('text', { x: left - 8, y: y(n) + 4, 'text-anchor': 'end' }, String(+n.toFixed(1)))
    }
    const end = forecast.length ? 'NOAA forecast' : 'No forecast'
    chart.setAttribute(
      'aria-label',
      'Gauge height in feet. ' +
        history.length +
        ' observations in the past 24 hours. ' +
        end +
        '. Minor flood stage at ' +
        level +
        ' feet. Use the arrow keys to inspect each sample.'
    )
    chart.setAttribute('tabindex', '0')
    const ticks = W < 455 ? [-24, 0, 24] : [-24, -12, 0, 12, 24]
    for (const t of ticks) {
      const pos = x(at + t * D.HOUR)
      const label = t === 0 ? (replay ? 'Replay' : 'Now') : (t < 0 ? '−' : '+') + Math.abs(t) + 'h'
      draw(
        'text',
        { x: pos, y: H - 9, 'text-anchor': t === -24 ? 'start' : t === 24 ? 'end' : 'middle' },
        label
      )
    }
    draw('line', {
      x1: x(at),
      x2: x(at),
      y1: top - 2,
      y2: bottom + 4,
      stroke: '#718683',
      'stroke-dasharray': '2 3',
    })
    draw('line', { x1: left, x2: right, y1: bottom, y2: bottom, stroke: axis })
    const defs = draw('defs', {})
    const wash = draw('linearGradient', { id: 'river', x1: 0, y1: 0, x2: 0, y2: 1 }, undefined, defs)
    draw('stop', { offset: 0, 'stop-color': '#30a987', 'stop-opacity': 0.24 }, undefined, wash)
    draw('stop', { offset: 1, 'stop-color': '#30a987', 'stop-opacity': 0.02 }, undefined, wash)
    function lines(data, projected) {
      const paths = []
      for (const p of data) {
        let line = paths.at(-1)
        if (!line || p[0] - line.at(-1)[0] > D.HOUR * (projected ? 6 : 2)) {
          line = []
          paths.push(line)
        }
        line.push(p)
      }
      const color = projected ? '#5d688b' : fresh ? '#00695e' : '#687978'
      for (const path of paths) {
        if (path.length === 1) {
          draw('circle', { cx: x(path[0][0]), cy: y(path[0][1]), r: 3, fill: color })
          continue
        }
        const d = 'M' + path.map(coords).join(' L')
        if (!projected)
          draw('path', { d: d + ' V' + bottom + ' H' + x(path[0][0]) + ' Z', fill: 'url(#river)' })
        draw('path', {
          d,
          stroke: color,
          fill: 'none',
          'stroke-width': projected ? 2.4 : 3,
          'stroke-linecap': 'round',
          'stroke-linejoin': 'round',
          'stroke-dasharray': projected ? '6 6' : 'none',
        })
      }
    }
    lines(history, false)
    lines(forecast, true)
    const ry = y(level)
    draw('line', {
      x1: left,
      x2: right,
      y1: ry,
      y2: ry,
      stroke: '#b34a25',
      'stroke-width': 1.5,
      'stroke-dasharray': '4 4',
    })
    const caption = 'Flood stage ' + level.toFixed(2)
    const tw = caption.length * 6.9 + 9
    const ty = ry < 24 ? ry + 16 : ry - 7
    draw('rect', {
      x: right - tw,
      y: ty - 12,
      width: tw,
      height: 17,
      rx: 2,
      fill: '#fafbf7',
      'fill-opacity': 0.97,
    })
    draw('text', { x: right - 4, y: ty, class: 'level', 'text-anchor': 'end' }, caption)
    if (history.length) {
      const last = history.at(-1)
      draw('circle', {
        cx: x(last[0]),
        cy: y(last[1]),
        r: 5,
        fill: fresh ? '#00695e' : '#687978',
        stroke: 'white',
        'stroke-width': 2,
      })
    }
    if (!forecast.length)
      draw(
        'text',
        { x: x(at + 12 * D.HOUR), y: ry > H * 0.47 ? H * 0.28 : H * 0.66, 'text-anchor': 'middle' },
        'No forecast'
      )
    $('guide').textContent = fresh
      ? 'Tap the graph or use arrow keys to inspect a reading.'
      : 'Older observations · No current comparison.'
    const marker = draw('g', { visibility: 'hidden' })
    draw(
      'line',
      { x1: 0, x2: 0, y1: top, y2: bottom, stroke: '#2a4a41', 'stroke-width': 1 },
      undefined,
      marker
    )
    const dot = draw(
      'circle',
      { r: 4.5, fill: '#102f2d', stroke: 'white', 'stroke-width': 2 },
      undefined,
      marker
    )
    let cursor = Math.max(0, history.length - 1)
    const inspect = (i) => {
      cursor = Math.min(Math.max(i, 0), points.length - 1)
      const [time, value] = points[cursor]
      const cx = x(time)
      marker.setAttribute('visibility', 'visible')
      marker.setAttribute('transform', 'translate(' + cx + ' 0)')
      dot.setAttribute('cy', y(value))
      tooltip.textContent =
        (cursor < history.length ? 'Observed' : 'Forecast') +
        ' · ' +
        dateTime.format(time) +
        ' · ' +
        value.toFixed(2) +
        ' ft'
      tooltip.hidden = false
      tooltip.style.left =
        Math.max(0, Math.min(cx - tooltip.offsetWidth / 2, W - tooltip.offsetWidth)) + 'px'
    }
    function move(e) {
      const cx = e.clientX - chart.getBoundingClientRect().left
      let i = 0
      for (let j = 1; j < points.length; j++)
        if (Math.abs(cx - x(points[j][0])) < Math.abs(cx - x(points[i][0]))) i = j
      inspect(i)
    }
    chart.onpointermove = chart.onpointerdown = move
    chart.onfocus = () => inspect(cursor)
    chart.onpointerleave = chart.onblur = () => {
      marker.setAttribute('visibility', 'hidden')
      tooltip.hidden = true
    }
    chart.onkeydown = (e) => {
      const jump = { ArrowLeft: cursor - 1, ArrowRight: cursor + 1, Home: 0, End: points.length - 1 }
      if (Object.hasOwn(jump, e.key)) {
        e.preventDefault()
        inspect(jump[e.key])
      }
      if (e.key === 'Escape') chart.onblur()
    }
  }

  $('choose').onchange = (e) => select(e.target.value)
  $('refresh').onclick = refresh
  $('latest').onclick = () => {
    if (replay) refresh()
  }
  $('replay').onclick = () => {
    if (!replay) showArchive()
  }
  new ResizeObserver(() => redraw?.()).observe($('plot'))
  function checkAge() {
    if (document.hidden || replay || busy) return
    if (Date.now() - lastAttempt >= 15 * 60000) {
      refresh()
      return
    }
    list()
    if (document.activeElement !== $('chart')) detail()
    if (
      warnings &&
      (warnings.rows.some((a) => a.until <= Date.now()) || Date.now() - warnings.stamp > D.HOUR)
    )
      drawAlerts()
  }
  document.addEventListener('visibilitychange', checkAge)
  setInterval(checkAge, 60000)
  if (location.hash === '#replay') showArchive()
  else refresh()
})()
