import { existsSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The same five files can be served as a standalone dashboard or under
// /california/ in the demo. Never expose the containing directory.
const directory = fileURLToPath(new URL('../california/', import.meta.url))
const files = new Map([
  ['index.html', 'text/html'],
  ['style.css', 'text/css'],
  ['data.js', 'text/javascript'],
  ['app.js', 'text/javascript'],
  ['snapshot.js', 'text/javascript'],
])
const available = [...files.keys()].every((name) => existsSync(join(directory, name)))

function californiaDashboard() {
  return {
    name: 'california-dashboard',
    configureServer(server) {
      server.middlewares.use((request, response, next) => {
        const path = request.url.split('?')[0]
        if (path === '/california') {
          response.writeHead(302, { Location: '/california/' }).end()
          return
        }
        if (!path.startsWith('/california/')) return next()
        const name = path.slice('/california/'.length) || 'index.html'
        if (!files.has(name)) return response.writeHead(404).end()
        if (!['GET', 'HEAD'].includes(request.method)) return response.writeHead(405).end()
        response.setHeader('Content-Type', files.get(name) + '; charset=utf-8')
        response.end(readFileSync(join(directory, name)))
      })
    },
    generateBundle() {
      for (const name of files.keys()) {
        this.emitFile({
          type: 'asset',
          fileName: 'california/' + name,
          source: readFileSync(join(directory, name)),
        })
      }
    },
  }
}

export default defineConfig({
  plugins: [react(), available && californiaDashboard()],
  define: { __CALIFORNIA__: JSON.stringify(available) },
  server: { port: 5173 },
})
