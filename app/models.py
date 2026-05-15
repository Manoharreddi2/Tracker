"""SQLAlchemy ORM models."""

from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, Index
from app.database import Base


class Job(Base):
    """Represents a scraped job listing."""

    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # Unique identifier: combination of source + external job ID
    job_uid = Column(String(512), unique=True, nullable=False, index=True)

    # Core fields
    title = Column(String(500), nullable=False)
    company = Column(String(255), nullable=False, index=True)
    location = Column(String(500), default="India")
    experience = Column(String(255), default="Fresher / 0-2 Years")
    skills = Column(Text, default="[]")  # JSON array
    description = Column(Text, default="")

    # Links
    job_url = Column(String(1000), nullable=False)

    # Metadata
    posted_date = Column(String(255), default="")
    source = Column(String(100), nullable=False, index=True)  # 'spglobal' | 'lenovo'
    scraped_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Notification tracking
    notified = Column(Boolean, default=False, index=True)
    is_active = Column(Boolean, default=True)

    __table_args__ = (
        Index("ix_jobs_company_source", "company", "source"),
        Index("ix_jobs_location", "location"),
    )

    def __repr__(self) -> str:
        return f"<Job {self.title} @ {self.company} | {self.location}>"


class ScrapeLog(Base):
    """Tracks each scraping run for monitoring."""

    __tablename__ = "scrape_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False)  # 'success' | 'failed' | 'partial'
    jobs_found = Column(Integer, default=0)
    new_jobs = Column(Integer, default=0)
    error_message = Column(Text, default="")
    started_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime, nullable=True)
    duration_seconds = Column(Integer, default=0)
