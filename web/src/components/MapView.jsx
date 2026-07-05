import React, { useEffect, useRef, useState } from 'react'
import maplibregl from 'maplibre-gl'
import { SEV_COLOR } from '../api.js'

// Offline-first: dark canvas + GeoJSON layers + DOM markers (no remote tiles,
// no glyph server — deterministic for filming). Optional OSM raster toggle.
const BASE_STYLE = {
  version: 8,
  sources: {},
  layers: [{ id: 'bg', type: 'background', paint: { 'background-color': '#0b0f14' } }],
}

const FAC_STYLE = {
  hospital: { txt: 'H', bg: '#7f1d1d', bd: '#fecaca' },
  hosp2: { txt: 'H', bg: '#243044', bd: '#7e93b3' },
  nursing: { txt: 'N', bg: '#134e4a', bd: '#5eead4' },
  ems: { txt: '★', bg: '#1e3a8a', bd: '#93c5fd' },
  shelter: { txt: '⌂', bg: '#14532d', bd: '#86efac' },
  water: { txt: '◈', bg: '#0c4a6e', bd: '#7dd3fc' },
  community: { txt: '⌂', bg: '#3b1d09', bd: '#fed7aa' },
  bridge: { txt: '=', bg: '#1f2937', bd: '#64748b' },
  jct: null,
}

function edgeFeature(region, e) {
  const a = region.nodes[e.a], b = region.nodes[e.b]
  const coords = e.geometry || [[a.lon, a.lat], [b.lon, b.lat]]
  return { type: 'Feature', properties: { name: e.name, rp: e.rp || '' },
    geometry: { type: 'LineString', coordinates: coords } }
}

export default function MapView({ region, actions, isLive, selected, onSelect, route }) {
  const el = useRef(null)
  const map = useRef(null)
  const markers = useRef([])
  const [osm, setOsm] = useState(false)
  const [ready, setReady] = useState(false)

  // init once per region
  useEffect(() => {
    const m = new maplibregl.Map({
      container: el.current, style: BASE_STYLE, attributionControl: false,
    })
    m.addControl(new maplibregl.AttributionControl({
      customAttribution: 'Data: USGS, NOAA/NWS · Geometry: ' +
        (region.geometry_status?.startsWith('real') ? '© OpenStreetMap (ODbL)' : 'modeled'),
    }))
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }))
    map.current = m
    m.on('load', () => {
      m.addSource('river', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } })
      m.addLayer({ id: 'river', type: 'line', source: 'river',
        paint: { 'line-color': '#1d4ed8', 'line-width': 7, 'line-opacity': 0.55,
                 'line-blur': 2 } })
      m.addSource('edges', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } })
      m.addLayer({ id: 'edges', type: 'line', source: 'edges',
        paint: { 'line-color': ['get', 'color'], 'line-width': 3.2 } })
      m.addSource('route', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } })
      m.addLayer({ id: 'route', type: 'line', source: 'route',
        paint: { 'line-color': '#7dd3fc', 'line-width': 5, 'line-dasharray': [1.4, 1.1] } })
      setReady(true)
    })
    // fit region
    const pts = [
      ...Object.values(region.nodes).map((n) => [n.lon, n.lat]),
      ...Object.values(region.impacts).filter((i) => i.lon).map((i) => [i.lon, i.lat]),
    ]
    if (pts.length) {
      const lons = pts.map((p) => p[0]), lats = pts.map((p) => p[1])
      m.fitBounds([[Math.min(...lons), Math.min(...lats)],
                   [Math.max(...lons), Math.max(...lats)]], { padding: 60, duration: 0 })
    }
    return () => { setReady(false); m.remove() }
  }, [region.id])

  // optional OSM raster basemap (needs network; off by default for determinism)
  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    if (osm && !m.getSource('osm')) {
      m.addSource('osm', { type: 'raster',
        tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
        tileSize: 256, attribution: '© OpenStreetMap contributors' })
      m.addLayer({ id: 'osm', type: 'raster', source: 'osm',
        paint: { 'raster-opacity': 0.42, 'raster-saturation': -0.7 } }, 'river')
    } else if (!osm && m.getSource('osm')) {
      m.removeLayer('osm'); m.removeSource('osm')
    }
  }, [osm, ready])

  // data + status refresh
  useEffect(() => {
    const m = map.current
    if (!m || !ready || !actions) return

    // river
    if (region.river_path?.length) {
      m.getSource('river').setData({ type: 'Feature',
        geometry: { type: 'LineString', coordinates: region.river_path } })
    }
    // edges colored by their gating impact point's severity
    const sevByRp = {}
    for (const c of actions.cards || []) sevByRp[c.id] = c.sev || c.status
    const feats = (region.edges || []).map((e) => {
      const f = edgeFeature(region, e)
      const sev = e.rp ? sevByRp[e.rp] : null
      f.properties.color = sev ? (SEV_COLOR[sev] || '#334155')
        : (e.rp ? '#334155' : '#33415588')
      return f
    })
    m.getSource('edges').setData({ type: 'FeatureCollection', features: feats })

    // route highlight
    m.getSource('route').setData(route?.length
      ? { type: 'Feature', geometry: { type: 'LineString', coordinates: route } }
      : { type: 'FeatureCollection', features: [] })

    // markers
    markers.current.forEach((mk) => mk.remove())
    markers.current = []
    const add = (lon, lat, node, onClick, title) => {
      node.title = title || ''
      if (onClick) node.onclick = onClick
      const mk = new maplibregl.Marker({ element: node }).setLngLat([lon, lat]).addTo(m)
      markers.current.push(mk)
    }
    // impact points
    for (const c of actions.cards || []) {
      const rp = region.impacts[c.id]
      if (!rp) continue
      const lon = rp.lon ?? region.nodes[rp.node]?.lon
      const lat = rp.lat ?? region.nodes[rp.node]?.lat
      if (lon == null) continue
      const d = document.createElement('div')
      d.className = 'mkdot'
      d.style.background = SEV_COLOR[c.sev || c.status] || '#64748b'
      if (selected?.id === c.id) d.style.outline = '2px solid #7dd3fc'
      add(lon, lat, d, () => onSelect(c), c.title)
    }
    // facilities + gauges (replay regions)
    for (const [key, n] of Object.entries(region.nodes)) {
      const st = FAC_STYLE[n.type]
      if (!st) continue
      const d = document.createElement('div')
      d.className = 'mk'
      d.textContent = st.txt
      d.style.background = st.bg; d.style.borderColor = st.bd; d.style.color = st.bd
      const facCard = (actions.cards || []).find((c) => c.fac_node === key)
      add(n.lon, n.lat, d, facCard ? () => onSelect(facCard) : null, n.label)
    }
    for (const [gid, g] of Object.entries(region.gauges)) {
      if (g.lat == null) continue
      const d = document.createElement('div')
      d.className = 'mk round'
      d.textContent = '▲'
      d.style.background = '#082f49'; d.style.borderColor = '#38bdf8'; d.style.color = '#38bdf8'
      add(g.lon, g.lat, d, null, g.name)
    }
  }, [region, actions, selected, route, ready, onSelect])

  return (
    <>
      <div ref={el} className="map" />
      <div className="geomnote">{region.geometry_status}</div>
      <div className="legend">
        <div className="row"><button className="btn" style={{ fontSize: 11, padding: '2px 8px' }}
          onClick={() => setOsm(!osm)}>{osm ? 'Hide' : 'Show'} OSM basemap</button></div>
        {['flooded', 'unsafe', 'watch', 'open'].map((s) => (
          <div className="row" key={s}>
            <span className="dot" style={{ background: SEV_COLOR[s] }} />
            {s === 'flooded' ? 'Flooded / flooding now' : s === 'unsafe'
              ? 'Likely unsafe within view' : s === 'watch' ? 'Watch (≤24h)' : 'Open'}
          </div>
        ))}
      </div>
    </>
  )
}
