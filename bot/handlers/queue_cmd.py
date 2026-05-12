from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from core.queue import JobQueue

router = Router()


@router.message(Command("queue"))
async def cmd_queue(message: Message, queue: JobQueue, **kwargs) -> None:
    """Handle /queue — show queue status."""
    await message.reply(f"📊 Hang doi: {queue.size}/{queue.max_size}")
