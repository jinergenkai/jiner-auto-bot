# JinerAutoBot — AI Image Studio Telegram Bot

## Project Spec v1.0

> Prompt doc cho Claude Code. Đọc toàn bộ trước khi gen code.
> Mục tiêu: tạo codebase hoàn chỉnh, chạy được ngay trên local machine có ComfyUI.

---

## 1. Tổng quan

**JinerAutoBot** là Telegram Bot cho phép user tạo và chỉnh sửa ảnh AI thông qua chat.
Bot hỗ trợ nhiều provider gen ảnh (local ComfyUI GPU, Gemini/Nano Banana API) với hệ thống credit, admin dashboard, và UX thân thiện tối đa bằng Telegram Bot features.

**Tech stack:**
- Python 3.11+
- aiogram 3.x (async Telegram Bot framework)
- Supabase (PostgreSQL — users, transactions, jobs)
- ComfyUI API (local GPU, `--listen` mode)
- Google Gemini API (`google-genai` SDK — Nano Banana 2 image gen)
- pydantic-settings (config from .env)
- asyncio.Queue (job queue)
- aiohttp (HTTP client cho ComfyUI API)

---

## 2. Project Structure

```
JinerAutoBot/
├── bot/
│   ├── __init__.py
│   ├── handlers/
│   │   ├── __init__.py
│   │   ├── start.py          # /start, welcome flow
│   │   ├── gen.py             # /gen (local ComfyUI)
│   │   ├── genapi.py          # /genapi (Nano Banana 2)
│   │   ├── edit.py            # /edit (image editing via Gemini)
│   │   ├── style.py           # /style (style presets picker)
│   │   ├── balance.py         # /balance
│   │   ├── history.py         # /history
│   │   ├── settings_cmd.py    # /settings
│   │   ├── help.py            # /help
│   │   ├── admin.py           # admin commands (role-checked)
│   │   └── callbacks.py       # Inline keyboard callback router
│   ├── keyboards/
│   │   ├── __init__.py
│   │   ├── inline.py          # Inline keyboard builders
│   │   └── reply.py           # Reply keyboard builders
│   ├── middlewares/
│   │   ├── __init__.py
│   │   └── auth.py            # User registration + credit check middleware
│   └── utils/
│       ├── __init__.py
│       ├── progress.py        # Progress message edit helper
│       └── formatting.py      # Text formatting helpers
├── providers/
│   ├── __init__.py
│   ├── base.py                # Abstract base provider interface
│   ├── comfyui.py             # Local ComfyUI provider
│   ├── gemini_image.py        # Nano Banana 2 (Gemini API) provider
│   └── veo3.py                # Veo3 video stub (interface only)
├── core/
│   ├── __init__.py
│   ├── credits.py             # Credit management (check, deduct, refund)
│   ├── queue.py               # Job queue manager (asyncio.Queue)
│   └── jobs.py                # Job lifecycle (create, update status, complete)
├── db/
│   ├── __init__.py
│   └── supabase_client.py     # Supabase client wrapper
├── workflows/
│   ├── text2img.json          # ComfyUI workflow — text to image
│   └── models_registry.md     # Model download links + mapping
├── config.py                  # pydantic-settings, reads .env
├── main.py                    # Entry point — bot startup
├── .env.example               # Template env file
├── requirements.txt
└── README.md
```

---

## 3. Config (.env)

```env
# Telegram
TELEGRAM_BOT_TOKEN=your_bot_token_here
ADMIN_TELEGRAM_IDS=123456789,987654321

# Supabase
SUPABASE_URL=https://xxxxx.supabase.co
SUPABASE_KEY=your_anon_key_here

# ComfyUI
COMFYUI_HOST=http://localhost:8188
COMFYUI_WS_HOST=ws://localhost:8188

# Gemini API (Nano Banana 2)
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.0-flash-exp

# App settings
FREE_CREDITS=10
MAX_QUEUE_SIZE=5
DEFAULT_RESOLUTION=512x512
DEFAULT_STEPS=20
DEFAULT_CHECKPOINT=dreamshaperXL.safetensors
```

### config.py

```python
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # Telegram
    telegram_bot_token: str
    admin_telegram_ids: list[int] = []

    # Supabase
    supabase_url: str
    supabase_key: str

    # ComfyUI
    comfyui_host: str = "http://localhost:8188"
    comfyui_ws_host: str = "ws://localhost:8188"

    # Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash-exp"

    # App
    free_credits: int = 10
    max_queue_size: int = 5
    default_resolution: str = "512x512"
    default_steps: int = 20
    default_checkpoint: str = "dreamshaperXL.safetensors"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

settings = Settings()
```

---

## 4. Database Schema (Supabase)

Tạo 3 bảng trong Supabase SQL Editor:

```sql
-- Users table
CREATE TABLE users (
    telegram_id BIGINT PRIMARY KEY,
    username TEXT,
    first_name TEXT,
    credits INTEGER DEFAULT 10 NOT NULL,
    is_banned BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Transactions table
CREATE TABLE transactions (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    telegram_id BIGINT REFERENCES users(telegram_id),
    type TEXT NOT NULL CHECK (type IN ('free_trial', 'topup', 'spend', 'refund', 'admin_grant')),
    amount INTEGER NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Jobs table
CREATE TABLE jobs (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    telegram_id BIGINT REFERENCES users(telegram_id),
    provider TEXT NOT NULL,           -- 'comfyui' | 'gemini' | 'veo3'
    command TEXT NOT NULL,            -- 'gen' | 'genapi' | 'edit' | 'video'
    status TEXT DEFAULT 'queued' CHECK (status IN ('queued', 'processing', 'completed', 'failed')),
    input_prompt TEXT,
    input_image_file_id TEXT,         -- Telegram file_id if user sent image
    style_preset TEXT,
    output_image_file_ids TEXT[],     -- Array of Telegram file_ids after sending
    credits_cost INTEGER DEFAULT 1,
    error_message TEXT,
    processing_time_ms INTEGER,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

-- Indexes
CREATE INDEX idx_jobs_telegram_id ON jobs(telegram_id);
CREATE INDEX idx_jobs_status ON jobs(status);
CREATE INDEX idx_transactions_telegram_id ON transactions(telegram_id);
```

---

## 5. Provider Pattern (Brick Architecture)

### base.py — Abstract Interface

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

@dataclass
class GenResult:
    success: bool
    images: list[bytes]           # Raw image bytes
    error: Optional[str] = None
    processing_time_ms: int = 0

class ImageProvider(ABC):
    """Base interface for all image generation providers."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        width: int = 512,
        height: int = 512,
        style_preset: Optional[str] = None,
        **kwargs
    ) -> GenResult:
        """Generate image(s) from text prompt."""
        pass

    @abstractmethod
    async def edit(
        self,
        image: bytes,
        prompt: str,
        **kwargs
    ) -> GenResult:
        """Edit an existing image with a text prompt."""
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Check if provider is available."""
        pass
```

### Provider implementations:

**comfyui.py** — Local ComfyUI:
- Gọi `POST /prompt` với workflow JSON
- Poll status qua WebSocket (`ws://host/ws?clientId=xxx`)
- Download output từ `/view?filename=xxx`
- Inject model name, prompt, resolution vào workflow JSON template trước khi gửi
- Workflow JSON đọc từ `workflows/text2img.json`

**gemini_image.py** — Nano Banana 2:
- Dùng `google-genai` SDK chính thức
- Model: `gemini-2.0-flash-exp` (hoặc config override)
- Gọi `generate_content()` với prompt + response_modalities=["IMAGE"]
- Hỗ trợ cả text2img và edit (gửi image + text prompt)
- Parse response: lấy image bytes từ inline_data

**veo3.py** — Stub:
- Chỉ implement interface, raise NotImplementedError
- Placeholder cho video gen sau này

---

## 6. Job Queue

```python
import asyncio
from typing import Optional

class JobQueue:
    def __init__(self, max_size: int = 5):
        self._queue: asyncio.Queue = asyncio.Queue(maxsize=max_size)
        self._active_users: set[int] = set()  # telegram_ids with pending jobs

    def has_pending_job(self, telegram_id: int) -> bool:
        """Check if user already has a job in queue/processing."""
        return telegram_id in self._active_users

    async def enqueue(self, job: dict) -> bool:
        """Add job to queue. Returns False if queue full."""
        if self._queue.full():
            return False
        if self.has_pending_job(job["telegram_id"]):
            return False  # 1 job per user at a time
        self._active_users.add(job["telegram_id"])
        await self._queue.put(job)
        return True

    async def dequeue(self) -> dict:
        """Get next job from queue."""
        return await self._queue.get()

    def complete(self, telegram_id: int):
        """Mark user's job as complete."""
        self._active_users.discard(telegram_id)

    @property
    def size(self) -> int:
        return self._queue.qsize()

    @property
    def position(self, telegram_id: int) -> int:
        """Approximate position in queue."""
        # Note: asyncio.Queue doesn't support index lookup
        # Return queue size as approximation
        return self._queue.qsize()
```

Worker loop chạy trong background task khi bot start:

```python
async def worker(queue: JobQueue, bot, providers, db):
    while True:
        job = await queue.dequeue()
        try:
            # Update status
            await db.update_job_status(job["job_id"], "processing")

            # Select provider
            provider = providers[job["provider"]]

            # Generate
            start = time.time()
            if job["command"] == "edit":
                result = await provider.edit(job["input_image"], job["prompt"])
            else:
                result = await provider.generate(
                    prompt=job["full_prompt"],
                    width=job["width"],
                    height=job["height"],
                    style_preset=job.get("style_preset")
                )
            elapsed_ms = int((time.time() - start) * 1000)

            if result.success:
                # Send preview photo + inline buttons
                # (see UX section for details)
                # Deduct credit
                await db.deduct_credit(job["telegram_id"], job["credits_cost"])
                await db.complete_job(job["job_id"], elapsed_ms, result)
            else:
                # Don't deduct credit on failure
                await db.fail_job(job["job_id"], result.error)
                await bot.send_message(job["chat_id"], f"❌ Lỗi: {result.error}\nCredit không bị trừ.")

        except Exception as e:
            await db.fail_job(job["job_id"], str(e))
            await bot.send_message(job["chat_id"], f"❌ Lỗi hệ thống. Credit không bị trừ.")
        finally:
            queue.complete(job["telegram_id"])
```

---

## 7. Credit System

```python
class CreditManager:
    def __init__(self, db):
        self.db = db

    async def check_balance(self, telegram_id: int) -> int:
        user = await self.db.get_user(telegram_id)
        return user["credits"] if user else 0

    async def has_enough(self, telegram_id: int, cost: int) -> bool:
        return await self.check_balance(telegram_id) >= cost

    async def deduct(self, telegram_id: int, amount: int, description: str):
        """Deduct credits. Called only on successful gen."""
        await self.db.update_credits(telegram_id, -amount)
        await self.db.create_transaction(telegram_id, "spend", -amount, description)

    async def refund(self, telegram_id: int, amount: int, description: str):
        """Refund credits on gen failure."""
        await self.db.update_credits(telegram_id, amount)
        await self.db.create_transaction(telegram_id, "refund", amount, description)

    async def grant(self, telegram_id: int, amount: int, description: str):
        """Admin grants credits to user."""
        await self.db.update_credits(telegram_id, amount)
        await self.db.create_transaction(telegram_id, "admin_grant", amount, description)
```

**Credit costs per command:**

| Command | Provider | Cost |
|---------|----------|------|
| `/gen` | Local ComfyUI | 1 credit |
| `/genapi` | Nano Banana 2 | 1 credit |
| `/edit` | Nano Banana 2 | 1 credit |
| `/video` | Veo3 (future) | 5 credits |
| `/photoshoot` | ComfyUI (future) | 3 credits |

**Rule: Không trừ credit khi gen fail. Chỉ trừ khi ảnh gửi thành công đến user.**

---

## 8. User Commands — Full Spec

### 8.1 /start — Welcome Flow

```
Trigger: User mở bot lần đầu hoặc gõ /start

Bot response:
┌──────────────────────────────────┐
│ 🎨 JinerAutoBot — AI Image Studio │
│                                    │
│ Tạo ảnh AI chất lượng cao          │
│ trong vài giây!                    │
│                                    │
│ ✨ Bạn nhận được 10 credit         │
│    miễn phí để trải nghiệm!       │
│                                    │
│ [🎨 Tạo ảnh]    [✏️ Edit ảnh]     │
│ [🎭 Style]      [💎 Balance]      │
│ [❓ Hướng dẫn]  [⚙️ Cài đặt]     │
└──────────────────────────────────┘

Kèm Reply Keyboard persistent (hiện dưới input):
[🎨 Tạo ảnh] [✏️ Edit] [💎 Balance]
```

Logic:
1. Lấy `message.from_user.id`
2. Check Supabase: user tồn tại?
   - Không → tạo user mới với `credits = settings.free_credits`
   - Có → welcome back, hiện balance hiện tại
3. Gửi welcome message + inline keyboard + reply keyboard

Deep linking support:
- `t.me/JinerAutoBot?start=ref_xxx` → track referral source
- `t.me/JinerAutoBot?start=style_anime` → mở thẳng style picker

### 8.2 /gen <prompt> — Local ComfyUI Generation

```
Trigger: /gen cute cat in samurai armor
Hoặc: User bấm [🎨 Tạo ảnh] → bot ForceReply hỏi prompt

Flow:
1. Check credit >= 1
2. Check user không có pending job
3. Check queue không đầy
4. Hỏi style (inline keyboard) — hoặc skip nếu user đã set default
5. Tạo job record trong Supabase (status: queued)
6. Enqueue job
7. Gửi progress message: "⏳ Đang xử lý... Vị trí: 1/5"
8. Worker lấy job:
   a. Edit progress message: "🎨 Đang tạo ảnh..."
   b. Load workflow JSON template
   c. Inject prompt, model, resolution vào template
   d. POST workflow to ComfyUI API
   e. Monitor via WebSocket — update progress %
   f. Download output image
9. Gửi ảnh preview (send_photo, compressed)
10. Edit progress message → kết quả:
    "✅ Hoàn thành trong 8.3s | 💎 9 credit còn lại"
11. Inline buttons dưới ảnh:
    [📥 Tải bản gốc] [🔄 Gen lại] [✏️ Edit] [🎭 Đổi style]
```

**System prompt kẹp thêm:**
```python
QUALITY_SUFFIX = ", masterpiece, best quality, highly detailed, sharp focus"
NEGATIVE_PROMPT = "blurry, low quality, watermark, text, logo, deformed, ugly, duplicate"

full_prompt = f"{user_prompt}{QUALITY_SUFFIX}"
```

Style presets override negative prompt và thêm style-specific tokens.

### 8.3 /genapi <prompt> — Nano Banana 2

```
Trigger: /genapi professional product photo of sneakers

Flow: Giống /gen nhưng:
- Provider = Gemini API thay vì ComfyUI
- Không cần queue (API call nhanh, ~3-5s)
- Vẫn check credit, vẫn track job
- Không cần progress WebSocket (gọi API → chờ → trả kết quả)
```

**Gemini API call:**
```python
import google.generativeai as genai

genai.configure(api_key=settings.gemini_api_key)
model = genai.GenerativeModel(settings.gemini_model)

response = await model.generate_content_async(
    contents=prompt,
    generation_config=genai.GenerationConfig(
        response_modalities=["IMAGE", "TEXT"],
    )
)

# Extract image from response
for part in response.candidates[0].content.parts:
    if part.inline_data:
        image_bytes = part.inline_data.data
```

### 8.4 /edit — Image Editing

```
Trigger: /edit hoặc bấm [✏️ Edit ảnh]

Flow (multi-step conversation):
1. Bot: "📸 Gửi ảnh bạn muốn chỉnh sửa"
2. User gửi ảnh
3. Bot lưu file_id, ForceReply: "✏️ Mô tả chỉnh sửa bạn muốn:"
4. User: "đổi background thành bãi biển sunset"
5. Check credit >= 1
6. Gửi progress message
7. Gọi Gemini API với image + text prompt
8. Trả kết quả + inline buttons:
   [📥 Tải gốc] [🔄 Edit tiếp] [↩️ Hoàn tác] [💾 Xong]

"Edit tiếp" → giữ context ảnh hiện tại, hỏi prompt mới
"Hoàn tác" → quay lại ảnh trước edit cuối
```

Dùng ConversationHandler hoặc FSM (aiogram states) để track multi-step flow.

### 8.5 /style — Style Presets

```
Trigger: /style hoặc bấm [🎭 Style]

Bot response:
"🎭 Chọn style preset:"

[📸 Realistic]    [🎌 Anime]
[🎨 Digital Art]  [🌅 Cinematic]
[✏️ Sketch]       [🖼️ Oil Painting]
[🌈 Watercolor]   [👾 Pixel Art]
[↩️ Quay lại]
```

Mỗi style preset là 1 dict chứa:
```python
STYLE_PRESETS = {
    "realistic": {
        "label": "📸 Realistic",
        "prompt_suffix": ", photorealistic, 8k uhd, dslr, high quality",
        "negative": "cartoon, anime, drawing, painting",
    },
    "anime": {
        "label": "🎌 Anime",
        "prompt_suffix": ", anime style, cel shading, vibrant colors",
        "negative": "photorealistic, photo, 3d render",
    },
    "digital_art": {
        "label": "🎨 Digital Art",
        "prompt_suffix": ", digital art, artstation, concept art, detailed",
        "negative": "photo, photorealistic",
    },
    "cinematic": {
        "label": "🌅 Cinematic",
        "prompt_suffix": ", cinematic lighting, dramatic, film grain, moody",
        "negative": "bright, cartoon, flat",
    },
    "sketch": {
        "label": "✏️ Sketch",
        "prompt_suffix": ", pencil sketch, hand drawn, detailed linework",
        "negative": "color, photorealistic, 3d",
    },
    "oil_painting": {
        "label": "🖼️ Oil Painting",
        "prompt_suffix": ", oil painting, canvas texture, brush strokes, classical",
        "negative": "photo, digital, modern",
    },
    "watercolor": {
        "label": "🌈 Watercolor",
        "prompt_suffix": ", watercolor painting, soft edges, pastel colors, fluid",
        "negative": "photo, sharp, digital",
    },
    "pixel_art": {
        "label": "👾 Pixel Art",
        "prompt_suffix": ", pixel art, 16-bit, retro game style, sprite",
        "negative": "realistic, 3d, smooth",
    },
}
```

User chọn style → lưu vào user settings (hoặc chỉ apply cho lần gen tiếp theo).

### 8.6 /balance — Credit Balance

```
Trigger: /balance hoặc bấm [💎 Balance]

Bot response:
"💎 Credit của bạn: 7
📊 Đã dùng: 3
📅 Tham gia: 27/03/2026

[💰 Nạp thêm] [📋 Lịch sử]"
```

### 8.7 /history — Job History

```
Trigger: /history

Bot response:
"📋 10 job gần nhất:

1. ✅ /gen "cute cat..." — 8.3s — Realistic
2. ✅ /genapi "sneakers..." — 3.1s — Cinematic
3. ❌ /gen "landscape..." — Failed: timeout
4. ✅ /edit "change bg..." — 4.2s
...

[◀️ Trước] [Trang 1/3] [▶️ Sau]"
```

Pagination qua inline keyboard, edit message khi chuyển trang.

### 8.8 /help — Help Guide

```
Trigger: /help

Bot response:
"❓ Hướng dẫn sử dụng JinerAutoBot

🎨 Tạo ảnh:
  /gen <prompt> — Tạo bằng Local GPU
  /genapi <prompt> — Tạo bằng Nano Banana AI

✏️ Chỉnh sửa:
  /edit — Chỉnh sửa ảnh có sẵn

🎭 Style:
  /style — Chọn phong cách

💎 Credit:
  /balance — Xem credit
  /history — Lịch sử gen ảnh

⚙️ Khác:
  /settings — Cài đặt
  /queue — Xem hàng đợi

💡 Tips:
• Prompt càng chi tiết, ảnh càng đẹp
• Dùng tiếng Anh cho prompt tốt nhất
• Thêm style keywords: cinematic, anime, realistic..."
```

### 8.9 /settings — User Settings

```
Trigger: /settings

Bot response:
"⚙️ Cài đặt của bạn:

🖥️ Provider mặc định: [Local GPU ✅] [API]
📐 Resolution: [512x512 ✅] [768x768] [1024x1024]
🎭 Style mặc định: [Realistic ✅] [Thay đổi]

Bấm để thay đổi."
```

Toggle buttons — bấm vào thì edit message, update setting.
Lưu user preferences trong Supabase (thêm cột `settings JSONB` vào bảng users).

### 8.10 /queue — Queue Status

```
Trigger: /queue

Bot response:
"📊 Hàng đợi: 2/5
⏳ Đang xử lý: @user1 — gen — 45%
🕐 Chờ: @user2 — genapi"
```

### 8.11 Admin Commands (role-checked)

Chỉ chạy khi `message.from_user.id in settings.admin_telegram_ids`.
Nếu non-admin gõ → ignore hoặc reply "Không có quyền."

```
/admin_stats
  → "📊 Dashboard:
     👥 Users: 42
     💎 Credits used today: 87
     🎨 Jobs today: 53 (✅ 48 | ❌ 5)
     📈 Jobs this week: 312"

/admin_users
  → Paginated list: telegram_id, username, credits, jobs count

/admin_credit <telegram_id_or_@username> <amount>
  → "✅ Đã cộng 50 credit cho @username. Balance: 57"

/admin_broadcast <message>
  → Gửi message tới tất cả user (rate limited ~30/s)

/admin_queue
  → Queue detail: mỗi job đang ở trạng thái gì

/admin_ban <telegram_id>
  → Set is_banned = true, user không thể dùng bot

/admin_unban <telegram_id>
  → Set is_banned = false
```

---

## 9. Telegram UX Features — Implementation Guide

### 9.1 BotFather Setup (manual, document for README)

```
/setname — JinerAutoBot
/setdescription — 🎨 AI Image Studio — Tạo ảnh AI chất lượng cao trong vài giây. ✨ 10 credit miễn phí!
/setabouttext — AI Image Generator & Editor. Local GPU + Cloud API. Made by Hung.
/setcommands:
  gen - 🎨 Tạo ảnh (Local GPU)
  genapi - ⚡ Tạo ảnh (Nano Banana AI)
  edit - ✏️ Chỉnh sửa ảnh
  style - 🎭 Phong cách
  balance - 💎 Credit
  history - 📋 Lịch sử
  help - ❓ Hướng dẫn
  settings - ⚙️ Cài đặt
  queue - 📊 Hàng đợi
/setuserpic — Upload bot avatar
```

### 9.2 Inline Keyboards

Tất cả menu dùng InlineKeyboardMarkup. Khi user bấm button → bot nhận CallbackQuery → **edit message hiện tại** (không gửi message mới) → chat sạch sẽ.

Callback data format: `action:param1:param2`
Ví dụ: `style:anime`, `gen:retry:job_uuid`, `download:job_uuid`, `page:history:2`

```python
# keyboards/inline.py

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🎨 Tạo ảnh", callback_data="menu:gen"),
            InlineKeyboardButton(text="✏️ Edit ảnh", callback_data="menu:edit"),
        ],
        [
            InlineKeyboardButton(text="🎭 Style", callback_data="menu:style"),
            InlineKeyboardButton(text="💎 Balance", callback_data="menu:balance"),
        ],
        [
            InlineKeyboardButton(text="❓ Hướng dẫn", callback_data="menu:help"),
            InlineKeyboardButton(text="⚙️ Cài đặt", callback_data="menu:settings"),
        ],
    ])

def post_gen_keyboard(job_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📥 Tải bản gốc", callback_data=f"download:{job_id}"),
            InlineKeyboardButton(text="🔄 Gen lại", callback_data=f"retry:{job_id}"),
        ],
        [
            InlineKeyboardButton(text="✏️ Edit ảnh này", callback_data=f"edit_result:{job_id}"),
            InlineKeyboardButton(text="🎭 Đổi style", callback_data=f"restyle:{job_id}"),
        ],
    ])

def style_picker_keyboard() -> InlineKeyboardMarkup:
    buttons = []
    row = []
    for key, preset in STYLE_PRESETS.items():
        row.append(InlineKeyboardButton(text=preset["label"], callback_data=f"style:{key}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="↩️ Quay lại", callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)
```

### 9.3 Reply Keyboard (Persistent)

Hiện dưới input field, luôn có sẵn quick actions:

```python
# keyboards/reply.py

from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

def persistent_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="🎨 Tạo ảnh"),
                KeyboardButton(text="✏️ Edit"),
                KeyboardButton(text="💎 Balance"),
            ],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )
```

Bot handlers phải listen cho text messages "🎨 Tạo ảnh", "✏️ Edit", "💎 Balance" ngoài commands.

### 9.4 Progress Message (Edit Pattern)

```python
# bot/utils/progress.py

class ProgressMessage:
    def __init__(self, bot, chat_id: int):
        self.bot = bot
        self.chat_id = chat_id
        self.message_id = None

    async def start(self, text: str = "⏳ Đang xử lý..."):
        msg = await self.bot.send_message(self.chat_id, text)
        self.message_id = msg.message_id

    async def update(self, text: str):
        if self.message_id:
            try:
                await self.bot.edit_message_text(
                    text=text,
                    chat_id=self.chat_id,
                    message_id=self.message_id,
                )
            except Exception:
                pass  # Message not modified (same text) — ignore

    async def finish(self, text: str):
        await self.update(text)
```

Usage trong worker:
```python
progress = ProgressMessage(bot, job["chat_id"])
await progress.start("⏳ Đang xử lý... Vị trí: 1/5\n🖥️ Provider: Local GPU")
await progress.update("🎨 Đang tạo ảnh... 40%")
await progress.update("🎨 Đang tạo ảnh... 80%")
await progress.finish("✅ Hoàn thành trong 8.3s | 💎 9 credit còn lại")
```

### 9.5 Image Output — Preview + Download Button

```python
# Sau khi gen thành công:

# 1. Gửi ảnh preview (compressed by Telegram)
photo_msg = await bot.send_photo(
    chat_id=job["chat_id"],
    photo=BufferedInputFile(image_bytes, filename="preview.png"),
    caption=f"✅ Hoàn thành trong {elapsed}s\n💎 Credit còn lại: {balance}",
    reply_markup=post_gen_keyboard(job["job_id"]),
)

# 2. Lưu cả file_id (cho download sau) vào job record
file_id = photo_msg.photo[-1].file_id

# 3. Khi user bấm "📥 Tải bản gốc":
@router.callback_query(F.data.startswith("download:"))
async def download_original(callback: CallbackQuery):
    job_id = callback.data.split(":")[1]
    job = await db.get_job(job_id)
    # Gửi dạng document (không compress)
    await callback.message.answer_document(
        document=BufferedInputFile(original_image_bytes, filename=f"jiner_{job_id[:8]}.png"),
        caption="📁 Ảnh gốc full quality"
    )
    await callback.answer()
```

### 9.6 Force Reply (Guided Input)

```python
from aiogram.types import ForceReply

# Khi user bấm "🎨 Tạo ảnh" nhưng chưa có prompt:
await message.reply(
    "✏️ Nhập prompt mô tả ảnh bạn muốn tạo:",
    reply_markup=ForceReply(selective=True, input_field_placeholder="Ví dụ: a cute cat wearing armor...")
)
```

### 9.7 Callback Router

```python
# bot/handlers/callbacks.py

from aiogram import Router, F
from aiogram.types import CallbackQuery

router = Router()

@router.callback_query(F.data.startswith("menu:"))
async def handle_menu(callback: CallbackQuery):
    action = callback.data.split(":")[1]
    if action == "gen":
        # Ask for prompt with ForceReply
        await callback.message.answer(
            "✏️ Nhập prompt:",
            reply_markup=ForceReply(selective=True)
        )
    elif action == "edit":
        await callback.message.answer("📸 Gửi ảnh bạn muốn chỉnh sửa:")
    elif action == "style":
        await callback.message.edit_text(
            "🎭 Chọn style preset:",
            reply_markup=style_picker_keyboard()
        )
    elif action == "balance":
        # Show balance
        ...
    elif action == "help":
        # Show help
        ...
    elif action == "main":
        # Back to main menu
        await callback.message.edit_text(
            "🎨 JinerAutoBot — AI Image Studio",
            reply_markup=main_menu_keyboard()
        )
    await callback.answer()

@router.callback_query(F.data.startswith("style:"))
async def handle_style_select(callback: CallbackQuery, state: FSMContext):
    style_key = callback.data.split(":")[1]
    await state.update_data(selected_style=style_key)
    preset = STYLE_PRESETS[style_key]
    await callback.message.edit_text(
        f"✅ Style: {preset['label']}\n\n✏️ Nhập prompt:",
    )
    await callback.answer()

@router.callback_query(F.data.startswith("retry:"))
async def handle_retry(callback: CallbackQuery):
    job_id = callback.data.split(":")[1]
    # Re-enqueue same job with new seed
    ...
    await callback.answer("🔄 Đang gen lại...")

@router.callback_query(F.data.startswith("download:"))
async def handle_download(callback: CallbackQuery):
    job_id = callback.data.split(":")[1]
    # Send original as document
    ...
    await callback.answer()
```

---

## 10. Auth Middleware

```python
# bot/middlewares/auth.py

from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery
from config import settings

class AuthMiddleware(BaseMiddleware):
    def __init__(self, db):
        self.db = db
        super().__init__()

    async def __call__(self, handler, event, data):
        # Extract user info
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

        # Check ban
        if db_user.get("is_banned", False):
            if isinstance(event, Message):
                await event.reply("🚫 Tài khoản bị khóa.")
            return

        # Inject user data into handler context
        data["db_user"] = db_user
        data["is_admin"] = user.id in settings.admin_telegram_ids

        return await handler(event, data)
```

---

## 11. Admin Logging (Telegram Group)

Tạo 1 Telegram group riêng, add bot vào, lấy chat_id (số âm).
Thêm `ADMIN_LOG_CHAT_ID` vào .env.

```python
async def log_admin(bot, text: str):
    """Send log message to admin Telegram group."""
    try:
        await bot.send_message(settings.admin_log_chat_id, text, parse_mode="HTML")
    except Exception:
        pass  # Don't crash on logging failure

# Usage:
await log_admin(bot, "✅ <b>@username</b> gen thành công | 8.3s | text2img | comfyui")
await log_admin(bot, "❌ ComfyUI fail | timeout | job: abc123")
await log_admin(bot, "👤 New user: <b>@username</b> (ID: 123456)")
await log_admin(bot, "💎 Admin granted 50 credits to @username")
```

---

## 12. Main Entry Point

```python
# main.py

import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from config import settings
from db.supabase_client import SupabaseClient
from core.queue import JobQueue
from core.credits import CreditManager
from providers.comfyui import ComfyUIProvider
from providers.gemini_image import GeminiImageProvider
from bot.middlewares.auth import AuthMiddleware
from bot.handlers import start, gen, genapi, edit, style, balance, history, help, settings_cmd, admin, callbacks

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def main():
    # Init
    bot = Bot(token=settings.telegram_bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    db = SupabaseClient(settings.supabase_url, settings.supabase_key)
    queue = JobQueue(max_size=settings.max_queue_size)
    credits = CreditManager(db)

    # Providers
    providers = {
        "comfyui": ComfyUIProvider(settings.comfyui_host, settings.comfyui_ws_host),
        "gemini": GeminiImageProvider(settings.gemini_api_key, settings.gemini_model),
    }

    # Register middleware
    dp.message.middleware(AuthMiddleware(db))
    dp.callback_query.middleware(AuthMiddleware(db))

    # Register handlers
    dp.include_router(start.router)
    dp.include_router(gen.router)
    dp.include_router(genapi.router)
    dp.include_router(edit.router)
    dp.include_router(style.router)
    dp.include_router(balance.router)
    dp.include_router(history.router)
    dp.include_router(help.router)
    dp.include_router(settings_cmd.router)
    dp.include_router(admin.router)
    dp.include_router(callbacks.router)

    # Inject shared deps into handler context
    dp["db"] = db
    dp["queue"] = queue
    dp["credits"] = credits
    dp["providers"] = providers

    # Start worker task
    asyncio.create_task(worker(queue, bot, providers, db))

    # Start polling (no webhook needed for MVP)
    logger.info("🚀 JinerAutoBot started!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
```

---

## 13. ComfyUI Integration Detail

### Workflow JSON Template

Bot đọc file `workflows/text2img.json` (exported từ ComfyUI UI), rồi inject dynamic values:

```python
import json

def prepare_workflow(
    template_path: str,
    prompt: str,
    negative_prompt: str,
    checkpoint: str,
    width: int,
    height: int,
    seed: int = -1,
    steps: int = 20,
) -> dict:
    with open(template_path) as f:
        workflow = json.load(f)

    # Find and replace nodes by type
    for node_id, node in workflow.items():
        class_type = node.get("class_type", "")

        if class_type == "CheckpointLoaderSimple":
            node["inputs"]["ckpt_name"] = checkpoint

        elif class_type == "CLIPTextEncode":
            # Positive prompt node (usually has "positive" in title)
            if "positive" in node.get("_meta", {}).get("title", "").lower():
                node["inputs"]["text"] = prompt
            elif "negative" in node.get("_meta", {}).get("title", "").lower():
                node["inputs"]["text"] = negative_prompt

        elif class_type == "KSampler":
            node["inputs"]["seed"] = seed if seed >= 0 else random.randint(0, 2**32)
            node["inputs"]["steps"] = steps

        elif class_type == "EmptyLatentImage":
            node["inputs"]["width"] = width
            node["inputs"]["height"] = height

    return workflow
```

### ComfyUI API Calls

```python
# providers/comfyui.py

import aiohttp
import uuid
import json

class ComfyUIProvider(ImageProvider):
    def __init__(self, host: str, ws_host: str):
        self.host = host
        self.ws_host = ws_host
        self.client_id = str(uuid.uuid4())

    async def generate(self, prompt, negative_prompt="", width=512, height=512, **kwargs):
        workflow = prepare_workflow(
            "workflows/text2img.json",
            prompt=prompt,
            negative_prompt=negative_prompt,
            checkpoint=kwargs.get("checkpoint", settings.default_checkpoint),
            width=width,
            height=height,
        )

        # Queue prompt
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.host}/prompt",
                json={"prompt": workflow, "client_id": self.client_id}
            ) as resp:
                data = await resp.json()
                prompt_id = data["prompt_id"]

            # Wait for completion via WebSocket
            images = await self._wait_for_result(session, prompt_id)
            return GenResult(success=True, images=images)

    async def _wait_for_result(self, session, prompt_id):
        """Monitor WebSocket for job completion, download output."""
        async with session.ws_connect(f"{self.ws_host}/ws?clientId={self.client_id}") as ws:
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    data = json.loads(msg.data)
                    if data.get("type") == "executed" and data["data"]["prompt_id"] == prompt_id:
                        # Get output images
                        outputs = data["data"]["output"].get("images", [])
                        images = []
                        for img_info in outputs:
                            async with session.get(
                                f"{self.host}/view",
                                params={"filename": img_info["filename"], "subfolder": img_info.get("subfolder", ""), "type": img_info.get("type", "output")}
                            ) as img_resp:
                                images.append(await img_resp.read())
                        return images

    async def health_check(self) -> bool:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.host}/system_stats") as resp:
                    return resp.status == 200
        except:
            return False
```

---

## 14. requirements.txt

```
aiogram>=3.10.0
aiohttp>=3.9.0
pydantic-settings>=2.0.0
supabase>=2.0.0
google-generativeai>=0.8.0
Pillow>=10.0.0
python-dotenv>=1.0.0
```

---

## 15. Checklist trước khi chạy

1. [ ] Tạo bot qua @BotFather, lấy token
2. [ ] Setup BotFather: name, description, commands, avatar
3. [ ] Tạo Supabase project, chạy SQL schema
4. [ ] Lấy Supabase URL + anon key
5. [ ] Lấy Gemini API key từ Google AI Studio
6. [ ] ComfyUI chạy với `python main.py --listen 0.0.0.0 --port 8188`
7. [ ] Export workflow JSON từ ComfyUI → lưu vào `workflows/text2img.json`
8. [ ] Copy `.env.example` → `.env`, điền tất cả values
9. [ ] `pip install -r requirements.txt`
10. [ ] Tạo Telegram group cho admin logs, add bot, lấy chat_id
11. [ ] `python main.py`

---

## 16. Future Phases (không implement trong MVP)

### Phase 2: Product Photoshoot
- Workflow ComfyUI phức tạp: IP-Adapter + ControlNet + Face Refine
- Multi-image album output
- Credit cost: 3

### Phase 3: Video (Veo3)
- Implement Veo3Provider
- Credit cost: 5
- Longer processing time, different UX flow

### Phase 4: Mini App (Telegram Web App)
- React frontend mở trong Telegram
- Visual style picker, drag-drop upload
- Gallery view, image editor
- Full dashboard

### Phase 5: Auto Post Pipeline
- Admin gen ảnh → bấm button → post lên Facebook Page via Graph API
- Schedule posts
- AI Influencer workflow: consistent character + auto captioning

### Phase 6: Payment Integration
- Casso/SePay webhook cho QR bank transfer auto verify
- Telegram Stars native payment
- Credit packages (50K = 10 credits, 100K = 25 credits)

---

## 17. Models Registry

File `workflows/models_registry.md` — ghi chú cho dev:

```markdown
## Checkpoints
| Model | File | Download |
|-------|------|----------|
| DreamShaper XL | dreamshaperXL.safetensors | https://civitai.com/models/... |

## LoRAs
| Model | File | Download |
|-------|------|----------|
| Detail Tweaker XL | detail_tweaker_xl.safetensors | https://civitai.com/... |

## Notes
- Models phải nằm trong `ComfyUI/models/checkpoints/`
- LoRAs trong `ComfyUI/models/loras/`
- Tên file trong workflow JSON phải match chính xác
```

---

## Notes cho Claude Code

- Dùng aiogram 3.x (KHÔNG dùng python-telegram-bot)
- Tất cả async, không blocking calls
- Type hints cho mọi function
- Docstrings cho mọi class và public method
- Error handling: try-except bọc mọi API call (ComfyUI, Gemini, Supabase)
- Logging: dùng `logging` module + admin Telegram group
- Không hardcode giá trị — đọc từ config/settings
- Callback data format nhất quán: `action:param1:param2`
- Edit message thay vì gửi message mới khi có thể
- ComfyUI WebSocket monitoring phải có timeout (60s default)
- Gemini API call phải có timeout (30s default)
- Job status luôn update trong Supabase để history chính xác
- Credit chỉ trừ khi gen thành công, refund khi fail
- Admin commands check `is_admin` từ middleware data
- Bot chạy bằng polling (không webhook) cho MVP