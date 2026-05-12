from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


def persistent_keyboard() -> ReplyKeyboardMarkup:
    """Persistent reply keyboard shown below input field."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="🎨 Tao anh"),
                KeyboardButton(text="✏️ Edit"),
                KeyboardButton(text="💎 Balance"),
            ],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )
