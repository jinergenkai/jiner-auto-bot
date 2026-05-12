from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from .env file."""

    # Telegram
    telegram_bot_token: str
    admin_telegram_ids: list[int] = []
    admin_log_chat_id: int = 0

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
