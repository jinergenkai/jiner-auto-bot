import logging
import time

from aiogram import Bot
from aiogram.types import BufferedInputFile

from bot.keyboards.inline import post_gen_keyboard
from bot.utils.progress import ProgressMessage
from core.queue import JobQueue
from db.supabase_client import SupabaseClient

logger = logging.getLogger(__name__)


async def log_admin(bot: Bot, chat_id: int, text: str) -> None:
    """Send log message to admin Telegram group."""
    if not chat_id:
        return
    try:
        await bot.send_message(chat_id, text, parse_mode="HTML")
    except Exception:
        pass


async def worker(
    queue: JobQueue,
    bot: Bot,
    providers: dict,
    db: SupabaseClient,
    admin_log_chat_id: int = 0,
) -> None:
    """Background worker that processes jobs from the queue."""
    logger.info("Worker started")
    while True:
        job = await queue.dequeue()
        progress = ProgressMessage(bot, job["chat_id"])
        try:
            await db.update_job_status(job["job_id"], "processing")
            await progress.start(
                f"🎨 Dang tao anh...\n🖥️ Provider: {job['provider']}"
            )

            provider = providers[job["provider"]]
            start_time = time.time()

            if job["command"] == "edit":
                result = await provider.edit(job["input_image"], job["prompt"])
            else:
                result = await provider.generate(
                    prompt=job["full_prompt"],
                    negative_prompt=job.get("negative_prompt", ""),
                    width=job["width"],
                    height=job["height"],
                    style_preset=job.get("style_preset"),
                )

            elapsed_ms = int((time.time() - start_time) * 1000)
            elapsed_s = round(elapsed_ms / 1000, 1)

            if result.success and result.images:
                # Deduct credit
                await db.update_credits(job["telegram_id"], -job.get("credits_cost", 1))
                await db.create_transaction(
                    job["telegram_id"],
                    "spend",
                    -job.get("credits_cost", 1),
                    f"{job['command']} via {job['provider']}",
                )

                # Get updated balance
                user = await db.get_user(job["telegram_id"])
                balance = user["credits"] if user else 0

                # Send preview photo
                photo_msg = await bot.send_photo(
                    chat_id=job["chat_id"],
                    photo=BufferedInputFile(result.images[0], filename="preview.png"),
                    caption=(
                        f"✅ Hoan thanh trong {elapsed_s}s\n"
                        f"💎 Credit con lai: {balance}"
                    ),
                    reply_markup=post_gen_keyboard(job["job_id"]),
                )

                # Save file_id for later download
                file_ids = [photo_msg.photo[-1].file_id] if photo_msg.photo else []
                await db.complete_job(job["job_id"], elapsed_ms, file_ids)

                await progress.finish(
                    f"✅ Hoan thanh trong {elapsed_s}s | 💎 {balance} credit con lai"
                )

                await log_admin(
                    bot,
                    admin_log_chat_id,
                    f"✅ <b>@{job.get('username', 'unknown')}</b> gen thanh cong | "
                    f"{elapsed_s}s | {job['command']} | {job['provider']}",
                )
            else:
                error_msg = result.error or "Unknown error"
                await db.fail_job(job["job_id"], error_msg)
                await progress.finish(f"❌ Loi: {error_msg}\nCredit khong bi tru.")
                await log_admin(
                    bot,
                    admin_log_chat_id,
                    f"❌ Gen fail | {error_msg} | job: {job['job_id'][:8]}",
                )

        except Exception as e:
            logger.exception("Worker error for job %s", job.get("job_id"))
            await db.fail_job(job["job_id"], str(e))
            await progress.finish("❌ Loi he thong. Credit khong bi tru.")
        finally:
            queue.complete(job["telegram_id"])
