"""Pydantic schemas for API request/response validation."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel


# ── Job Schemas ─────────────────────────────────────────────


class JobBase(BaseModel):
    """Base job fields."""
    title: str
    company: str
    location: str = "India"
    experience: str = "Fresher / 0-2 Years"
    skills: str = "[]"
    description: str = ""
    job_url: str
    posted_date: str = ""
    source: str = ""


class JobCreate(JobBase):
    """Schema used when creating a new job internally."""
    job_uid: str


class JobResponse(JobBase):
    """Schema returned by the API."""
    id: int
    job_uid: str
    scraped_at: Optional[datetime] = None
    is_active: bool = True

    model_config = {"from_attributes": True}


class JobListResponse(BaseModel):
    """Paginated list of jobs."""
    jobs: list[JobResponse]
    total: int
    page: int
    per_page: int
    total_pages: int


# ── Stats Schemas ───────────────────────────────────────────


class DashboardStats(BaseModel):
    """Dashboard statistics."""
    total_jobs: int = 0
    jobs_today: int = 0
    spglobal_count: int = 0
    lenovo_count: int = 0
    top_locations: list[dict] = []
    top_skills: list[dict] = []
    last_scraped: Optional[str] = None


# ── Scrape Schemas ──────────────────────────────────────────


class ScrapeStatus(BaseModel):
    """Status of a scraping run."""
    source: str
    status: str
    jobs_found: int = 0
    new_jobs: int = 0
    error_message: str = ""
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: int = 0


class ScrapeResponse(BaseModel):
    """Response from a manual scrape trigger."""
    message: str
    results: list[ScrapeStatus] = []
