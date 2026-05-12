import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from core.queue import JobQueue
from db.supabase_client import SupabaseClient

logger = logging.getLogger(__name__)
router = Router()


@router.message(Command("admin_stats"))
async def cmd_admin_stats(
    message: Message, is_admin: bool, db: SupabaseClient, **kwargs
) -> None:
    """Handle /admin_stats — dashboard for admins."""
    if not is_admin:
        await message.reply("Khong co quyen.")
        return

    user_count = await db.get_user_count()
    stats = await db.get_jobs_stats()
    credits_spent = await db.get_total_credits_spent()

    text = (
        "📊 <b>Dashboard:</b>\n"
        f"👥 Users: {user_count}\n"
        f"💎 Credits spent: {credits_spent}\n"
        f"🎨 Jobs total: {stats['total']} "
        f"(✅ {stats['completed']} | ❌ {stats['failed']})"
    )
    await message.answer(text, parse_mode="HTML")


@router.message(Command("admin_credit"))
async def cmd_admin_credit(
    message: Message, is_admin: bool, db: SupabaseClient, **kwargs
) -> None:
    """Handle /admin_credit <telegram_id> <amount> — grant credits."""
    if not is_admin:
        await message.reply("Khong co quyen.")
        return

    if not message.text:
        return

    parts = message.text.split()
    if len(parts) < 3:
        await message.reply(
            "Usage: /admin_credit &lt;telegram_id&gt; &lt;amount&gt;", parse_mode="HTML"
        )
        return

    try:
        target_id = int(parts[1])
        amount = int(parts[2])
    except ValueError:
        await message.reply("❌ telegram_id va amount phai la so.")
        return

    user = await db.get_user(target_id)
    if not user:
        await message.reply(f"❌ User {target_id} khong ton tai.")
        return

    await db.update_credits(target_id, amount)
    admin_id = message.from_user.id if message.from_user else "unknown"
    await db.create_transaction(
        target_id, "admin_grant", amount, f"Admin grant by {admin_id}"
    )

    updated = await db.get_user(target_id)
    balance = updated["credits"] if updated else "?"
    await message.reply(f"✅ Da cong {amount} credit cho {target_id}. Balance: {balance}")


@router.message(Command("admin_ban"))
async def cmd_admin_ban(
    message: Message, is_admin: bool, db: SupabaseClient, **kwargs
) -> None:
    """Handle /admin_ban <telegram_id> — ban user."""
    if not is_admin:
        await message.reply("Khong co quyen.")
        return

    if not message.text:
        return

    parts = message.text.split()
    if len(parts) < 2:
        await message.reply("Usage: /admin_ban &lt;telegram_id&gt;", parse_mode="HTML")
        return

    try:
        target_id = int(parts[1])
    except ValueError:
        await message.reply("❌ telegram_id phai la so.")
        return

    await db.set_banned(target_id, True)
    await message.reply(f"🚫 Da ban user {target_id}.")


@router.message(Command("admin_unban"))
async def cmd_admin_unban(
    message: Message, is_admin: bool, db: SupabaseClient, **kwargs
) -> None:
    """Handle /admin_unban <telegram_id> — unban user."""
    if not is_admin:
        await message.reply("Khong co quyen.")
        return

    if not message.text:
        return

    parts = message.text.split()
    if len(parts) < 2:
        await message.reply("Usage: /admin_unban &lt;telegram_id&gt;", parse_mode="HTML")
        return

    try:
        target_id = int(parts[1])
    except ValueError:
        await message.reply("❌ telegram_id phai la so.")
        return

    await db.set_banned(target_id, False)
    await message.reply(f"✅ Da unban user {target_id}.")


@router.message(Command("admin_broadcast"))
async def cmd_admin_broadcast(
    message: Message, is_admin: bool, db: SupabaseClient, **kwargs
) -> None:
    """Handle /admin_broadcast <message> — broadcast to all users."""
    if not is_admin:
        await message.reply("Khong co quyen.")
        return

    if not message.text:
        return

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("Usage: /admin_broadcast &lt;message&gt;", parse_mode="HTML")
        return

    broadcast_text = parts[1]
    bot = message.bot

    users = await db.get_all_users()
    sent = 0
    failed = 0

    for user in users:
        try:
            await bot.send_message(user["telegram_id"], broadcast_text)  # type: ignore[union-attr]
            sent += 1
        except Exception:
            failed += 1

    await message.reply(f"📢 Broadcast hoan thanh: {sent} thanh cong, {failed} that bai.")


@router.message(Command("admin_users"))
async def cmd_admin_users(
    message: Message, is_admin: bool, db: SupabaseClient, **kwargs
) -> None:
    """Handle /admin_users — list all users."""
    if not is_admin:
        await message.reply("Khong co quyen.")
        return

    users = await db.get_all_users()
    if not users:
        await message.reply("Chua co user nao.")
        return

    lines = ["👥 <b>Danh sach users:</b>\n"]
    for u in users[:20]:
        username = u.get("username") or "N/A"
        lines.append(f"• {u['telegram_id']} | @{username} | 💎 {u['credits']}")

    if len(users) > 20:
        lines.append(f"\n... va {len(users) - 20} users khac")

    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("admin_queue"))
async def cmd_admin_queue(
    message: Message, is_admin: bool, queue: JobQueue, **kwargs
) -> None:
    """Handle /admin_queue — show queue status with detail."""
    if not is_admin:
        await message.reply("Khong co quyen.")
        return

    await message.reply(
        f"📊 Queue: {queue.size}/{queue.max_size}\n"
        f"Active users: {len(queue._active_users)}"
    )
