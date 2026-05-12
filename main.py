import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from bot.handlers import (
    admin,
    balance,
    callbacks,
    edit,
    gen,
    genapi,
    help,
    history,
    settings_cmd,
    start,
    style,
)
from bot.handlers.queue_cmd import router as queue_router
from bot.middlewares.auth import AuthMiddleware
from config import settings
from core.jobs import worker
from core.queue import JobQueue
from db.supabase_client import SupabaseClient
from providers.comfyui import ComfyUIProvider
from providers.gemini_image import GeminiImageProvider

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    """Bot entry point."""
    # Init bot
    bot = Bot(
        token=settings.telegram_bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    # Init services
    db = SupabaseClient(settings.supabase_url, settings.supabase_key)
    queue = JobQueue(max_size=settings.max_queue_size)

    # Providers
    providers: dict = {
        "comfyui": ComfyUIProvider(settings.comfyui_host, settings.comfyui_ws_host),
    }
    if settings.gemini_api_key:
        providers["gemini"] = GeminiImageProvider(
            settings.gemini_api_key, settings.gemini_model
        )

    # Register middleware
    dp.message.middleware(AuthMiddleware(db))
    dp.callback_query.middleware(AuthMiddleware(db))

    # Register handlers (order matters — more specific first)
    dp.include_router(start.router)
    dp.include_router(gen.router)
    dp.include_router(genapi.router)
    dp.include_router(edit.router)
    dp.include_router(style.router)
    dp.include_router(balance.router)
    dp.include_router(history.router)
    dp.include_router(help.router)
    dp.include_router(settings_cmd.router)
    dp.include_router(queue_router)
    dp.include_router(admin.router)
    dp.include_router(callbacks.router)  # Catch-all callbacks last

    # Inject shared deps into dispatcher workflow data
    # These become available as handler kwargs automatically
    dp["db"] = db
    dp["queue"] = queue
    dp["providers"] = providers

    # Start background worker
    asyncio.create_task(
        worker(queue, bot, providers, db, settings.admin_log_chat_id)
    )

    # Start polling
    logger.info("🚀 JinerAutoBot started!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
