"""
S&P Global Careers Scraper.

Target: https://careers.spglobal.com/jobs
Strategy:
  1. Navigate to the job search page filtered by India location.
  2. Intercept XHR/fetch responses to capture the underlying JSON API data.
  3. If no API data is captured, fall back to DOM-based extraction.
  4. Handle pagination to collect all available jobs.
"""

import json
import hashlib
from urllib.parse import urljoin

from playwright.async_api import Page, Response

from app.scrapers.base import BaseScraper
from app.utils.logger import setup_logger
from app.utils.filters import passes_all_filters, extract_experience, extract_skills_from_text

logger = setup_logger("scraper.spglobal")

BASE_URL = "https://careers.spglobal.com"
SEARCH_URL = f"{BASE_URL}/jobs"


class SPGlobalScraper(BaseScraper):
    """Scrapes India-based tech jobs from S&P Global Careers."""

    @property
    def source_name(self) -> str:
        return "spglobal"

    async def scrape(self) -> list[dict]:
        context = await self._new_context(self._browser)
        page = await context.new_page()

        all_jobs: list[dict] = []
        api_jobs: list[dict] = []

        # ── Intercept network responses for JSON API data ───
        async def on_response(response: Response):
            try:
                url = response.url.lower()
                ct = response.headers.get("content-type", "")
                if "json" in ct and ("job" in url or "search" in url or "api" in url):
                    data = await response.json()
                    if isinstance(data, dict):
                        # Try common ATS API response shapes
                        jobs_data = (
                            data.get("jobs", [])
                            or data.get("requisitionList", [])
                            or data.get("results", [])
                            or data.get("data", [])
                            or data.get("positions", [])
                            or data.get("items", [])
                        )
                        if isinstance(jobs_data, list) and len(jobs_data) > 0:
                            logger.info(
                                f"[spglobal] Captured API response: {response.url} ({len(jobs_data)} items)"
                            )
                            api_jobs.extend(jobs_data)
                    elif isinstance(data, list) and len(data) > 0:
                        api_jobs.extend(data)
            except Exception:
                pass

        page.on("response", on_response)

        try:
            # ── Navigate to India jobs page ─────────────────
            logger.info("[spglobal] Navigating to job search page...")
            await page.goto(
                f"{SEARCH_URL}?location=India",
                wait_until="networkidle",
                timeout=45000,
            )
            await self._human_delay(2000, 4000)

            # ── Try to extract from intercepted API data ────
            if api_jobs:
                logger.info(f"[spglobal] Processing {len(api_jobs)} jobs from API")
                all_jobs = self._parse_api_jobs(api_jobs)
            else:
                # ── Fallback: DOM-based extraction ──────────
                logger.info("[spglobal] No API data captured, using DOM extraction")
                all_jobs = await self._extract_from_dom(page)

            # ── Pagination: check for more pages ────────────
            page_num = 2
            max_pages = 10
            while page_num <= max_pages:
                try:
                    # Clear previous API captures for this page
                    api_jobs_before = len(api_jobs)

                    next_url = f"{SEARCH_URL}?location=India&page={page_num}"
                    logger.info(f"[spglobal] Loading page {page_num}...")
                    await page.goto(next_url, wait_until="networkidle", timeout=30000)
                    await self._human_delay(1500, 3000)

                    # Check if new API data was captured
                    if len(api_jobs) > api_jobs_before:
                        new_api_data = api_jobs[api_jobs_before:]
                        page_jobs = self._parse_api_jobs(new_api_data)
                    else:
                        page_jobs = await self._extract_from_dom(page)

                    if not page_jobs:
                        logger.info(f"[spglobal] No more jobs on page {page_num}, stopping")
                        break

                    all_jobs.extend(page_jobs)
                    page_num += 1
                except Exception as e:
                    logger.warning(f"[spglobal] Pagination error on page {page_num}: {e}")
                    break

        except Exception as e:
            logger.error(f"[spglobal] Scraping error: {e}")
            raise
        finally:
            await context.close()

        # ── Deduplicate by job_uid ──────────────────────────
        seen = set()
        unique_jobs = []
        for job in all_jobs:
            uid = job.get("job_uid", "")
            if uid and uid not in seen:
                seen.add(uid)
                unique_jobs.append(job)

        logger.info(f"[spglobal] Total unique filtered jobs: {len(unique_jobs)}")
        return unique_jobs

    # ── API response parser ─────────────────────────────────

    def _parse_api_jobs(self, raw_jobs: list[dict]) -> list[dict]:
        """Parse jobs from intercepted JSON API responses."""
        parsed = []
        for item in raw_jobs:
            try:
                title = (
                    item.get("title", "")
                    or item.get("jobTitle", "")
                    or item.get("name", "")
                    or item.get("requisitionTitle", "")
                    or ""
                )
                location = (
                    item.get("location", "")
                    or item.get("locationName", "")
                    or item.get("city", "")
                    or ""
                )
                if isinstance(location, dict):
                    location = location.get("name", "") or location.get("city", "")
                if isinstance(location, list):
                    location = ", ".join(str(loc) for loc in location)

                # Build the job URL
                job_id = (
                    item.get("id", "")
                    or item.get("jobId", "")
                    or item.get("requisitionId", "")
                    or ""
                )
                slug = item.get("slug", "") or item.get("url", "")
                if slug and slug.startswith("http"):
                    job_url = slug
                elif slug:
                    job_url = urljoin(BASE_URL, slug)
                elif job_id:
                    job_url = f"{BASE_URL}/jobs/{job_id}"
                else:
                    job_url = SEARCH_URL

                experience = (
                    item.get("experience", "")
                    or item.get("experienceLevel", "")
                    or ""
                )
                description = (
                    item.get("description", "")
                    or item.get("jobDescription", "")
                    or ""
                )
                posted_date = (
                    item.get("postedDate", "")
                    or item.get("datePosted", "")
                    or item.get("createdDate", "")
                    or ""
                )

                if not title:
                    continue

                # Apply filters
                exp_text = experience or extract_experience(f"{title} {description}")
                if not passes_all_filters(title, location, exp_text, description):
                    continue

                skills = extract_skills_from_text(f"{title} {description}")
                uid = f"spglobal_{job_id}" if job_id else f"spglobal_{hashlib.md5(f'{title}{location}'.encode()).hexdigest()[:12]}"

                parsed.append({
                    "job_uid": uid,
                    "title": title.strip(),
                    "company": "S&P Global",
                    "location": location.strip() if location else "India",
                    "experience": exp_text or "Fresher / Entry Level",
                    "skills": json.dumps(skills),
                    "description": description[:2000] if description else "",
                    "job_url": job_url,
                    "posted_date": str(posted_date),
                    "source": "spglobal",
                })
            except Exception as e:
                logger.debug(f"[spglobal] Error parsing API job: {e}")
                continue

        return parsed

    # ── DOM-based extractor ─────────────────────────────────

    async def _extract_from_dom(self, page: Page) -> list[dict]:
        """Extract job listings directly from the rendered DOM."""
        jobs = []

        # Try multiple possible selectors for job cards
        selectors = [
            "a[href*='/jobs/']",
            ".job-listing",
            ".job-card",
            "[data-job-id]",
            ".position-card",
            ".search-result",
            "article",
            ".card",
            "tr[data-url]",
            "li.job-item",
        ]

        job_elements = []
        for sel in selectors:
            elements = await page.query_selector_all(sel)
            if elements and len(elements) > 1:
                logger.info(f"[spglobal] Found {len(elements)} elements with selector: {sel}")
                job_elements = elements
                break

        if not job_elements:
            # Last resort: extract all links to /jobs/ pages
            logger.info("[spglobal] Using link-based extraction")
            job_elements = await page.query_selector_all("a[href*='/jobs/']")

        for el in job_elements:
            try:
                # Try to get title from various child elements
                title = ""
                for title_sel in ["h2", "h3", "h4", ".title", ".job-title", "[class*='title']"]:
                    title_el = await el.query_selector(title_sel)
                    if title_el:
                        title = (await title_el.inner_text()).strip()
                        break
                if not title:
                    title = (await el.inner_text()).strip()
                    # If the text is too long, it's not a title
                    if len(title) > 200:
                        title = title[:100].split("\n")[0].strip()

                # Get location
                location = ""
                for loc_sel in [".location", "[class*='location']", ".city", "span.meta"]:
                    loc_el = await el.query_selector(loc_sel)
                    if loc_el:
                        location = (await loc_el.inner_text()).strip()
                        break

                # Get URL
                href = await el.get_attribute("href") or ""
                if not href:
                    link_el = await el.query_selector("a")
                    if link_el:
                        href = await link_el.get_attribute("href") or ""

                job_url = urljoin(BASE_URL, href) if href else SEARCH_URL

                if not title or len(title) < 3:
                    continue

                # Apply filters
                if not passes_all_filters(title, location or "India", "", ""):
                    continue

                uid = f"spglobal_{hashlib.md5(f'{title}{location}{href}'.encode()).hexdigest()[:12]}"
                skills = extract_skills_from_text(title)

                jobs.append({
                    "job_uid": uid,
                    "title": title,
                    "company": "S&P Global",
                    "location": location or "India",
                    "experience": extract_experience(title) or "Fresher / Entry Level",
                    "skills": json.dumps(skills),
                    "description": "",
                    "job_url": job_url,
                    "posted_date": "",
                    "source": "spglobal",
                })
            except Exception as e:
                logger.debug(f"[spglobal] DOM extraction error for element: {e}")
                continue

        return jobs
