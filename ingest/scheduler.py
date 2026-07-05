"""Scheduled ingestion loop — 15-min refresh for USGS IV, RTFI, NWS/NWPS.

Run on the deployed instance (or your Mac while filming the live region):
  python ingest/scheduler.py
"""
from __future__ import annotations

import logging

from apscheduler.schedulers.blocking import BlockingScheduler

import fetch_nws
import fetch_rtfi
import fetch_usgs
from common import get_store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("floodcut.ingest")


def tick():
    store = get_store()
    regions = [r["id"] for r in store.list_regions()]
    try:
        log.info("RTFI: %s", fetch_rtfi.run())
    except Exception as e:
        log.error("RTFI failed: %s", e)
    for rid in regions:
        for worker, name in ((fetch_usgs, "USGS IV"), (fetch_nws, "NWS/NWPS")):
            try:
                log.info("%s %s: %s", name, rid, worker.run(rid))
            except Exception as e:
                log.error("%s %s failed: %s", name, rid, e)


if __name__ == "__main__":
    tick()  # run once immediately so the UI has fresh data
    sched = BlockingScheduler()
    sched.add_job(tick, "interval", minutes=15, id="floodcut-refresh")
    log.info("FloodCut ingestion loop started (15-min interval). Ctrl-C to stop.")
    sched.start()
