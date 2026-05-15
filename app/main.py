"""
FastAPI application entry point.

This is the main module that wires everything together:
  - Mounts static files for the frontend dashboard
  - Registers API routers
  - Initialises the database on startup
  - Starts the background scheduler
"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import init_db
from app.routers.jobs import router as jobs_router
from app.services.scheduler import start_scheduler, stop_scheduler, run_all_scrapers
from app.utils.logger import setup_logger

settings = get_settings()
logger = setup_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    # ── Startup ─────────────────────────────────────────────
    logger.info("🚀 India Fresher Tech Job Tracker starting up...")
    await init_db()
    logger.info("✅ Database initialised")

    start_scheduler()
    logger.info("✅ Background scheduler started")

    # Run initial scrape in background after a short delay
    import asyncio

    async def delayed_first_scrape():
        await asyncio.sleep(10)  # Let the server finish booting
        logger.info("🔄 Running initial scrape...")
        await run_all_scrapers()

    asyncio.create_task(delayed_first_scrape())

    yield

    # ── Shutdown ────────────────────────────────────────────
    stop_scheduler()
    logger.info("👋 Application shutting down")


# ── Create FastAPI App ──────────────────────────────────────

app = FastAPI(
    title="India Fresher Tech Job Tracker",
    description=(
        "Automated job monitoring system that tracks India-based fresher/entry-level "
        "tech positions from S&P Global and Lenovo careers."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS Middleware ─────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── API Routes ──────────────────────────────────────────────

app.include_router(jobs_router)

# ── Static Files & Frontend ────────────────────────────────

static_dir = settings.static_dir
if os.path.isdir(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/", include_in_schema=False)
async def serve_frontend():
    """Serve the main dashboard HTML page."""
    index_path = os.path.join(static_dir, "index.html")
    if os.path.isfile(index_path):
        return FileResponse(index_path)
    return {"message": "India Fresher Tech Job Tracker API", "docs": "/docs"}


# ── Health Check ────────────────────────────────────────────


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "India Fresher Tech Job Tracker"}


# ── Run with Uvicorn ────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_env == "development",
    )
