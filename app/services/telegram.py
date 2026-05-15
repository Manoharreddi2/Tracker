"""
Telegram notification service — sends alerts for newly detected fresher tech jobs.
"""

import httpx
from typing import Optional

from app.config import get_settings
from app.models import Job
from app.utils.logger import setup_logger

settings = get_settings()
logger = setup_logger("service.telegram")

TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"


def _format_message(job: Job) -> str:
    """Format a job into the Telegram notification message."""
    import json

    skills_list = []
    try:
        skills_list = json.loads(job.skills) if job.skills else []
    except (json.JSONDecodeError, TypeError):
        pass

    skills_str = ", ".join(skills_list[:8]) if skills_list else "Not specified"

    message = (
        "🚀 *New Fresher Tech Job Alert\\!*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🏢 *Company:* {_escape_md(job.company)}\n"
        f"💼 *Role:* {_escape_md(job.title)}\n"
        f"📍 *Location:* {_escape_md(job.location)}\n"
        f"🧠 *Experience:* {_escape_md(job.experience)}\n"
        f"🛠 *Skills:* {_escape_md(skills_str)}\n"
    )

    if job.posted_date:
        message += f"📅 *Posted:* {_escape_md(job.posted_date)}\n"

    message += f"\n🔗 [Apply Here]({_escape_md(job.job_url)})\n"
    message += "\n━━━━━━━━━━━━━━━━━━━━━━━━━━"

    return message


def _escape_md(text: str) -> str:
    """Escape special characters for Telegram MarkdownV2."""
    special_chars = r"_*[]()~`>#+-=|{}.!"
    escaped = ""
    for char in str(text):
        if char in special_chars:
            escaped += f"\\{char}"
        else:
            escaped += char
    return escaped


async def send_telegram_notification(job: Job) -> bool:
    """
    Send a single job notification to Telegram.

    Returns True if the message was sent successfully.
    """
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        logger.warning("Telegram credentials not configured — skipping notification")
        return False

    url = TELEGRAM_API.format(token=settings.telegram_bot_token)
    message = _format_message(job)

    payload = {
        "chat_id": settings.telegram_chat_id,
        "text": message,
        "parse_mode": "MarkdownV2",
        "disable_web_page_preview": False,
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, json=payload)
            if response.status_code == 200:
                logger.info(f"✅ Telegram notification sent: {job.title}")
                return True
            else:
                logger.error(
                    f"❌ Telegram API error {response.status_code}: {response.text}"
                )
                return False
    except Exception as e:
        logger.error(f"❌ Telegram send failed: {e}")
        return False


async def send_batch_notifications(jobs: list[Job]) -> list[int]:
    """
    Send Telegram notifications for a batch of jobs.

    Returns list of job IDs that were successfully notified.
    """
    if not jobs:
        return []

    notified_ids = []
    for job in jobs:
        success = await send_telegram_notification(job)
        if success:
            notified_ids.append(job.id)

        # Rate limiting: Telegram allows ~30 messages/second
        # Being conservative with 1 message per 1.5 seconds
        import asyncio
        await asyncio.sleep(1.5)

    logger.info(f"Telegram batch complete: {len(notified_ids)}/{len(jobs)} sent")
    return notified_ids


async def send_test_message() -> bool:
    """Send a test message to verify Telegram configuration."""
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        return False

    url = TELEGRAM_API.format(token=settings.telegram_bot_token)
    payload = {
        "chat_id": settings.telegram_chat_id,
        "text": (
            "✅ *India Fresher Job Tracker*\n\n"
            "Bot is connected and working\\!\n"
            "You'll receive alerts for new fresher tech jobs from:\n"
            "• S\\&P Global\n"
            "• Lenovo"
        ),
        "parse_mode": "MarkdownV2",
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, json=payload)
            return response.status_code == 200
    except Exception:
        return False
