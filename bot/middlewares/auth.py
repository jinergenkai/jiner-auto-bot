import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from config import settings
from db.supabase_client import SupabaseClient

logger = logging.getLogger(__name__)


class AuthMiddleware(BaseMiddleware):
    """Auto-register users and check bans on every update."""

    def __init__(self, db: SupabaseClient) -> None:
        self.db = db
        super().__init__()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        # Extract user from event
        if isinstance(event, Message):
            user = event.from_user
        elif isinstance(event, CallbackQuery):
            user = event.from_user
        else:
            return await handler(event, data)

        if not user:
            return

        # Auto-register new users
        db_user = await self.db.get_user(user.id)
        if not db_user:
            db_user = await self.db.create_user(
                telegram_id=user.id,
                username=user.username,
                first_name=user.first_name,
                credits=settings.free_credits,
            )
            logger.info("New user registered: %s (ID: %d)", user.username, user.id)

        # Check ban
        if db_user and db_user.get("is_banned", False):
            if isinstance(event, Message):
                await event.reply("🚫 Tai khoan bi khoa.")
            return

        # Inject user data into handler context
        data["db_user"] = db_user
        data["is_admin"] = user.id in settings.admin_telegram_ids

        return await handler(event, data)
