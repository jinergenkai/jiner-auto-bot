from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from db.supabase_client import SupabaseClient

router = Router()


@router.message(Command("balance"))
async def cmd_balance(message: Message, db_user: dict, db: SupabaseClient, **kwargs) -> None:
    """Handle /balance — show credit balance."""
    await _show_balance(message, db_user, db)


@router.message(F.text == "💎 Balance")
async def btn_balance(message: Message, db_user: dict, db: SupabaseClient, **kwargs) -> None:
    """Handle reply keyboard button for balance."""
    await _show_balance(message, db_user, db)


async def _show_balance(message: Message, db_user: dict, db: SupabaseClient) -> None:
    """Show user credit balance."""
    credits = db_user.get("credits", 0)
    created = db_user.get("created_at", "N/A")
    if isinstance(created, str) and len(created) > 10:
        created = created[:10]

    spent = 0
    if message.from_user:
        txs = await db.get_transactions(message.from_user.id, limit=100)
        spent = sum(abs(t["amount"]) for t in txs if t["type"] == "spend")

    text = (
        f"💎 Credit cua ban: <b>{credits}</b>\n"
        f"📊 Da dung: {spent}\n"
        f"📅 Tham gia: {created}"
    )

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="💰 Nap them", callback_data="topup"),
                InlineKeyboardButton(text="📋 Lich su", callback_data="menu:history"),
            ]
        ]
    )

    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")
