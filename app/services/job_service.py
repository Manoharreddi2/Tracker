"""
Job CRUD service — database operations for storing, querying, and deduplicating jobs.
"""

import json
from datetime import datetime, timezone, timedelta
from typing import Optional

from sqlalchemy import select, func, desc, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Job, ScrapeLog
from app.database import async_session
from app.schemas import JobCreate, DashboardStats
from app.utils.logger import setup_logger

logger = setup_logger("service.jobs")


async def upsert_jobs(raw_jobs: list[dict]) -> tuple[int, int]:
    """
    Insert new jobs into the database, skipping duplicates.

    Returns:
        (total_processed, new_jobs_inserted)
    """
    new_count = 0
    async with async_session() as session:
        for job_data in raw_jobs:
            try:
                uid = job_data.get("job_uid", "")
                if not uid:
                    continue

                # Check if job already exists
                existing = await session.execute(
                    select(Job).where(Job.job_uid == uid)
                )
                if existing.scalar_one_or_none():
                    continue

                # Insert new job
                job = Job(
                    job_uid=uid,
                    title=job_data.get("title", ""),
                    company=job_data.get("company", ""),
                    location=job_data.get("location", "India"),
                    experience=job_data.get("experience", "Fresher / Entry Level"),
                    skills=job_data.get("skills", "[]"),
                    description=job_data.get("description", ""),
                    job_url=job_data.get("job_url", ""),
                    posted_date=job_data.get("posted_date", ""),
                    source=job_data.get("source", ""),
                    notified=False,
                    is_active=True,
                )
                session.add(job)
                new_count += 1
            except Exception as e:
                logger.error(f"Error inserting job: {e}")
                continue

        await session.commit()
    logger.info(f"Upserted jobs: {len(raw_jobs)} processed, {new_count} new")
    return len(raw_jobs), new_count


async def get_unnotified_jobs() -> list[Job]:
    """Fetch all jobs that haven't been sent via Telegram yet."""
    async with async_session() as session:
        result = await session.execute(
            select(Job)
            .where(Job.notified == False, Job.is_active == True)
            .order_by(desc(Job.scraped_at))
        )
        return list(result.scalars().all())


async def mark_as_notified(job_ids: list[int]) -> None:
    """Mark jobs as notified after successful Telegram delivery."""
    async with async_session() as session:
        for jid in job_ids:
            job = await session.get(Job, jid)
            if job:
                job.notified = True
        await session.commit()


async def get_jobs(
    page: int = 1,
    per_page: int = 20,
    search: Optional[str] = None,
    company: Optional[str] = None,
    location: Optional[str] = None,
    source: Optional[str] = None,
) -> tuple[list[Job], int]:
    """
    Query jobs with filters and pagination.

    Returns:
        (jobs_list, total_count)
    """
    async with async_session() as session:
        query = select(Job).where(Job.is_active == True)
        count_query = select(func.count(Job.id)).where(Job.is_active == True)

        # ── Apply filters ───────────────────────────────────
        if search:
            search_filter = or_(
                Job.title.ilike(f"%{search}%"),
                Job.skills.ilike(f"%{search}%"),
                Job.description.ilike(f"%{search}%"),
            )
            query = query.where(search_filter)
            count_query = count_query.where(search_filter)

        if company:
            company_filter = Job.company.ilike(f"%{company}%")
            query = query.where(company_filter)
            count_query = count_query.where(company_filter)

        if location:
            loc_filter = Job.location.ilike(f"%{location}%")
            query = query.where(loc_filter)
            count_query = count_query.where(loc_filter)

        if source:
            source_filter = Job.source == source
            query = query.where(source_filter)
            count_query = count_query.where(source_filter)

        # ── Get total count ─────────────────────────────────
        total_result = await session.execute(count_query)
        total = total_result.scalar() or 0

        # ── Paginate ────────────────────────────────────────
        offset = (page - 1) * per_page
        query = query.order_by(desc(Job.scraped_at)).offset(offset).limit(per_page)

        result = await session.execute(query)
        jobs = list(result.scalars().all())

        return jobs, total


async def get_dashboard_stats() -> DashboardStats:
    """Compute aggregate dashboard statistics."""
    async with async_session() as session:
        # Total jobs
        total = (
            await session.execute(
                select(func.count(Job.id)).where(Job.is_active == True)
            )
        ).scalar() or 0

        # Jobs added today (UTC)
        today_start = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        jobs_today = (
            await session.execute(
                select(func.count(Job.id)).where(
                    Job.is_active == True,
                    Job.scraped_at >= today_start,
                )
            )
        ).scalar() or 0

        # Per-company counts
        spglobal_count = (
            await session.execute(
                select(func.count(Job.id)).where(
                    Job.is_active == True, Job.source == "spglobal"
                )
            )
        ).scalar() or 0

        lenovo_count = (
            await session.execute(
                select(func.count(Job.id)).where(
                    Job.is_active == True, Job.source == "lenovo"
                )
            )
        ).scalar() or 0

        # Top locations
        loc_query = (
            select(Job.location, func.count(Job.id).label("count"))
            .where(Job.is_active == True)
            .group_by(Job.location)
            .order_by(desc("count"))
            .limit(8)
        )
        loc_result = await session.execute(loc_query)
        top_locations = [
            {"name": row[0], "count": row[1]} for row in loc_result.all()
        ]

        # Top skills (aggregate from JSON arrays)
        all_skills_result = await session.execute(
            select(Job.skills).where(Job.is_active == True)
        )
        skill_counter: dict[str, int] = {}
        for (skills_json,) in all_skills_result.all():
            try:
                skills_list = json.loads(skills_json) if skills_json else []
                for skill in skills_list:
                    skill_counter[skill] = skill_counter.get(skill, 0) + 1
            except (json.JSONDecodeError, TypeError):
                continue

        top_skills = sorted(
            [{"name": k, "count": v} for k, v in skill_counter.items()],
            key=lambda x: x["count"],
            reverse=True,
        )[:12]

        # Last scraped time
        last_log = await session.execute(
            select(ScrapeLog.completed_at)
            .where(ScrapeLog.status == "success")
            .order_by(desc(ScrapeLog.completed_at))
            .limit(1)
        )
        last_scraped_row = last_log.scalar_one_or_none()
        last_scraped = last_scraped_row.isoformat() if last_scraped_row else None

        return DashboardStats(
            total_jobs=total,
            jobs_today=jobs_today,
            spglobal_count=spglobal_count,
            lenovo_count=lenovo_count,
            top_locations=top_locations,
            top_skills=top_skills,
            last_scraped=last_scraped,
        )


async def log_scrape(
    source: str,
    status: str,
    jobs_found: int = 0,
    new_jobs: int = 0,
    error_message: str = "",
    started_at: Optional[datetime] = None,
) -> None:
    """Record a scraping run in the scrape_logs table."""
    now = datetime.now(timezone.utc)
    duration = int((now - started_at).total_seconds()) if started_at else 0

    async with async_session() as session:
        log = ScrapeLog(
            source=source,
            status=status,
            jobs_found=jobs_found,
            new_jobs=new_jobs,
            error_message=error_message[:2000],
            started_at=started_at or now,
            completed_at=now,
            duration_seconds=duration,
        )
        session.add(log)
        await session.commit()
