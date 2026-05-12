from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()

HELP_TEXT = (
    "❓ <b>Huong dan su dung JinerAutoBot</b>\n\n"
    "🎨 <b>Tao anh:</b>\n"
    "  /gen &lt;prompt&gt; — Tao bang Local GPU\n"
    "  /genapi &lt;prompt&gt; — Tao bang Nano Banana AI\n\n"
    "✏️ <b>Chinh sua:</b>\n"
    "  /edit — Chinh sua anh co san\n\n"
    "🎭 <b>Style:</b>\n"
    "  /style — Chon phong cach\n\n"
    "💎 <b>Credit:</b>\n"
    "  /balance — Xem credit\n"
    "  /history — Lich su gen anh\n\n"
    "⚙️ <b>Khac:</b>\n"
    "  /settings — Cai dat\n"
    "  /queue — Xem hang doi\n\n"
    "💡 <b>Tips:</b>\n"
    "• Prompt cang chi tiet, anh cang dep\n"
    "• Dung tieng Anh cho prompt tot nhat\n"
    "• Them style keywords: cinematic, anime, realistic..."
)


@router.message(Command("help"))
async def cmd_help(message: Message, **kwargs) -> None:
    """Handle /help — show usage guide."""
    await message.answer(HELP_TEXT, parse_mode="HTML")
