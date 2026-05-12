from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.style_presets import STYLE_PRESETS


def main_menu_keyboard() -> InlineKeyboardMarkup:
    """Main menu inline keyboard."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🎨 Tao anh", callback_data="menu:gen"),
                InlineKeyboardButton(text="✏️ Edit anh", callback_data="menu:edit"),
            ],
            [
                InlineKeyboardButton(text="🎭 Style", callback_data="menu:style"),
                InlineKeyboardButton(text="💎 Balance", callback_data="menu:balance"),
            ],
            [
                InlineKeyboardButton(text="❓ Huong dan", callback_data="menu:help"),
                InlineKeyboardButton(text="⚙️ Cai dat", callback_data="menu:settings"),
            ],
        ]
    )


def post_gen_keyboard(job_id: str) -> InlineKeyboardMarkup:
    """Keyboard shown after successful image generation."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📥 Tai ban goc", callback_data=f"download:{job_id}"),
                InlineKeyboardButton(text="🔄 Gen lai", callback_data=f"retry:{job_id}"),
            ],
            [
                InlineKeyboardButton(text="✏️ Edit anh nay", callback_data=f"edit_result:{job_id}"),
                InlineKeyboardButton(text="🎭 Doi style", callback_data=f"restyle:{job_id}"),
            ],
        ]
    )


def style_picker_keyboard() -> InlineKeyboardMarkup:
    """Style preset picker keyboard."""
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for key, preset in STYLE_PRESETS.items():
        row.append(
            InlineKeyboardButton(text=preset["label"], callback_data=f"style:{key}")
        )
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append(
        [InlineKeyboardButton(text="↩️ Quay lai", callback_data="menu:main")]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def history_pagination_keyboard(page: int, total_pages: int) -> InlineKeyboardMarkup:
    """Pagination keyboard for history."""
    buttons: list[InlineKeyboardButton] = []
    if page > 1:
        buttons.append(
            InlineKeyboardButton(text="◀️ Truoc", callback_data=f"page:history:{page - 1}")
        )
    buttons.append(
        InlineKeyboardButton(text=f"Trang {page}/{total_pages}", callback_data="noop")
    )
    if page < total_pages:
        buttons.append(
            InlineKeyboardButton(text="▶️ Sau", callback_data=f"page:history:{page + 1}")
        )
    return InlineKeyboardMarkup(inline_keyboard=[buttons])


def settings_keyboard(
    default_provider: str = "comfyui",
    default_resolution: str = "512x512",
) -> InlineKeyboardMarkup:
    """User settings keyboard with toggles."""
    p_local = "Local GPU ✅" if default_provider == "comfyui" else "Local GPU"
    p_api = "API ✅" if default_provider == "gemini" else "API"

    r512 = "512x512 ✅" if default_resolution == "512x512" else "512x512"
    r768 = "768x768 ✅" if default_resolution == "768x768" else "768x768"
    r1024 = "1024x1024 ✅" if default_resolution == "1024x1024" else "1024x1024"

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=f"🖥️ {p_local}", callback_data="setting:provider:comfyui"),
                InlineKeyboardButton(text=f"☁️ {p_api}", callback_data="setting:provider:gemini"),
            ],
            [
                InlineKeyboardButton(text=f"📐 {r512}", callback_data="setting:resolution:512x512"),
                InlineKeyboardButton(text=f"📐 {r768}", callback_data="setting:resolution:768x768"),
                InlineKeyboardButton(text=f"📐 {r1024}", callback_data="setting:resolution:1024x1024"),
            ],
        ]
    )
