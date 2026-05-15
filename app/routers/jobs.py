"""
REST API routes for the Job Tracker.

Endpoints:
  GET  /api/jobs          — List jobs with search & filters
  GET  /api/jobs/stats    — Dashboard statistics
  POST /api/scrape        — Manually trigger a scrape run
  GET  /api/scrape/status — Current scraper status
  POST /api/telegram/test — Send a test Telegram message
"""

import asyncio
import math
from typing import Optional

from fastapi import APIRouter, Query, BackgroundTasks

from app.services.job_service import get_jobs, get_dashboard_stats
from app.services.scheduler import run_all_scrapers, get_scrape_status
from app.services.telegram import send_test_message
from app.schemas import JobListResponse, JobResponse, DashboardStats
from app.utils.logger import setup_logger

logger = setup_logger("router.jobs")

router = APIRouter(prefix="/api", tags=["Jobs"])


# ── Job Listing ─────────────────────────────────────────────


@router.get("/jobs", response_model=JobListResponse)
async def list_jobs(
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(20, ge=1, le=100, description="Items per page"),
    search: Optional[str] = Query(None, description="Search in title, skills, description"),
    company: Optional[str] = Query(None, description="Filter by company name"),
    location: Optional[str] = Query(None, description="Filter by location/city"),
    source: Optional[str] = Query(None, description="Filter by source: spglobal | lenovo"),
):
    """List all tracked fresher tech jobs with optional filters."""
    jobs, total = await get_jobs(
        page=page,
        per_page=per_page,
        search=search,
        company=company,
        location=location,
        source=source,
    )

    total_pages = math.ceil(total / per_page) if total > 0 else 0

    return JobListResponse(
        jobs=[JobResponse.model_validate(j) for j in jobs],
        total=total,
        page=page,
        per_page=per_page,
        total_pages=total_pages,
    )


# ── Dashboard Stats ─────────────────────────────────────────


@router.get("/jobs/stats", response_model=DashboardStats)
async def dashboard_stats():
    """Get aggregate dashboard statistics."""
    return await get_dashboard_stats()


# ── Manual Scrape ───────────────────────────────────────────


@router.post("/scrape")
async def trigger_scrape(background_tasks: BackgroundTasks):
    """
    Manually trigger a full scrape run in the background.
    Returns immediately — check /api/scrape/status for progress.
    """
    status = get_scrape_status()
    if status.get("running"):
        return {"message": "Scrape already in progress", "status": "running"}

    background_tasks.add_task(run_all_scrapers)
    return {"message": "Scrape started in background", "status": "started"}


@router.get("/scrape/status")
async def scrape_status():
    """Get the current/last scrape run status."""
    return get_scrape_status()


# ── Telegram Test ───────────────────────────────────────────


@router.post("/telegram/test")
async def test_telegram():
    """Send a test message to verify Telegram bot configuration."""
    success = await send_test_message()
    if success:
        return {"message": "Test message sent successfully!", "status": "ok"}
    return {"message": "Failed to send test message. Check your bot token and chat ID.", "status": "error"}
