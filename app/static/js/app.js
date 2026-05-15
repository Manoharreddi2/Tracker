/**
 * India Fresher Tech Job Tracker — Frontend Application
 *
 * Handles:
 *  - Fetching jobs & stats from the API
 *  - Rendering job cards, stats, and skill tags
 *  - Search & filter interactions
 *  - Infinite scroll / load more
 *  - Manual scrape triggering
 *  - Toast notifications
 */

(() => {
    "use strict";

    // ═══════════════════════════════════════════════════════
    // STATE
    // ═══════════════════════════════════════════════════════

    const state = {
        jobs: [],
        page: 1,
        perPage: 20,
        totalPages: 0,
        total: 0,
        search: "",
        sourceFilter: null,
        cityFilter: null,
        loading: false,
        initialLoad: true,
    };

    // ═══════════════════════════════════════════════════════
    // DOM REFS
    // ═══════════════════════════════════════════════════════

    const $ = (sel) => document.querySelector(sel);
    const $$ = (sel) => document.querySelectorAll(sel);

    const els = {
        statsTotal: $("#stat-total"),
        statsToday: $("#stat-today"),
        statsSPGlobal: $("#stat-spglobal"),
        statsLenovo: $("#stat-lenovo"),
        searchInput: $("#search-input"),
        filterChips: $$("#filter-chips .chip"),
        skillTags: $("#skill-tags"),
        jobsGrid: $("#jobs-grid"),
        jobsCount: $("#jobs-count"),
        skeletonGrid: $("#skeleton-grid"),
        emptyState: $("#empty-state"),
        loadMore: $("#load-more"),
        btnLoadMore: $("#btn-load-more"),
        btnRefresh: $("#btn-refresh"),
        statusDot: $("#status-dot"),
        lastScraped: $("#last-scraped"),
        toastContainer: $("#toast-container"),
    };

    // ═══════════════════════════════════════════════════════
    // API
    // ═══════════════════════════════════════════════════════

    const API_BASE = "/api";

    async function fetchJSON(url) {
        const res = await fetch(url);
        if (!res.ok) throw new Error(`API error: ${res.status}`);
        return res.json();
    }

    async function fetchStats() {
        try {
            const stats = await fetchJSON(`${API_BASE}/jobs/stats`);
            animateNumber(els.statsTotal, stats.total_jobs);
            animateNumber(els.statsToday, stats.jobs_today);
            animateNumber(els.statsSPGlobal, stats.spglobal_count);
            animateNumber(els.statsLenovo, stats.lenovo_count);
            renderSkillTags(stats.top_skills || []);

            if (stats.last_scraped) {
                const d = new Date(stats.last_scraped);
                els.lastScraped.textContent = `Last scraped: ${d.toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })}`;
            }
        } catch (e) {
            console.error("Stats fetch failed:", e);
        }
    }

    async function fetchJobs(append = false) {
        if (state.loading) return;
        state.loading = true;

        if (!append) {
            state.page = 1;
            els.jobsGrid.innerHTML = "";
            els.skeletonGrid.style.display = "grid";
            els.emptyState.style.display = "none";
        }

        try {
            const params = new URLSearchParams({
                page: state.page,
                per_page: state.perPage,
            });

            if (state.search) params.set("search", state.search);
            if (state.sourceFilter) params.set("source", state.sourceFilter);
            if (state.cityFilter) params.set("location", state.cityFilter);

            const data = await fetchJSON(`${API_BASE}/jobs?${params}`);

            state.total = data.total;
            state.totalPages = data.total_pages;

            if (append) {
                state.jobs = [...state.jobs, ...data.jobs];
            } else {
                state.jobs = data.jobs;
            }

            renderJobs(data.jobs, append);
            updateJobsCount();
            updateLoadMore();
        } catch (e) {
            console.error("Jobs fetch failed:", e);
            if (!append) {
                els.emptyState.style.display = "flex";
                els.emptyState.querySelector("h3").textContent = "Unable to load jobs";
                els.emptyState.querySelector("p").textContent = "The server might still be starting up. Please try again in a moment.";
            }
        } finally {
            state.loading = false;
            state.initialLoad = false;
            els.skeletonGrid.style.display = "none";
        }
    }

    // ═══════════════════════════════════════════════════════
    // RENDERING
    // ═══════════════════════════════════════════════════════

    function renderJobs(jobs, append) {
        if (!jobs.length && !append) {
            els.emptyState.style.display = "flex";
            els.emptyState.querySelector("h3").textContent = "No jobs found";
            els.emptyState.querySelector("p").textContent = "Try adjusting your filters or check back later.";
            return;
        }

        els.emptyState.style.display = "none";

        const fragment = document.createDocumentFragment();
        jobs.forEach((job, idx) => {
            const card = createJobCard(job, idx);
            fragment.appendChild(card);
        });

        if (append) {
            els.jobsGrid.appendChild(fragment);
        } else {
            els.jobsGrid.innerHTML = "";
            els.jobsGrid.appendChild(fragment);
        }
    }

    function createJobCard(job, idx) {
        const card = document.createElement("div");
        card.className = "job-card";
        card.style.animationDelay = `${idx * 0.05}s`;
        card.style.animation = "fadeInUp 0.5s var(--ease) backwards";

        // Parse skills
        let skills = [];
        try {
            skills = JSON.parse(job.skills || "[]");
        } catch { skills = []; }

        // Company badge class
        const sourceClass = job.source === "spglobal" ? "spglobal" : "lenovo";
        const companyLabel = job.source === "spglobal" ? "S&P Global" : "Lenovo";

        // Determine the experience badge text
        const expText = job.experience || "Fresher";

        // Format scraped date
        let dateStr = "";
        if (job.scraped_at) {
            const d = new Date(job.scraped_at);
            dateStr = timeAgo(d);
        } else if (job.posted_date) {
            dateStr = job.posted_date;
        }

        card.innerHTML = `
            <div class="job-card-top">
                <span class="company-badge ${sourceClass}">
                    <span>${companyLabel}</span>
                </span>
                <span class="fresher-badge">🎓 ${escapeHTML(expText)}</span>
            </div>
            <h3 class="job-title">${escapeHTML(job.title)}</h3>
            <div class="job-meta">
                <span class="job-meta-item">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0118 0z"/><circle cx="12" cy="10" r="3"/></svg>
                    ${escapeHTML(job.location)}
                </span>
                <span class="job-meta-item">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="7" width="20" height="14" rx="2" ry="2"/><path d="M16 21V5a2 2 0 00-2-2h-4a2 2 0 00-2 2v16"/></svg>
                    ${escapeHTML(job.company)}
                </span>
            </div>
            ${skills.length > 0 ? `
            <div class="job-skills">
                ${skills.slice(0, 6).map(s => `<span class="job-skill">${escapeHTML(s)}</span>`).join("")}
            </div>` : ""}
            <div class="job-card-bottom">
                <span class="job-date">${dateStr ? `Added ${dateStr}` : ""}</span>
                <a href="${escapeHTML(job.job_url)}" target="_blank" rel="noopener noreferrer" class="btn-apply">
                    Apply
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>
                </a>
            </div>
        `;

        return card;
    }

    function renderSkillTags(skills) {
        if (!skills.length) {
            els.skillTags.innerHTML = '<span style="color:var(--text-muted);font-size:0.85rem;">No skill data yet — jobs will appear after the first scrape.</span>';
            return;
        }
        els.skillTags.innerHTML = skills
            .map(s => `<span class="skill-tag">${escapeHTML(s.name)}<span class="skill-count">${s.count}</span></span>`)
            .join("");
    }

    // ═══════════════════════════════════════════════════════
    // UI HELPERS
    // ═══════════════════════════════════════════════════════

    function updateJobsCount() {
        els.jobsCount.textContent = state.total > 0
            ? `Showing ${state.jobs.length} of ${state.total}`
            : "";
    }

    function updateLoadMore() {
        els.loadMore.style.display = state.page < state.totalPages ? "flex" : "none";
    }

    function animateNumber(el, target) {
        const current = parseInt(el.textContent) || 0;
        if (current === target) { el.textContent = target; return; }

        const duration = 600;
        const start = performance.now();
        const diff = target - current;

        function tick(now) {
            const elapsed = now - start;
            const progress = Math.min(elapsed / duration, 1);
            // Ease out cubic
            const ease = 1 - Math.pow(1 - progress, 3);
            el.textContent = Math.round(current + diff * ease);
            if (progress < 1) requestAnimationFrame(tick);
        }
        requestAnimationFrame(tick);
    }

    function timeAgo(date) {
        const seconds = Math.floor((Date.now() - date.getTime()) / 1000);
        if (seconds < 60) return "just now";
        if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
        if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
        if (seconds < 604800) return `${Math.floor(seconds / 86400)}d ago`;
        return date.toLocaleDateString("en-IN");
    }

    function escapeHTML(str) {
        const div = document.createElement("div");
        div.textContent = str || "";
        return div.innerHTML;
    }

    function showToast(message, type = "info") {
        const toast = document.createElement("div");
        toast.className = `toast ${type}`;
        toast.textContent = message;
        els.toastContainer.appendChild(toast);

        setTimeout(() => {
            toast.style.animation = "toast-out 0.4s var(--ease) forwards";
            setTimeout(() => toast.remove(), 400);
        }, 4000);
    }

    // ═══════════════════════════════════════════════════════
    // EVENT HANDLERS
    // ═══════════════════════════════════════════════════════

    // Search debounce
    let searchTimer;
    els.searchInput.addEventListener("input", (e) => {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => {
            state.search = e.target.value.trim();
            fetchJobs();
        }, 400);
    });

    // Filter chips
    els.filterChips.forEach(chip => {
        chip.addEventListener("click", () => {
            const filter = chip.dataset.filter;
            const city = chip.dataset.city;

            if (filter !== undefined) {
                // Source filter
                $$("[data-filter]").forEach(c => c.classList.remove("active"));
                chip.classList.add("active");
                state.sourceFilter = filter === "all" ? null : filter;

                // Clear city filters
                $$("[data-city]").forEach(c => c.classList.remove("active"));
                state.cityFilter = null;
            } else if (city) {
                // City filter — toggle
                if (chip.classList.contains("active")) {
                    chip.classList.remove("active");
                    state.cityFilter = null;
                } else {
                    $$("[data-city]").forEach(c => c.classList.remove("active"));
                    chip.classList.add("active");
                    state.cityFilter = city;
                }
            }

            fetchJobs();
        });
    });

    // Load more
    els.btnLoadMore.addEventListener("click", () => {
        state.page++;
        fetchJobs(true);
    });

    // Manual scrape
    els.btnRefresh.addEventListener("click", async () => {
        els.btnRefresh.classList.add("loading");
        els.statusDot.classList.add("scraping");

        try {
            const res = await fetch(`${API_BASE}/scrape`, { method: "POST" });
            const data = await res.json();
            showToast(data.message || "Scrape triggered!", "success");
        } catch (e) {
            showToast("Failed to trigger scrape", "error");
        }

        // Reset button after delay
        setTimeout(() => {
            els.btnRefresh.classList.remove("loading");
        }, 2000);

        // Poll for completion
        pollScrapeStatus();
    });

    async function pollScrapeStatus() {
        const poll = setInterval(async () => {
            try {
                const status = await fetchJSON(`${API_BASE}/scrape/status`);
                if (!status.running) {
                    clearInterval(poll);
                    els.statusDot.classList.remove("scraping");
                    showToast("Scrape complete! Refreshing data...", "success");
                    await fetchStats();
                    await fetchJobs();
                }
            } catch {
                clearInterval(poll);
                els.statusDot.classList.remove("scraping");
            }
        }, 5000);

        // Stop polling after 5 minutes max
        setTimeout(() => clearInterval(poll), 300000);
    }

    // ═══════════════════════════════════════════════════════
    // CSS ANIMATION KEYFRAME (injected)
    // ═══════════════════════════════════════════════════════

    const style = document.createElement("style");
    style.textContent = `
        @keyframes fadeInUp {
            from { opacity: 0; transform: translateY(16px); }
            to { opacity: 1; transform: translateY(0); }
        }
    `;
    document.head.appendChild(style);

    // ═══════════════════════════════════════════════════════
    // AUTO-REFRESH
    // ═══════════════════════════════════════════════════════

    // Refresh data every 5 minutes
    setInterval(() => {
        fetchStats();
        if (state.page === 1) fetchJobs();
    }, 300000);

    // ═══════════════════════════════════════════════════════
    // INIT
    // ═══════════════════════════════════════════════════════

    async function init() {
        await fetchStats();
        await fetchJobs();
    }

    // Start when DOM is ready
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();
