from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from bot.keyboards.inline import main_menu_keyboard
from bot.keyboards.reply import persistent_keyboard
from config import settings

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, db_user: dict, **kwargs) -> None:
    """Handle /start command — welcome flow."""
    if not message.from_user:
        return

    credits = db_user["credits"] if db_user else settings.free_credits

    welcome_text = (
        "🎨 <b>JinerAutoBot — AI Image Studio</b>\n\n"
        "Tao anh AI chat luong cao trong vai giay!\n\n"
        f"✨ Ban co <b>{credits} credit</b> de trai nghiem!\n\n"
        "Chon chuc nang ben duoi:"
    )

    await message.answer(
        welcome_text,
        reply_markup=main_menu_keyboard(),
        parse_mode="HTML",
    )
    # Also send persistent reply keyboard
    await message.answer(
        "⌨️ Quick actions:",
        reply_markup=persistent_keyboard(),
    )
