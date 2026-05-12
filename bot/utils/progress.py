import logging
from typing import Optional

from aiogram import Bot

logger = logging.getLogger(__name__)


class ProgressMessage:
    """Helper to send and edit a single progress message."""

    def __init__(self, bot: Bot, chat_id: int) -> None:
        self.bot = bot
        self.chat_id = chat_id
        self.message_id: Optional[int] = None

    async def start(self, text: str = "⏳ Dang xu ly...") -> None:
        """Send initial progress message."""
        msg = await self.bot.send_message(self.chat_id, text)
        self.message_id = msg.message_id

    async def update(self, text: str) -> None:
        """Edit the progress message text."""
        if self.message_id:
            try:
                await self.bot.edit_message_text(
                    text=text,
                    chat_id=self.chat_id,
                    message_id=self.message_id,
                )
            except Exception:
                pass  # Message not modified (same text) — ignore

    async def finish(self, text: str) -> None:
        """Final update to the progress message."""
        await self.update(text)
