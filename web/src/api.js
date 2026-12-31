const BASE = (import.meta.env?.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '')

async function get(path, params, signal, text = false) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value != null) query.set(key, value)
  }
  const timeout = AbortSignal.timeout(12000)
  try {
    const response = await fetch(BASE + path + (query.size ? '?' + query : ''), {
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    })
    if (!response.ok) throw new Error('Request failed (' + response.status + ')')
    // Keep the deadline active until the body arrives, not just the headers.
    return text ? await response.text() : await response.json()
  } catch (error) {
    if (timeout.aborted) throw new Error('The data service took too long to respond.')
    throw error
  }
}

export const api = {
  regions: (signal) => get('/regions', null, signal),
  region: (id, signal) => get('/regions/' + id, null, signal),
  actions: (id, p, signal) => get('/regions/' + id + '/actions', p, signal),
  live: (id, snapshot, signal) => get('/regions/' + id + '/live', { snapshot: snapshot || null }, signal),
  routes: (id, p, signal) => get('/regions/' + id + '/routes', p, signal),
  facilities: (id, p, signal) => get('/regions/' + id + '/facilities', p, signal),
  sources: (id, signal) => get('/regions/' + id + '/sources', null, signal),
  timeline: (id, p, signal) => get('/regions/' + id + '/timeline', p, signal),
  briefingMd: (id, p, signal) => get('/regions/' + id + '/briefing', { ...p, format: 'md' }, signal, true),
}

export const SEV_COLOR = {
  flooded: '#c13930',
  unsafe: '#ba5011',
  watch: '#886408',
  open: '#20784b',
  flooding: '#c13930',
  near: '#ba5011',
  unknown: '#64748b',
}
