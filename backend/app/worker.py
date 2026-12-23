"""Standalone background worker entrypoint for Docker / production worker execution."""

from __future__ import annotations

import argparse
import logging
import socket
import time

from app.core.database import SessionLocal
from app.core.logging import setup_logging
from app.services.worker_service import process_pending_jobs

logger = logging.getLogger("supplysync.worker.cli")


def run_worker_loop(*, once: bool = False, poll_interval: float = 2.0, batch_size: int = 20) -> None:
    setup_logging("INFO")
    worker_id = f"worker-{socket.gethostname()}"
    logger.info("Starting SupplySync background worker", extra={"worker_id": worker_id})
    while True:
        with SessionLocal() as db:
            res = process_pending_jobs(db, worker_id=worker_id, max_jobs=batch_size)
        if once:
            logger.info("Single worker tick finished", extra={"processed": res.processed_count})
            return
        if res.processed_count == 0:
            time.sleep(poll_interval)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SupplySync Background Worker")
    parser.add_argument("--once", action="store_true", help="Run a single worker tick and exit")
    parser.add_argument("--interval", type=float, default=2.0, help="Idle poll interval in seconds")
    args = parser.parse_args()
    run_worker_loop(once=args.once, poll_interval=args.interval)
