from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from bot.keyboards.inline import style_picker_keyboard

router = Router()


@router.message(Command("style"))
async def cmd_style(message: Message, **kwargs) -> None:
    """Handle /style — show style preset picker."""
    await message.answer(
        "🎭 Chon style preset:",
        reply_markup=style_picker_keyboard(),
    )
