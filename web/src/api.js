const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'

async function get(path, params = {}) {
  const qs = new URLSearchParams(
    Object.entries(params).filter(([, v]) => v !== undefined && v !== null))
  const r = await fetch(`${BASE}${path}${qs.toString() ? '?' + qs : ''}`)
  if (!r.ok) throw new Error(`${r.status} ${path}`)
  return r.json()
}

export const api = {
  regions: () => get('/regions'),
  region: (id) => get(`/regions/${id}`),
  actions: (id, p) => get(`/regions/${id}/actions`, p),
  live: (id) => get(`/regions/${id}/live`),
  routes: (id, p) => get(`/regions/${id}/routes`, p),
  facilities: (id, p) => get(`/regions/${id}/facilities`, p),
  sources: (id) => get(`/regions/${id}/sources`),
  timeline: (id, p) => get(`/regions/${id}/timeline`, p),
  briefingMd: async (id, p = {}) => {
    const qs = new URLSearchParams({ ...p, format: 'md' })
    const r = await fetch(`${BASE}/regions/${id}/briefing?${qs}`)
    return r.text()
  },
}

export const SEV_COLOR = {
  flooded: '#ef4444', unsafe: '#f97316', watch: '#eab308', open: '#22c55e',
  flooding: '#ef4444', near: '#f97316', unknown: '#64748b', info: '#38bdf8',
}
