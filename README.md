# 🚀 India Fresher Tech Job Tracker

Automated job monitoring platform that tracks **India-based fresher & entry-level tech jobs** from S&P Global and Lenovo — with a beautiful web dashboard and instant Telegram alerts.

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-teal?logo=fastapi)
![Playwright](https://img.shields.io/badge/Playwright-1.49-green?logo=playwright)
![License](https://img.shields.io/badge/License-MIT-yellow)

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| **🔍 Auto Scraping** | Scrapes S&P Global & Lenovo every 30 minutes |
| **🎓 Fresher Filter** | Only 0–2 years / entry-level / associate roles |
| **🇮🇳 India Only** | Filters for Bangalore, Hyderabad, Pune, Chennai, etc. |
| **💻 Tech Roles** | Software Engineer, Data Scientist, AI/ML, DevOps, etc. |
| **📱 Telegram Alerts** | Instant notifications for new job postings |
| **🌐 Web Dashboard** | Beautiful dark-themed responsive UI |
| **🔎 Search & Filter** | Search by title, company, skills, city |
| **📊 Live Stats** | Total jobs, trending skills, per-company counts |
| **🛡 Anti-Blocking** | User-agent rotation, delays, resource blocking |
| **♻️ Deduplication** | No duplicate jobs or Telegram alerts |

---

## 📁 Project Structure

```
Tracker/
├── app/
│   ├── main.py               # FastAPI entry point
│   ├── config.py              # Environment configuration
│   ├── database.py            # Async SQLAlchemy setup
│   ├── models.py              # Job & ScrapeLog ORM models
│   ├── schemas.py             # Pydantic request/response schemas
│   ├── routers/
│   │   └── jobs.py            # REST API endpoints
│   ├── scrapers/
│   │   ├── base.py            # Base scraper (Playwright lifecycle)
│   │   ├── spglobal.py        # S&P Global scraper
│   │   └── lenovo.py          # Lenovo scraper
│   ├── services/
│   │   ├── job_service.py     # Database CRUD operations
│   │   ├── telegram.py        # Telegram Bot notifications
│   │   └── scheduler.py       # APScheduler background jobs
│   ├── utils/
│   │   ├── filters.py         # Experience/keyword/location filters
│   │   └── logger.py          # Structured logging
│   └── static/
│       ├── index.html          # Dashboard HTML
│       ├── css/styles.css      # Glassmorphism dark theme
│       └── js/app.js           # Frontend JavaScript
├── requirements.txt
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── Procfile
└── README.md
```

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.11+**
- **pip** or **pipenv**

### 1. Clone & Install

```bash
git clone <your-repo-url>
cd Tracker

# Create virtual environment
python -m venv venv

# Activate it
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Install Playwright browser
playwright install chromium
```

### 2. Configure Environment

```bash
# Copy the template
cp .env.example .env

# Edit .env with your Telegram credentials
```

### 3. Set Up Telegram Bot

1. Open Telegram and search for **@BotFather**
2. Send `/newbot` and follow the prompts
3. Copy the **Bot Token** → paste into `.env` as `TELEGRAM_BOT_TOKEN`
4. Search for **@userinfobot** or **@getmyid_bot**
5. Send `/start` to get your **Chat ID** → paste into `.env` as `TELEGRAM_CHAT_ID`
6. **Important:** Send any message to your bot first so it can message you back

### 4. Run the Application

```bash
# Development mode (with auto-reload)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Or simply:
python -m app.main
```

### 5. Open Dashboard

Visit **http://localhost:8000** in your browser.

The system will automatically:
- ✅ Create the database
- ✅ Start the background scheduler
- ✅ Run the first scrape after 10 seconds
- ✅ Continue scraping every 30 minutes

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/jobs` | List jobs (paginated, filterable) |
| `GET` | `/api/jobs/stats` | Dashboard statistics |
| `POST` | `/api/scrape` | Trigger manual scrape |
| `GET` | `/api/scrape/status` | Scrape status |
| `POST` | `/api/telegram/test` | Send test Telegram message |
| `GET` | `/health` | Health check |
| `GET` | `/docs` | Swagger API documentation |

### Query Parameters for `/api/jobs`

| Param | Type | Description |
|-------|------|-------------|
| `page` | int | Page number (default: 1) |
| `per_page` | int | Items per page (default: 20, max: 100) |
| `search` | string | Search in title, skills, description |
| `company` | string | Filter by company name |
| `location` | string | Filter by city/location |
| `source` | string | Filter by source: `spglobal` or `lenovo` |

---

## 🐳 Docker Deployment

```bash
# Build and run
docker-compose up -d

# View logs
docker-compose logs -f jobtracker
```

---

## ☁️ Cloud Deployment

### Render

1. Push code to GitHub
2. Create a new **Web Service** on [Render](https://render.com)
3. Connect your repository
4. Set **Build Command:** `pip install -r requirements.txt && playwright install chromium && playwright install-deps chromium`
5. Set **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
6. Add environment variables from `.env.example`

### Railway

1. Push code to GitHub
2. Create a new project on [Railway](https://railway.app)
3. Connect your repo
4. Add a `Dockerfile` deployment
5. Set environment variables
6. Deploy!

### GitHub Actions (Scheduled Scraping)

Create `.github/workflows/scrape.yml`:

```yaml
name: Scheduled Scrape
on:
  schedule:
    - cron: '*/30 * * * *'  # Every 30 minutes
  workflow_dispatch:

jobs:
  scrape:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install -r requirements.txt
      - run: playwright install chromium && playwright install-deps chromium
      - run: python -c "import asyncio; from app.services.scheduler import run_all_scrapers; asyncio.run(run_all_scrapers())"
        env:
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
```

---

## 🔔 Telegram Alert Format

```
🚀 New Fresher Tech Job Alert!
━━━━━━━━━━━━━━━━━━━━━━━━━━

🏢 Company: S&P Global
💼 Role: Associate Software Engineer
📍 Location: Hyderabad, India
🧠 Experience: 0-2 Years
🛠 Skills: python, java, sql, aws

🔗 Apply Here: https://careers.spglobal.com/jobs/12345

━━━━━━━━━━━━━━━━━━━━━━━━━━
```

---

## ⚙️ Configuration

| Environment Variable | Default | Description |
|---------------------|---------|-------------|
| `TELEGRAM_BOT_TOKEN` | — | Telegram bot token from @BotFather |
| `TELEGRAM_CHAT_ID` | — | Your Telegram chat/group ID |
| `DATABASE_URL` | `sqlite+aiosqlite:///./data/jobs.db` | Database connection string |
| `SCRAPE_INTERVAL_MINUTES` | `30` | Scraping frequency |
| `HEADLESS_BROWSER` | `true` | Run browser headlessly |
| `LOG_LEVEL` | `INFO` | Logging level |
| `APP_HOST` | `0.0.0.0` | Server host |
| `APP_PORT` | `8000` | Server port |

---

## 🛠 Tech Stack

- **Backend:** FastAPI + Uvicorn
- **Scraping:** Playwright (headless Chromium)
- **Database:** SQLite (dev) / PostgreSQL (prod)
- **ORM:** SQLAlchemy 2.0 (async)
- **Scheduling:** APScheduler
- **Notifications:** Telegram Bot API
- **Frontend:** Vanilla HTML/CSS/JS with glassmorphism design
- **Deployment:** Docker, Render, Railway

---

## 📜 License

MIT License — free for personal and commercial use.
