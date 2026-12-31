import React, { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import * as maplibregl from 'maplibre-gl'
import mapWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import roadGraphUrl from '../../../data/regions/erwin_tn/osm_graph.json?url&no-inline'
import { SEV_COLOR } from '../api.js'
import { OBS_STATUS } from '../view.js'

maplibregl.setWorkerUrl(mapWorkerUrl)

const SYMBOL = {
  hospital: 'H',
  hosp2: 'H',
  nursing: 'N',
  ems: '✚',
  shelter: '⌂',
  community: '⌂',
  water: 'W',
}
const MAP_KEY = {
  flooded: 'Closed at replay time',
  unsafe: 'Closes by forecast time',
  watch: 'Later in the replay',
}

function fitArea(map, region, all = false) {
  const points = [
    ...Object.values(region.nodes),
    ...Object.values(region.impacts),
    ...Object.values(region.gauges),
  ].filter((p) => Number.isFinite(p.lon) && Number.isFinite(p.lat) && (all || p.type !== 'hosp2'))
  if (!points.length) return
  const bounds = new maplibregl.LngLatBounds()
  for (const p of points) bounds.extend([p.lon, p.lat])
  const { clientWidth: w, clientHeight: h } = map.getContainer()
  const side = Math.min(95, w * 0.12)
  map.fitBounds(bounds, {
    padding: { top: Math.min(128, h * 0.27), bottom: Math.min(98, h * 0.22), left: side, right: side },
    duration: 0,
    maxZoom: 14,
  })
}

const lines = (coordinates) => ({
  type: 'Feature',
  properties: {},
  geometry: { type: 'MultiLineString', coordinates },
})
const collection = (features = []) => ({ type: 'FeatureCollection', features })

function addLines(map, id, data, paint, source = id) {
  if (id === source) map.addSource(id, { type: 'geojson', data })
  map.addLayer({ id, type: 'line', source, layout: { 'line-join': 'round', 'line-cap': 'round' }, paint })
}

function addLayers(map, region) {
  addLines(map, 'streets', collection(), { 'line-color': '#ffffff', 'line-width': 1.5, 'line-opacity': 0.85 })
  addLines(
    map,
    'water',
    lines([
      ...(region.river_lines || (region.river_path?.length ? [region.river_path] : [])),
      ...(region.creek_lines || []),
    ]),
    { 'line-color': '#78b5d4', 'line-width': ['interpolate', ['linear'], ['zoom'], 10, 3, 15, 10] },
  )
  addLines(map, 'outline', collection(), { 'line-color': '#ffffff', 'line-width': 7 })
  addLines(map, 'links', null, { 'line-color': ['get', 'color'], 'line-width': 3.5 }, 'outline')
  addLines(map, 'path', collection(), { 'line-color': '#0065d6', 'line-width': 5, 'line-dasharray': [1.6, 1] })
}

function plottedLinks(region, cards) {
  const colors = new Map(cards.map((c) => [c.id, SEV_COLOR[c.sev]]))
  return collection(
    region.edges.map((edge) => {
      const a = region.nodes[edge.a],
        b = region.nodes[edge.b]
      return {
        type: 'Feature',
        properties: { color: colors.get(edge.rp) || '#687a82' },
        geometry: {
          type: 'LineString',
          coordinates: edge.geometry || [
            [a.lon, a.lat],
            [b.lon, b.lat],
          ],
        },
      }
    }),
  )
}

// Retain the same marker (including keyboard focus) as the replay clock advances.
function Marker({ map, location, label, symbol, caption, color, selected, onClick }) {
  const [host] = useState(() => document.createElement('div'))
  const { lon, lat } = location
  useEffect(() => {
    const marker = new maplibregl.Marker({ element: host }).setLngLat([lon, lat]).addTo(map)
    return () => marker.remove()
  }, [map, lon, lat, host])
  const Tag = onClick ? 'button' : 'span'
  return createPortal(
    <Tag
      className={
        'pin' + (selected ? ' selected' : '') + (!symbol ? ' point' : '') + (symbol === '▲' ? ' gauge-pin' : '')
      }
      title={label}
      aria-haspopup={onClick ? 'dialog' : undefined}
      aria-label={
        onClick && !caption ? [symbol, 'Map evidence for ' + label].filter(Boolean).join(' ') : undefined
      }
      onClick={onClick}
      style={{ '--pin-color': color }}
    >
      {symbol} {caption && <span className="pin-label">{caption}</span>}
    </Tag>,
    host,
  )
}

function Markers({ map, region, cards, selected, onSelect }) {
  const byNode = new Map(cards.map((c) => [c.fac_node || c.node, c]))
  return (
    <>
      {Object.entries(region.nodes).map(([id, node]) => {
        const card = byNode.get(id)
        const ref = card?.node && card.id
        const symbol = ref || SYMBOL[node.type]
        if (!symbol) return null
        const caption = node.type === 'hospital' ? node.label : node.type === 'ems' ? 'Station 4' : null
        return (
          <Marker
            key={id}
            map={map}
            location={node}
            label={card?.title || node.label}
            symbol={symbol}
            caption={caption}
            color={ref ? SEV_COLOR[card.sev] : node.type === 'hospital' ? '#0053a8' : '#224659'}
            selected={card && selected?.id === card.id}
            onClick={card && (() => onSelect(card.id))}
          />
        )
      })}
      {cards
        .filter((c) => c.lat != null && c.lon != null)
        .map((c) => (
          <Marker
            key={c.id}
            map={map}
            location={c}
            label={c.title}
            color={SEV_COLOR[c.status]}
            selected={selected?.id === c.id}
            onClick={() => onSelect(c.id)}
          />
        ))}
      {Object.entries(region.gauges).map(
        ([id, g]) =>
          g.lat != null && <Marker key={id} map={map} location={g} label={g.name} symbol="▲" color="#166989" />,
      )}
    </>
  )
}

export default function MapView({ region, actions, isLive, selected, onSelect, route }) {
  const el = useRef(null)
  const [map, setMap] = useState(null)
  const [mapFailed, setMapFailed] = useState(false)
  const [tiles, setTiles] = useState(false)
  const [tileError, setTileError] = useState(false)
  const [streetError, setStreetError] = useState(false)

  useEffect(() => {
    let m
    try {
      m = new maplibregl.Map({
        container: el.current,
        attributionControl: false,
        style: {
          version: 8,
          sources: {},
          layers: [
            { id: 'bg', type: 'background', paint: { 'background-color': isLive ? '#edf2f5' : '#e1e9e3' } },
          ],
        },
      })
    } catch {
      setMapFailed(true)
      return
    }
    if (isLive) m.addControl(new maplibregl.ScaleControl({ unit: 'imperial', maxWidth: 90 }))
    const controller = new AbortController()
    const { signal } = controller
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }))
    m.on('error', (event) => {
      if (event.sourceId === 'osm') setTileError(true)
    })
    m.on('load', () => {
      addLayers(m, region)
      setMap(m)
      // This saved OSM network gives context only. Routing uses the modeled
      // links in the region bundle, never every street in the background.
      if (region.id === 'erwin_tn')
        fetch(roadGraphUrl, { signal })
          .then((response) => response.json())
          .then((graph) => {
            if (!signal.aborted) m.getSource('streets').setData(lines(graph.edges.map((e) => e.geometry)))
          })
          .catch(() => {
            if (!signal.aborted) setStreetError(true)
          })
    })
    const observer = new ResizeObserver(() => {
      m.resize()
      fitArea(m, region)
    })
    observer.observe(el.current)
    fitArea(m, region)
    return () => {
      observer.disconnect()
      controller.abort()
      m.remove()
    }
  }, [region, isLive])

  useEffect(() => {
    if (!map) return
    if (tiles && !map.getSource('osm')) {
      map.addSource('osm', {
        type: 'raster',
        tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
        tileSize: 256,
      })
      map.addLayer(
        {
          id: 'osm',
          type: 'raster',
          source: 'osm',
          paint: { 'raster-saturation': -0.65, 'raster-contrast': -0.12 },
        },
        'streets',
      )
    } else if (!tiles && map.getSource('osm')) {
      map.removeLayer('osm')
      map.removeSource('osm')
    }
    map.setLayoutProperty('streets', 'visibility', tiles ? 'none' : 'visible')
  }, [tiles, map])

  useEffect(() => {
    if (map) map.getSource('outline').setData(plottedLinks(region, actions.cards))
  }, [map, region, actions])

  useEffect(() => {
    if (map) map.getSource('path').setData(route?.length ? lines([route]) : collection())
  }, [map, route])

  if (mapFailed)
    return (
      <p role="status" className="map-fallback">
        This browser cannot draw the WebGL map. The impact list, evidence and data tables remain available.
      </p>
    )

  return (
    <>
      <div ref={el} className="map" />
      {map && (
        <>
          <Markers map={map} region={region} cards={actions.cards} selected={selected} onSelect={onSelect} />
          {isLive && (
            <div className="route-summary">
              <strong>Surveyed impact points</strong>
              <span>Gauge ▲ · Monroe Lake, Indiana</span>
              <span>Zoom in to separate nearby points.</span>
            </div>
          )}
          <div className="map-tools">
            {!isLive && <button onClick={() => fitArea(map, region)}>Impact area</button>}
            <button onClick={() => fitArea(map, region, true)}>Full region</button>
            <button
              aria-pressed={tiles}
              onClick={() => {
                setTileError(false)
                setTiles(!tiles)
              }}
            >
              Online basemap
            </button>
          </div>
          <details className="legend" open={el.current.clientWidth > 650 && el.current.clientHeight > 500}>
            <summary>Map key</summary>
            {Object.entries(isLive ? OBS_STATUS : MAP_KEY).map(([key, label]) => (
              <div key={key}>
                <span className="dot" style={{ background: SEV_COLOR[key] }} />
                {label}
              </div>
            ))}
            {!isLive && (
              <div>
                <b>▲</b> Gauge · H Hospital
              </div>
            )}
          </details>
          {((tiles && tileError) || (!tiles && streetError)) && (
            <span role="status" className="map-error">
              Background roads unavailable. Impact markers still work.
            </span>
          )}
          <div className="attribution">
            {isLive ? 'USGS · NOAA/NWS' : 'Modeled links · No navigation'}
            {(!isLive || tiles) && (
              <>
                {' '}
                ·{' '}
                <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">
                  © OpenStreetMap contributors
                </a>
              </>
            )}
          </div>
        </>
      )}
    </>
  )
}
