"""
Base scraper class with shared Playwright browser management,
anti-blocking measures, and retry logic.
"""

import asyncio
import random
from abc import ABC, abstractmethod
from typing import Optional

from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.config import get_settings
from app.utils.logger import setup_logger

settings = get_settings()
logger = setup_logger("scraper.base")

# Rotate user agents to reduce blocking risk
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
]


class BaseScraper(ABC):
    """
    Abstract base scraper with Playwright lifecycle management.

    Subclasses must implement:
      - scrape() → list[dict]  — returns raw job dicts
      - source_name            — e.g. 'spglobal', 'lenovo'
    """

    def __init__(self):
        self._playwright = None
        self._browser: Optional[Browser] = None

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Unique identifier for this scraper source."""
        ...

    @abstractmethod
    async def scrape(self) -> list[dict]:
        """Scrape and return a list of raw job dicts."""
        ...

    # ── Browser lifecycle ───────────────────────────────────

    async def _launch_browser(self) -> Browser:
        """Launch a headless Chromium browser with stealth options."""
        self._playwright = await async_playwright().start()
        browser = await self._playwright.chromium.launch(
            headless=settings.headless_browser,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
            ],
        )
        logger.info(f"[{self.source_name}] Browser launched (headless={settings.headless_browser})")
        return browser

    async def _new_context(self, browser: Browser) -> BrowserContext:
        """Create a browser context with randomised fingerprint."""
        ua = random.choice(USER_AGENTS)
        context = await browser.new_context(
            user_agent=ua,
            viewport={"width": 1920, "height": 1080},
            locale="en-US",
            timezone_id="Asia/Kolkata",
            java_script_enabled=True,
        )
        # Block unnecessary resources to speed up scraping
        await context.route(
            "**/*.{png,jpg,jpeg,gif,svg,woff,woff2,ttf,eot,ico}",
            lambda route: route.abort(),
        )
        return context

    async def _close_browser(self):
        """Cleanly shut down the browser."""
        try:
            if self._browser:
                await self._browser.close()
            if self._playwright:
                await self._playwright.stop()
        except Exception as e:
            logger.warning(f"[{self.source_name}] Browser close error: {e}")

    # ── Page helpers ────────────────────────────────────────

    @staticmethod
    async def _human_delay(min_ms: int = 500, max_ms: int = 2000):
        """Random delay to mimic human behaviour."""
        delay = random.randint(min_ms, max_ms) / 1000
        await asyncio.sleep(delay)

    @staticmethod
    async def _safe_text(page: Page, selector: str, default: str = "") -> str:
        """Safely extract text from a selector, returning default on failure."""
        try:
            el = await page.query_selector(selector)
            if el:
                return (await el.inner_text()).strip()
        except Exception:
            pass
        return default

    @staticmethod
    async def _safe_attr(page: Page, selector: str, attr: str, default: str = "") -> str:
        """Safely extract an attribute from a selector."""
        try:
            el = await page.query_selector(selector)
            if el:
                val = await el.get_attribute(attr)
                return val.strip() if val else default
        except Exception:
            pass
        return default

    # ── Retry wrapper ───────────────────────────────────────

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=30),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    async def run(self) -> list[dict]:
        """
        Entry point: launch browser → scrape → clean up.
        Retries up to 3 times with exponential backoff.
        """
        try:
            self._browser = await self._launch_browser()
            jobs = await self.scrape()
            logger.info(f"[{self.source_name}] Scraping complete — {len(jobs)} raw jobs found")
            return jobs
        except Exception as e:
            logger.error(f"[{self.source_name}] Scraping failed: {e}")
            raise
        finally:
            await self._close_browser()
