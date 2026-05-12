from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from bot.keyboards.inline import settings_keyboard

router = Router()


@router.message(Command("settings"))
async def cmd_settings(message: Message, db_user: dict, **kwargs) -> None:
    """Handle /settings — show user settings."""
    # Default settings (could be stored in user's JSONB settings column)
    default_provider = "comfyui"
    default_resolution = "512x512"

    text = "⚙️ <b>Cai dat cua ban:</b>\n\nBam de thay doi."

    await message.answer(
        text,
        reply_markup=settings_keyboard(default_provider, default_resolution),
        parse_mode="HTML",
    )
