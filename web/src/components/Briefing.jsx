import React, { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'

// Minimal renderer for the briefing's Markdown subset (headings, lists, quotes, rules, bold/italic).
function inline(text, key) {
  return text
    .split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g)
    .filter(Boolean)
    .map((part, i) =>
      part.startsWith('**') ? (
        <strong key={`${key}-${i}`}>{part.slice(2, -2)}</strong>
      ) : part.startsWith('*') && part.length > 2 ? (
        <em key={`${key}-${i}`}>{part.slice(1, -1)}</em>
      ) : (
        part
      ),
    )
}

function renderMarkdown(md) {
  const out = []
  let list = []
  const flush = () => {
    if (list.length) {
      out.push(<ul key={`ul-${out.length}`}>{list}</ul>)
      list = []
    }
  }
  md.split('\n').forEach((line, i) => {
    if (line.startsWith('- ')) {
      list.push(<li key={i}>{inline(line.slice(2), i)}</li>)
      return
    }
    flush()
    if (line.startsWith('### ')) out.push(<h4 key={i}>{inline(line.slice(4), i)}</h4>)
    else if (line.startsWith('## ')) out.push(<h3 key={i}>{inline(line.slice(3), i)}</h3>)
    else if (line.startsWith('# '))
      out.push(
        <h2 key={i} className="md-title">
          {inline(line.slice(2), i)}
        </h2>,
      )
    else if (line.startsWith('> ')) out.push(<blockquote key={i}>{inline(line.slice(2), i)}</blockquote>)
    else if (line.trim() === '---') out.push(<hr key={i} />)
    else if (line.trim()) out.push(<p key={i}>{inline(line, i)}</p>)
  })
  flush()
  return out
}

export default function Briefing({ regionId, now, inject, onClose }) {
  const [md, setMd] = useState('')
  const [error, setError] = useState(false)
  const dialog = useRef(null)
  useEffect(() => {
    let active = true
    api
      .briefingMd(regionId, { now, inject })
      .then((value) => {
        if (active) setMd(value)
      })
      .catch(() => {
        if (active) setError(true)
      })
    return () => {
      active = false
    }
  }, [regionId, now, inject])
  useEffect(() => {
    const node = dialog.current
    node.showModal()
    return () => node.close()
  }, [])
  const download = () => {
    const url = URL.createObjectURL(new Blob([md], { type: 'text/markdown' }))
    const a = document.createElement('a')
    a.href = url
    a.download = `floodcut_briefing_${regionId}.md`
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return (
    <dialog
      ref={dialog}
      className="briefing-dialog"
      aria-labelledby="briefing-title"
      onClose={onClose}
      onClick={(e) => {
        if (e.target === dialog.current) dialog.current.close()
      }}
    >
      <div className="briefing-header">
        <div>
          <span className="eyebrow">Modeled replay</span>
          <h2 id="briefing-title">12-hour briefing</h2>
        </div>
        <button className="btn" onClick={() => dialog.current.close()} aria-label="Close briefing">
          Close
        </button>
      </div>
      <p className="footnote">
        This briefing uses the next 12 hours from the replay clock, regardless of the selected horizon.
      </p>
      <div className="briefing-content md" tabIndex={0} role="region" aria-label="Briefing text">
        {error ? (
          <p>The briefing could not be generated. Close and reopen to retry.</p>
        ) : md ? (
          renderMarkdown(md)
        ) : (
          <p>Generating briefing…</p>
        )}
      </div>
      <div className="briefing-footer">
        <button className="btn" onClick={download} disabled={!md}>
          Download briefing (.md)
        </button>
        <span className="footnote">
          {inject > 0 ? 'Includes the 3 ft test rise.' : 'Uses the baseline replay.'}
        </span>
      </div>
    </dialog>
  )
}
