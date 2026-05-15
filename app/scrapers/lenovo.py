"""
Lenovo Careers Scraper.

Target: https://jobs.lenovo.com/
Strategy:
  1. Navigate to the Lenovo job search page with India country filter.
  2. Intercept XHR/fetch responses for structured job data.
  3. Fall back to DOM extraction if API interception fails.
  4. Handle pagination across all result pages.
"""

import json
import hashlib
from urllib.parse import urljoin

from playwright.async_api import Page, Response

from app.scrapers.base import BaseScraper
from app.utils.logger import setup_logger
from app.utils.filters import passes_all_filters, extract_experience, extract_skills_from_text

logger = setup_logger("scraper.lenovo")

BASE_URL = "https://jobs.lenovo.com"
SEARCH_URL = f"{BASE_URL}/en_US/careers/SearchJobs/"

# Lenovo uses iCIMS — country code for India is typically 15553
# Search with multiple records per page for efficiency
INDIA_SEARCH_URL = f"{SEARCH_URL}?3=15553&3_format=6384&listFilterMode=1&jobRecordsPerPage=50"


class LenovoScraper(BaseScraper):
    """Scrapes India-based tech jobs from Lenovo Careers (iCIMS platform)."""

    @property
    def source_name(self) -> str:
        return "lenovo"

    async def scrape(self) -> list[dict]:
        context = await self._new_context(self._browser)
        page = await context.new_page()

        all_jobs: list[dict] = []
        api_jobs: list[dict] = []

        # ── Intercept API responses ─────────────────────────
        async def on_response(response: Response):
            try:
                url = response.url.lower()
                ct = response.headers.get("content-type", "")
                if "json" in ct and ("job" in url or "search" in url or "career" in url):
                    data = await response.json()
                    if isinstance(data, dict):
                        jobs_data = (
                            data.get("jobs", [])
                            or data.get("requisitionList", [])
                            or data.get("results", [])
                            or data.get("data", [])
                            or data.get("positions", [])
                            or data.get("items", [])
                            or data.get("jobList", [])
                        )
                        if isinstance(jobs_data, list) and len(jobs_data) > 0:
                            logger.info(
                                f"[lenovo] Captured API response: {response.url} ({len(jobs_data)} items)"
                            )
                            api_jobs.extend(jobs_data)
                    elif isinstance(data, list) and len(data) > 0:
                        api_jobs.extend(data)
            except Exception:
                pass

        page.on("response", on_response)

        try:
            # ── Navigate to India jobs ──────────────────────
            logger.info("[lenovo] Navigating to India job search...")
            await page.goto(
                INDIA_SEARCH_URL,
                wait_until="networkidle",
                timeout=45000,
            )
            await self._human_delay(2000, 4000)

            # ── Handle cookie consent banner ────────────────
            try:
                cookie_btn = await page.query_selector(
                    "button:has-text('Accept'), button:has-text('agree'), #onetrust-accept-btn-handler"
                )
                if cookie_btn:
                    await cookie_btn.click()
                    await self._human_delay(500, 1000)
            except Exception:
                pass

            # ── Process API data or fall back to DOM ────────
            if api_jobs:
                logger.info(f"[lenovo] Processing {len(api_jobs)} jobs from API")
                all_jobs = self._parse_api_jobs(api_jobs)
            else:
                logger.info("[lenovo] No API data captured, using DOM extraction")
                all_jobs = await self._extract_from_dom(page)

            # ── Pagination ──────────────────────────────────
            page_num = 2
            max_pages = 10
            while page_num <= max_pages:
                try:
                    # Check for next page button
                    next_btn = await page.query_selector(
                        "a.next, a[aria-label='Next'], .pagination-next, "
                        "a:has-text('Next'), a:has-text('»'), [class*='next-page']"
                    )

                    if not next_btn:
                        # Try URL-based pagination
                        paginated_url = f"{INDIA_SEARCH_URL}&jobOffset={50 * (page_num - 1)}"
                        api_jobs_before = len(api_jobs)
                        await page.goto(paginated_url, wait_until="networkidle", timeout=30000)
                        await self._human_delay(1500, 3000)

                        if len(api_jobs) > api_jobs_before:
                            new_api = api_jobs[api_jobs_before:]
                            page_jobs = self._parse_api_jobs(new_api)
                        else:
                            page_jobs = await self._extract_from_dom(page)

                        if not page_jobs:
                            break
                        all_jobs.extend(page_jobs)
                    else:
                        api_jobs_before = len(api_jobs)
                        await next_btn.click()
                        await page.wait_for_load_state("networkidle", timeout=15000)
                        await self._human_delay(1500, 3000)

                        if len(api_jobs) > api_jobs_before:
                            new_api = api_jobs[api_jobs_before:]
                            page_jobs = self._parse_api_jobs(new_api)
                        else:
                            page_jobs = await self._extract_from_dom(page)

                        if not page_jobs:
                            break
                        all_jobs.extend(page_jobs)

                    page_num += 1
                except Exception as e:
                    logger.warning(f"[lenovo] Pagination error on page {page_num}: {e}")
                    break

        except Exception as e:
            logger.error(f"[lenovo] Scraping error: {e}")
            raise
        finally:
            await context.close()

        # ── Deduplicate ─────────────────────────────────────
        seen = set()
        unique_jobs = []
        for job in all_jobs:
            uid = job.get("job_uid", "")
            if uid and uid not in seen:
                seen.add(uid)
                unique_jobs.append(job)

        logger.info(f"[lenovo] Total unique filtered jobs: {len(unique_jobs)}")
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
                    or item.get("formattedAddress", "")
                    or ""
                )
                if isinstance(location, dict):
                    location = location.get("name", "") or location.get("city", "")
                if isinstance(location, list):
                    location = ", ".join(str(loc) for loc in location)

                job_id = (
                    item.get("id", "")
                    or item.get("jobId", "")
                    or item.get("requisitionId", "")
                    or ""
                )
                slug = item.get("slug", "") or item.get("url", "") or item.get("applyUrl", "")
                if slug and slug.startswith("http"):
                    job_url = slug
                elif slug:
                    job_url = urljoin(BASE_URL, slug)
                elif job_id:
                    job_url = f"{BASE_URL}/en_US/careers/JobDetail/{job_id}"
                else:
                    job_url = SEARCH_URL

                experience = item.get("experience", "") or item.get("experienceLevel", "") or ""
                description = item.get("description", "") or item.get("jobDescription", "") or ""
                posted_date = (
                    item.get("postedDate", "")
                    or item.get("datePosted", "")
                    or item.get("createdDate", "")
                    or ""
                )

                if not title:
                    continue

                exp_text = experience or extract_experience(f"{title} {description}")
                if not passes_all_filters(title, location, exp_text, description):
                    continue

                skills = extract_skills_from_text(f"{title} {description}")
                uid = f"lenovo_{job_id}" if job_id else f"lenovo_{hashlib.md5(f'{title}{location}'.encode()).hexdigest()[:12]}"

                parsed.append({
                    "job_uid": uid,
                    "title": title.strip(),
                    "company": "Lenovo",
                    "location": location.strip() if location else "India",
                    "experience": exp_text or "Fresher / Entry Level",
                    "skills": json.dumps(skills),
                    "description": description[:2000] if description else "",
                    "job_url": job_url,
                    "posted_date": str(posted_date),
                    "source": "lenovo",
                })
            except Exception as e:
                logger.debug(f"[lenovo] Error parsing API job: {e}")
                continue
        return parsed

    # ── DOM-based extractor ─────────────────────────────────

    async def _extract_from_dom(self, page: Page) -> list[dict]:
        """Extract job listings from rendered DOM elements."""
        jobs = []

        # iCIMS-specific and general selectors
        selectors = [
            ".iCIMS_JobsTable .row",
            ".job-listing",
            ".job-result",
            "a[href*='JobDetail']",
            "a[href*='/job/']",
            ".position-card",
            ".search-result",
            "tr.job-row",
            ".listSingleColumnItemContent",
            "li[class*='job']",
            ".career-job-item",
        ]

        job_elements = []
        for sel in selectors:
            elements = await page.query_selector_all(sel)
            if elements and len(elements) >= 1:
                logger.info(f"[lenovo] Found {len(elements)} elements with selector: {sel}")
                job_elements = elements
                break

        if not job_elements:
            logger.info("[lenovo] Using link-based extraction")
            job_elements = await page.query_selector_all(
                "a[href*='JobDetail'], a[href*='/job/'], a[href*='SearchJobs']"
            )

        for el in job_elements:
            try:
                # Extract title
                title = ""
                for title_sel in ["h2", "h3", "h4", ".title", ".job-title", "[class*='title']", "span.iCIMS_JobTitle"]:
                    title_el = await el.query_selector(title_sel)
                    if title_el:
                        title = (await title_el.inner_text()).strip()
                        break
                if not title:
                    tag_name = await el.evaluate("el => el.tagName.toLowerCase()")
                    if tag_name == "a":
                        title = (await el.inner_text()).strip()
                    else:
                        # Get first significant text
                        title = (await el.inner_text()).strip()
                        if len(title) > 200:
                            title = title.split("\n")[0].strip()

                # Extract location
                location = ""
                for loc_sel in [".location", "[class*='location']", ".iCIMS_JobLocation", "span.meta", ".city"]:
                    loc_el = await el.query_selector(loc_sel)
                    if loc_el:
                        location = (await loc_el.inner_text()).strip()
                        break

                # Extract URL
                href = await el.get_attribute("href") or ""
                if not href:
                    link_el = await el.query_selector("a")
                    if link_el:
                        href = await link_el.get_attribute("href") or ""

                job_url = urljoin(BASE_URL, href) if href else SEARCH_URL

                if not title or len(title) < 3:
                    continue

                if not passes_all_filters(title, location or "India", "", ""):
                    continue

                uid = f"lenovo_{hashlib.md5(f'{title}{location}{href}'.encode()).hexdigest()[:12]}"
                skills = extract_skills_from_text(title)

                jobs.append({
                    "job_uid": uid,
                    "title": title,
                    "company": "Lenovo",
                    "location": location or "India",
                    "experience": extract_experience(title) or "Fresher / Entry Level",
                    "skills": json.dumps(skills),
                    "description": "",
                    "job_url": job_url,
                    "posted_date": "",
                    "source": "lenovo",
                })
            except Exception as e:
                logger.debug(f"[lenovo] DOM extraction error: {e}")
                continue

        return jobs
