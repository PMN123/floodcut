import React, { useLayoutEffect, useRef } from 'react'
import GaugeForecast from './GaugeForecast.jsx'
import { OBS_STATUS, utc } from '../view.js'

function Observation({ card, recorded }) {
  const source = recorded
    ? 'NOAA/NWS recorded observation'
    : {
        nwps_observed: 'NWS National Water Prediction Service',
        usgs_iv: 'USGS instantaneous values',
        rtfi_fallback: 'USGS flood impact reference',
      }[card.observed_source] || card.observed_source
  return (
    <>
      <dt>{recorded ? 'Recorded comparison' : 'Recent observation'}</dt>
      <dd>
        <b>{OBS_STATUS[card.status]}</b>
        {card.observed != null && (
          <>
            {' '}
            · Last reading {card.observed} ft · {utc(card.observed_ts)}
          </>
        )}
        {card.status !== 'unknown' && card.margin_ft != null && (
          <p>
            {card.margin_ft === 0
              ? 'At threshold'
              : Math.abs(card.margin_ft) + ' ft ' + (card.margin_ft < 0 ? 'below' : 'above') + ' threshold'}
          </p>
        )}
      </dd>
      {card.observed != null && (
        <>
          <dt>{recorded ? 'Freshness when archived' : 'Observation freshness'}</dt>
          <dd>
            {card.observation_staleness || 'unknown'} · {source}
            {card.fallback_retrieved_at && (
              <p>Retrieved {utc(card.fallback_retrieved_at)}. Observation time was not provided.</p>
            )}
          </dd>
        </>
      )}
    </>
  )
}

export default function EvidenceDrawer({ region, card, isLive, recorded, onClose }) {
  const dialog = useRef(null)
  useLayoutEffect(() => {
    const node = dialog.current
    node.showModal()
    return () => node.close()
  }, [])
  return (
    <dialog
      ref={dialog}
      className="drawer"
      aria-labelledby="evidence-title"
      onClose={onClose}
      onClick={(e) => {
        if (e.target === dialog.current) dialog.current.close()
      }}
    >
      <div className="drawer-body">
        <button aria-label="Close evidence" className="btn close" onClick={() => dialog.current.close()}>
          Close
        </button>
        <span className="eyebrow">
          {isLive ? (recorded ? 'Recorded · 14 Jul 2026' : 'Gauge evidence') : 'Modeled replay'}
        </span>
        <h2 id="evidence-title">{card.title}</h2>
        <p className="footnote">{card.sub}</p>
        <dl>
          {isLive ? (
            <Observation card={card} recorded={recorded} />
          ) : (
            <>
              <dt>{card.fac_node ? 'First isolation check' : 'Threshold crossing'}</dt>
              <dd>
                {card.clock} on the replay clock.
                {card.fac_node && ' The board samples every 15 minutes. A road can close between checks.'}
              </dd>
            </>
          )}
          {card.thr != null && (
            <>
              <dt>Threshold</dt>
              <dd>
                {card.thr} ft · {region.gauges[card.gauge]?.name || card.gauge}
                {card.thr_type && <p>{card.thr_type}</p>}
              </dd>
            </>
          )}
          <dt>Consequence</dt>
          <dd>{card.consequence}</dd>
          {card.action && (
            <>
              <dt>Scenario action</dt>
              <dd>
                <b>{card.action.head}.</b> {card.action.body}
              </dd>
            </>
          )}
          <dt>Confidence</dt>
          <dd>
            {card.confidence || 'Not assessed'}
            {!isLive && ' within the modeled scenario.'}
          </dd>
        </dl>
        {isLive && !recorded && <GaugeForecast card={card} />}
        <h3>Sources</h3>
        {(card.sources || []).map((id) => {
          const src = region.sources[id]
          if (!src) return <p key={id}>{id}</p>
          return (
            <div className="srcrow" key={id}>
              {/^https?:\/\//.test(src.url || '') ? (
                <a href={src.url} target="_blank" rel="noreferrer">
                  {src.label} ↗
                </a>
              ) : (
                <b>{src.label}</b>
              )}
              <p>
                {src.owner} · {src.license}
              </p>
            </div>
          )
        })}
        <p className="footnote">
          {!isLive
            ? 'Road links, river levels and thresholds are modeled. Public sources provide geographic and historical context.'
            : 'Water levels and impact thresholds alone cannot establish whether a road is passable.'}
        </p>
      </div>
    </dialog>
  )
}
