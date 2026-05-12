import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import ForceReply, Message

from bot.style_presets import NEGATIVE_PROMPT, QUALITY_SUFFIX, STYLE_PRESETS
from config import settings
from core.queue import JobQueue
from db.supabase_client import SupabaseClient

logger = logging.getLogger(__name__)
router = Router()


@router.message(Command("gen"))
async def cmd_gen(message: Message, db_user: dict, **kwargs) -> None:
    """Handle /gen <prompt> — local ComfyUI generation."""
    if not message.from_user or not message.text:
        return

    # Extract prompt from command
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply(
            "✏️ Nhap prompt mo ta anh ban muon tao:",
            reply_markup=ForceReply(
                selective=True,
                input_field_placeholder="Vi du: a cute cat wearing armor...",
            ),
        )
        return

    prompt = parts[1].strip()
    await _process_gen(message, db_user, prompt, provider="comfyui", **kwargs)


@router.message(F.text == "🎨 Tao anh")
async def btn_gen(message: Message, **kwargs) -> None:
    """Handle reply keyboard button for gen."""
    await message.reply(
        "✏️ Nhap prompt mo ta anh ban muon tao:\n(Hoac dung /gen <prompt>)",
        reply_markup=ForceReply(
            selective=True,
            input_field_placeholder="Vi du: a cute cat wearing armor...",
        ),
    )


async def _process_gen(
    message: Message,
    db_user: dict,
    prompt: str,
    provider: str = "comfyui",
    style_key: str | None = None,
    **kwargs,
) -> None:
    """Common gen processing logic for both /gen and /genapi."""
    if not message.from_user:
        return

    db: SupabaseClient | None = kwargs.get("db")
    queue: JobQueue | None = kwargs.get("queue")
    telegram_id = message.from_user.id

    # Check credits
    if db_user["credits"] < 1:
        await message.reply("💎 Ban het credit! Lien he admin de nap them.")
        return

    # Check pending job (only for queue-based providers)
    if provider == "comfyui" and queue:
        if queue.has_pending_job(telegram_id):
            await message.reply("⏳ Ban dang co 1 job trong hang doi. Vui long doi.")
            return

        if queue.is_full:
            await message.reply(
                f"📊 Hang doi day ({queue.size}/{queue.max_size}). Vui long thu lai sau."
            )
            return

    # Build full prompt with quality suffix and style
    full_prompt = prompt + QUALITY_SUFFIX
    negative_prompt = NEGATIVE_PROMPT

    if style_key and style_key in STYLE_PRESETS:
        style = STYLE_PRESETS[style_key]
        full_prompt = prompt + style["prompt_suffix"]
        negative_prompt = style["negative"]

    # Parse resolution
    resolution = settings.default_resolution
    try:
        width, height = map(int, resolution.split("x"))
    except ValueError:
        width, height = 512, 512

    # Create job in DB
    if db:
        job_record = await db.create_job(
            telegram_id=telegram_id,
            provider=provider,
            command="gen" if provider == "comfyui" else "genapi",
            input_prompt=prompt,
            style_preset=style_key,
            credits_cost=1,
        )
        job_id = job_record["id"] if job_record else "unknown"
    else:
        job_id = "unknown"

    # Build job dict for queue
    job = {
        "job_id": job_id,
        "telegram_id": telegram_id,
        "chat_id": message.chat.id,
        "username": message.from_user.username or "",
        "provider": provider,
        "command": "gen" if provider == "comfyui" else "genapi",
        "prompt": prompt,
        "full_prompt": full_prompt,
        "negative_prompt": negative_prompt,
        "width": width,
        "height": height,
        "style_preset": style_key,
        "credits_cost": 1,
    }

    if queue:
        enqueued = await queue.enqueue(job)
        if enqueued:
            pos = queue.size
            await message.reply(
                f"⏳ Dang xu ly... Vi tri: {pos}/{queue.max_size}\n"
                f"🖥️ Provider: {provider}"
            )
        else:
            await message.reply("❌ Khong the them vao hang doi. Thu lai sau.")
    else:
        await message.reply("❌ Queue not available.")
