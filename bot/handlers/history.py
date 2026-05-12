import math

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from bot.keyboards.inline import history_pagination_keyboard
from bot.utils.formatting import truncate
from db.supabase_client import SupabaseClient

router = Router()

ITEMS_PER_PAGE = 10


@router.message(Command("history"))
async def cmd_history(message: Message, db_user: dict, db: SupabaseClient, **kwargs) -> None:
    """Handle /history — show job history."""
    await show_history_page(message, db_user, db, page=1)


async def show_history_page(
    message: Message, db_user: dict, db: SupabaseClient, page: int = 1
) -> None:
    """Show a page of job history."""
    if not message.from_user:
        return

    telegram_id = message.from_user.id
    total = await db.get_user_jobs_count(telegram_id)
    total_pages = max(1, math.ceil(total / ITEMS_PER_PAGE))
    page = max(1, min(page, total_pages))

    offset = (page - 1) * ITEMS_PER_PAGE
    jobs = await db.get_user_jobs(telegram_id, limit=ITEMS_PER_PAGE, offset=offset)

    if not jobs:
        await message.answer("📋 Chua co job nao.")
        return

    lines = [f"📋 <b>{total} job gan nhat:</b>\n"]
    for i, job in enumerate(jobs, start=offset + 1):
        status = "✅" if job["status"] == "completed" else "❌"
        prompt = truncate(job.get("input_prompt") or "N/A", 30)
        elapsed = ""
        if job.get("processing_time_ms"):
            elapsed = f" — {round(job['processing_time_ms'] / 1000, 1)}s"
        style = f" — {job['style_preset']}" if job.get("style_preset") else ""
        lines.append(f'{i}. {status} /{job["command"]} "{prompt}"{elapsed}{style}')

    text = "\n".join(lines)
    keyboard = history_pagination_keyboard(page, total_pages) if total_pages > 1 else None

    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")
