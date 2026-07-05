import React, { useEffect, useState } from 'react'
import { api } from '../api.js'

export default function Briefing({ regionId, now, inject, onClose }) {
  const [md, setMd] = useState('Generating…')
  useEffect(() => {
    api.briefingMd(regionId, { now, inject }).then(setMd)
      .catch((e) => setMd(String(e)))
  }, [regionId, now, inject])
  const download = () => {
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob([md], { type: 'text/markdown' }))
    a.download = `floodcut_briefing_${regionId}.md`
    a.click()
  }
  return (
    <div className="modal" onClick={onClose}>
      <div className="inner" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: 'flex', gap: 10, marginBottom: 12 }}>
          <button className="btn" onClick={download}>Download .md</button>
          <button className="btn" onClick={onClose}>Close</button>
        </div>
        {md}
      </div>
    </div>
  )
}
