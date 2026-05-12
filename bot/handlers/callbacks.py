import logging
import math

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, ForceReply

from bot.handlers.edit import EditStates
from bot.handlers.history import ITEMS_PER_PAGE
from bot.keyboards.inline import (
    history_pagination_keyboard,
    main_menu_keyboard,
    settings_keyboard,
    style_picker_keyboard,
)
from bot.style_presets import STYLE_PRESETS
from bot.utils.formatting import truncate
from db.supabase_client import SupabaseClient

logger = logging.getLogger(__name__)
router = Router()


# ── Menu navigation ─────────────────────────────────────

@router.callback_query(F.data.startswith("menu:"))
async def handle_menu(
    callback: CallbackQuery, state: FSMContext, db_user: dict, db: SupabaseClient, **kwargs
) -> None:
    """Handle main menu navigation."""
    action = callback.data.split(":")[1]

    if action == "gen":
        await callback.message.answer(
            "✏️ Nhap prompt:",
            reply_markup=ForceReply(selective=True),
        )
    elif action == "edit":
        await state.set_state(EditStates.waiting_for_image)
        await callback.message.answer("📸 Gui anh ban muon chinh sua:")
    elif action == "style":
        await callback.message.edit_text(
            "🎭 Chon style preset:",
            reply_markup=style_picker_keyboard(),
        )
    elif action == "balance":
        credits = db_user.get("credits", 0)
        await callback.message.edit_text(
            f"💎 Credit cua ban: <b>{credits}</b>",
            parse_mode="HTML",
            reply_markup=main_menu_keyboard(),
        )
    elif action == "help":
        from bot.handlers.help import HELP_TEXT

        await callback.message.answer(HELP_TEXT, parse_mode="HTML")
    elif action == "settings":
        await callback.message.edit_text(
            "⚙️ <b>Cai dat cua ban:</b>\n\nBam de thay doi.",
            parse_mode="HTML",
            reply_markup=settings_keyboard(),
        )
    elif action == "history":
        if callback.from_user:
            total = await db.get_user_jobs_count(callback.from_user.id)
            jobs = await db.get_user_jobs(callback.from_user.id, limit=ITEMS_PER_PAGE)
            if jobs:
                lines = [f"📋 <b>{total} job:</b>\n"]
                for i, job in enumerate(jobs, 1):
                    status = "✅" if job["status"] == "completed" else "❌"
                    prompt = truncate(job.get("input_prompt") or "N/A", 30)
                    lines.append(f'{i}. {status} /{job["command"]} "{prompt}"')
                await callback.message.edit_text(
                    "\n".join(lines),
                    parse_mode="HTML",
                    reply_markup=main_menu_keyboard(),
                )
            else:
                await callback.message.edit_text(
                    "📋 Chua co job nao.", reply_markup=main_menu_keyboard()
                )
    elif action == "main":
        await callback.message.edit_text(
            "🎨 <b>JinerAutoBot — AI Image Studio</b>",
            parse_mode="HTML",
            reply_markup=main_menu_keyboard(),
        )

    await callback.answer()


# ── Style selection ──────────────────────────────────────

@router.callback_query(F.data.startswith("style:"))
async def handle_style_select(callback: CallbackQuery, state: FSMContext, **kwargs) -> None:
    """Handle style preset selection."""
    style_key = callback.data.split(":")[1]
    if style_key not in STYLE_PRESETS:
        await callback.answer("Style khong hop le.")
        return

    await state.update_data(selected_style=style_key)
    preset = STYLE_PRESETS[style_key]
    await callback.message.edit_text(
        f"✅ Style: {preset['label']}\n\n"
        f"✏️ Gui /gen <prompt> hoac /genapi <prompt> de tao anh voi style nay.",
    )
    await callback.answer()


# ── Post-gen actions ─────────────────────────────────────

@router.callback_query(F.data.startswith("retry:"))
async def handle_retry(callback: CallbackQuery, db: SupabaseClient, **kwargs) -> None:
    """Handle retry — re-gen same job with new seed."""
    job_id = callback.data.split(":")[1]
    job = await db.get_job(job_id)
    if not job:
        await callback.answer("❌ Job khong ton tai.")
        return

    await callback.message.answer(
        f"🔄 Dung /gen {job.get('input_prompt', '')} de gen lai voi seed moi."
    )
    await callback.answer("🔄 Dang gen lai...")


@router.callback_query(F.data.startswith("download:"))
async def handle_download(callback: CallbackQuery, db: SupabaseClient, **kwargs) -> None:
    """Handle download original image."""
    job_id = callback.data.split(":")[1]
    job = await db.get_job(job_id)
    if not job:
        await callback.answer("❌ Job khong ton tai.")
        return

    file_ids = job.get("output_image_file_ids") or []
    if file_ids:
        for fid in file_ids:
            try:
                await callback.message.answer_document(
                    document=fid,
                    caption="📁 Anh goc full quality",
                )
            except Exception as e:
                logger.error("Download error: %s", e)
                await callback.message.answer("❌ Khong the tai anh goc.")
    else:
        await callback.message.answer("❌ Khong co anh goc luu tru.")

    await callback.answer()


@router.callback_query(F.data.startswith("edit_result:"))
async def handle_edit_result(
    callback: CallbackQuery, state: FSMContext, db: SupabaseClient, **kwargs
) -> None:
    """Handle edit from gen result."""
    job_id = callback.data.split(":")[1]
    job = await db.get_job(job_id)
    if not job:
        await callback.answer("❌ Job khong ton tai.")
        return

    file_ids = job.get("output_image_file_ids") or []
    if file_ids:
        await state.update_data(edit_image_file_id=file_ids[0])
        await state.set_state(EditStates.waiting_for_prompt)
        await callback.message.answer(
            "✏️ Mo ta chinh sua ban muon:",
            reply_markup=ForceReply(selective=True),
        )
    else:
        await callback.message.answer("❌ Khong co anh de edit.")

    await callback.answer()


@router.callback_query(F.data.startswith("restyle:"))
async def handle_restyle(callback: CallbackQuery, **kwargs) -> None:
    """Handle restyle — show style picker for re-gen."""
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        "🎭 Chon style moi:",
        reply_markup=style_picker_keyboard(),
    )
    await callback.answer()


# ── Settings toggles ─────────────────────────────────────

@router.callback_query(F.data.startswith("setting:"))
async def handle_setting(callback: CallbackQuery, **kwargs) -> None:
    """Handle settings toggle."""
    parts = callback.data.split(":")
    if len(parts) < 3:
        await callback.answer()
        return

    setting_type = parts[1]
    value = parts[2]

    if setting_type == "provider":
        await callback.message.edit_text(
            f"⚙️ <b>Cai dat cua ban:</b>\n\nProvider: {value}\n\nBam de thay doi.",
            parse_mode="HTML",
            reply_markup=settings_keyboard(default_provider=value),
        )
    elif setting_type == "resolution":
        await callback.message.edit_text(
            f"⚙️ <b>Cai dat cua ban:</b>\n\nResolution: {value}\n\nBam de thay doi.",
            parse_mode="HTML",
            reply_markup=settings_keyboard(default_resolution=value),
        )

    await callback.answer("✅ Da cap nhat!")


# ── History pagination ────────────────────────────────────

@router.callback_query(F.data.startswith("page:history:"))
async def handle_history_page(callback: CallbackQuery, db: SupabaseClient, **kwargs) -> None:
    """Handle history pagination."""
    parts = callback.data.split(":")
    if len(parts) < 3:
        await callback.answer()
        return

    try:
        page = int(parts[2])
    except ValueError:
        await callback.answer()
        return

    if not callback.from_user:
        await callback.answer()
        return

    telegram_id = callback.from_user.id
    total = await db.get_user_jobs_count(telegram_id)
    total_pages = max(1, math.ceil(total / ITEMS_PER_PAGE))
    page = max(1, min(page, total_pages))
    offset = (page - 1) * ITEMS_PER_PAGE

    jobs = await db.get_user_jobs(telegram_id, limit=ITEMS_PER_PAGE, offset=offset)
    if not jobs:
        await callback.answer("Khong co du lieu.")
        return

    lines = [f"📋 <b>Job history (trang {page}/{total_pages}):</b>\n"]
    for i, job in enumerate(jobs, start=offset + 1):
        status = "✅" if job["status"] == "completed" else "❌"
        prompt = truncate(job.get("input_prompt") or "N/A", 30)
        lines.append(f'{i}. {status} /{job["command"]} "{prompt}"')

    await callback.message.edit_text(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=history_pagination_keyboard(page, total_pages),
    )
    await callback.answer()


# ── Noop / topup placeholder ─────────────────────────────

@router.callback_query(F.data == "noop")
async def handle_noop(callback: CallbackQuery, **kwargs) -> None:
    """No-op callback for non-interactive buttons."""
    await callback.answer()


@router.callback_query(F.data == "topup")
async def handle_topup(callback: CallbackQuery, **kwargs) -> None:
    """Placeholder for top-up flow."""
    await callback.answer("💰 Tinh nang nap credit sap co!")
