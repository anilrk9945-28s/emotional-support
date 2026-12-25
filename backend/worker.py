"""Dedicated production background worker for CareBridge AI.

Run this as a separate worker service on Render (NOT inside multi-worker Gunicorn!)
so medication reminder generation, dispatch, follow-ups, and escalations run reliably
without duplicate triggers across web server instances.

Usage:
    python worker.py
"""
import os
import time
import logging
from apscheduler.schedulers.blocking import BlockingScheduler
from app import create_app
from app.services.scheduler_service import process_due_and_escalations

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] carebridge.worker: %(message)s",
)
logger = logging.getLogger("carebridge.worker")


def main():
    os.environ["ENABLE_IN_PROCESS_SCHEDULER"] = "false"
    env = os.getenv("FLASK_ENV", "production")
    app = create_app(env)
    interval = int(os.getenv("SCHEDULER_INTERVAL_SECONDS", "30"))

    def tick():
        with app.app_context():
            try:
                stats = process_due_and_escalations()
                logger.info("Worker tick completed: %s", stats)
            except Exception as exc:
                logger.exception("Worker tick failed: %s", exc)

    # Run once immediately at startup
    tick()

    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(
        tick,
        "interval",
        seconds=interval,
        id="carebridge_worker_tick",
        coalesce=True,
        max_instances=1,
        replace_existing=True,
    )
    logger.info("CareBridge AI background worker running every %ds...", interval)
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("CareBridge AI worker shutting down cleanly.")
        time.sleep(0.2)


if __name__ == "__main__":
    main()
