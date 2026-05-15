"""
Background scheduler — runs scrapers at configurable intervals
and triggers Telegram notifications for new jobs.
"""

import asyncio
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.config import get_settings
from app.scrapers import SPGlobalScraper, LenovoScraper
from app.services.job_service import upsert_jobs, get_unnotified_jobs, mark_as_notified, log_scrape
from app.services.telegram import send_batch_notifications
from app.utils.logger import setup_logger

settings = get_settings()
logger = setup_logger("scheduler")

scheduler = AsyncIOScheduler()

# Track the latest scrape status globally for the API
_last_scrape_status: dict = {
    "running": False,
    "last_run": None,
    "last_result": None,
}


def get_scrape_status() -> dict:
    """Return the current scrape status for the status API."""
    return _last_scrape_status.copy()


async def run_all_scrapers() -> dict:
    """
    Execute all scrapers, store results, and send notifications.
    This is the main job that runs every 30 minutes.
    """
    global _last_scrape_status

    if _last_scrape_status["running"]:
        logger.warning("Scraping already in progress — skipping this run")
        return {"skipped": True}

    _last_scrape_status["running"] = True
    logger.info("=" * 60)
    logger.info("🔄 Starting scheduled scrape run...")
    logger.info("=" * 60)

    results = {}
    total_new = 0

    scrapers = [
        SPGlobalScraper(),
        LenovoScraper(),
    ]

    for scraper in scrapers:
        started_at = datetime.now(timezone.utc)
        try:
            logger.info(f"▶ Scraping {scraper.source_name}...")
            raw_jobs = await scraper.run()

            processed, new_jobs = await upsert_jobs(raw_jobs)
            total_new += new_jobs

            await log_scrape(
                source=scraper.source_name,
                status="success",
                jobs_found=processed,
                new_jobs=new_jobs,
                started_at=started_at,
            )
            results[scraper.source_name] = {
                "status": "success",
                "found": processed,
                "new": new_jobs,
            }
            logger.info(
                f"✅ {scraper.source_name}: {processed} found, {new_jobs} new"
            )

        except Exception as e:
            error_msg = str(e)
            logger.error(f"❌ {scraper.source_name} failed: {error_msg}")
            await log_scrape(
                source=scraper.source_name,
                status="failed",
                error_message=error_msg,
                started_at=started_at,
            )
            results[scraper.source_name] = {
                "status": "failed",
                "error": error_msg,
            }

    # ── Send Telegram notifications for new jobs ────────────
    if total_new > 0:
        logger.info(f"📨 Sending Telegram notifications for {total_new} new jobs...")
        unnotified = await get_unnotified_jobs()
        if unnotified:
            notified_ids = await send_batch_notifications(unnotified)
            if notified_ids:
                await mark_as_notified(notified_ids)
                logger.info(f"✅ Notified {len(notified_ids)} jobs via Telegram")

    _last_scrape_status["running"] = False
    _last_scrape_status["last_run"] = datetime.now(timezone.utc).isoformat()
    _last_scrape_status["last_result"] = results

    logger.info("=" * 60)
    logger.info(f"🏁 Scrape run complete — {total_new} new jobs total")
    logger.info("=" * 60)

    return results


def start_scheduler():
    """Start the APScheduler with the configured interval."""
    interval = settings.scrape_interval_minutes

    scheduler.add_job(
        run_all_scrapers,
        trigger=IntervalTrigger(minutes=interval),
        id="scrape_all_jobs",
        name=f"Scrape all job sources every {interval} minutes",
        replace_existing=True,
        max_instances=1,
    )

    scheduler.start()
    logger.info(f"📅 Scheduler started — scraping every {interval} minutes")


def stop_scheduler():
    """Gracefully shutdown the scheduler."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("📅 Scheduler stopped")
