import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import ForceReply, Message

from bot.handlers.gen import _process_gen

logger = logging.getLogger(__name__)
router = Router()


@router.message(Command("genapi"))
async def cmd_genapi(message: Message, db_user: dict, **kwargs) -> None:
    """Handle /genapi <prompt> — Nano Banana 2 (Gemini API) generation."""
    if not message.from_user or not message.text:
        return

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply(
            "✏️ Nhap prompt mo ta anh ban muon tao (Nano Banana AI):",
            reply_markup=ForceReply(
                selective=True,
                input_field_placeholder="Vi du: professional product photo of sneakers...",
            ),
        )
        return

    prompt = parts[1].strip()
    await _process_gen(message, db_user, prompt, provider="gemini", **kwargs)
