import io
import logging
import time

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, ForceReply, Message

from bot.keyboards.inline import post_gen_keyboard
from db.supabase_client import SupabaseClient

logger = logging.getLogger(__name__)
router = Router()


class EditStates(StatesGroup):
    """FSM states for multi-step image editing flow."""

    waiting_for_image = State()
    waiting_for_prompt = State()


@router.message(Command("edit"))
async def cmd_edit(message: Message, state: FSMContext, **kwargs) -> None:
    """Handle /edit — start image editing flow."""
    await state.set_state(EditStates.waiting_for_image)
    await message.reply("📸 Gui anh ban muon chinh sua:")


@router.message(F.text == "✏️ Edit")
async def btn_edit(message: Message, state: FSMContext, **kwargs) -> None:
    """Handle reply keyboard button for edit."""
    await state.set_state(EditStates.waiting_for_image)
    await message.reply("📸 Gui anh ban muon chinh sua:")


@router.message(EditStates.waiting_for_image, F.photo)
async def receive_edit_image(message: Message, state: FSMContext, **kwargs) -> None:
    """Receive image for editing."""
    if not message.photo:
        return

    file_id = message.photo[-1].file_id
    await state.update_data(edit_image_file_id=file_id)
    await state.set_state(EditStates.waiting_for_prompt)

    await message.reply(
        "✏️ Mo ta chinh sua ban muon:",
        reply_markup=ForceReply(
            selective=True,
            input_field_placeholder="Vi du: doi background thanh bai bien sunset...",
        ),
    )


@router.message(EditStates.waiting_for_prompt, F.text)
async def receive_edit_prompt(
    message: Message,
    state: FSMContext,
    db_user: dict,
    db: SupabaseClient,
    providers: dict,
    **kwargs,
) -> None:
    """Receive edit prompt and process."""
    if not message.from_user or not message.text:
        return

    telegram_id = message.from_user.id

    # Check credits
    if db_user["credits"] < 1:
        await message.reply("💎 Ban het credit! Lien he admin de nap them.")
        await state.clear()
        return

    data = await state.get_data()
    file_id = data.get("edit_image_file_id")
    if not file_id:
        await message.reply("❌ Khong tim thay anh. Vui long gui lai.")
        await state.set_state(EditStates.waiting_for_image)
        return

    prompt = message.text.strip()
    bot = message.bot
    if not bot:
        return

    progress_msg = await message.reply("🎨 Dang chinh sua anh...")

    try:
        # Download image from Telegram
        file = await bot.get_file(file_id)
        if not file.file_path:
            await bot.edit_message_text(
                "❌ Khong the tai anh.", message.chat.id, progress_msg.message_id
            )
            await state.clear()
            return

        file_bytes = io.BytesIO()
        await bot.download_file(file.file_path, file_bytes)
        image_bytes = file_bytes.getvalue()

        gemini = providers.get("gemini")
        if not gemini:
            await bot.edit_message_text(
                "❌ Gemini provider khong kha dung.",
                message.chat.id,
                progress_msg.message_id,
            )
            await state.clear()
            return

        # Create job record
        job_record = await db.create_job(
            telegram_id=telegram_id,
            provider="gemini",
            command="edit",
            input_prompt=prompt,
            input_image_file_id=file_id,
            credits_cost=1,
        )
        job_id = job_record["id"] if job_record else "unknown"

        start_time = time.time()
        result = await gemini.edit(image_bytes, prompt)
        elapsed_ms = int((time.time() - start_time) * 1000)
        elapsed_s = round(elapsed_ms / 1000, 1)

        if result.success and result.images:
            await db.update_credits(telegram_id, -1)
            await db.create_transaction(telegram_id, "spend", -1, "edit via gemini")
            await db.complete_job(job_id, elapsed_ms)

            user = await db.get_user(telegram_id)
            balance = user["credits"] if user else db_user["credits"] - 1

            await bot.send_photo(
                chat_id=message.chat.id,
                photo=BufferedInputFile(result.images[0], filename="edited.png"),
                caption=f"✅ Hoan thanh trong {elapsed_s}s\n💎 Credit con lai: {balance}",
                reply_markup=post_gen_keyboard(job_id),
            )
            await bot.edit_message_text(
                f"✅ Edit hoan thanh trong {elapsed_s}s",
                message.chat.id,
                progress_msg.message_id,
            )
        else:
            error_msg = result.error or "Unknown error"
            await db.fail_job(job_id, error_msg)
            await bot.edit_message_text(
                f"❌ Loi: {error_msg}\nCredit khong bi tru.",
                message.chat.id,
                progress_msg.message_id,
            )

    except Exception as e:
        logger.exception("Edit error")
        await bot.edit_message_text(
            f"❌ Loi he thong: {e}\nCredit khong bi tru.",
            message.chat.id,
            progress_msg.message_id,
        )

    await state.clear()
