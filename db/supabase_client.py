import logging
from typing import Any, Optional

from supabase import create_client, Client

logger = logging.getLogger(__name__)


class SupabaseClient:
    """Wrapper around Supabase client for all DB operations."""

    def __init__(self, url: str, key: str) -> None:
        self.client: Client = create_client(url, key)

    # ── Users ──────────────────────────────────────────────

    async def get_user(self, telegram_id: int) -> Optional[dict[str, Any]]:
        """Get user by telegram_id."""
        try:
            resp = self.client.table("users").select("*").eq("telegram_id", telegram_id).execute()
            return resp.data[0] if resp.data else None
        except Exception as e:
            logger.error("get_user error: %s", e)
            return None

    async def create_user(
        self,
        telegram_id: int,
        username: Optional[str],
        first_name: Optional[str],
        credits: int = 10,
    ) -> Optional[dict[str, Any]]:
        """Create a new user with free credits."""
        try:
            data = {
                "telegram_id": telegram_id,
                "username": username,
                "first_name": first_name,
                "credits": credits,
            }
            resp = self.client.table("users").insert(data).execute()
            if resp.data:
                # Record free trial transaction
                await self.create_transaction(telegram_id, "free_trial", credits, "Free trial credits")
            return resp.data[0] if resp.data else None
        except Exception as e:
            logger.error("create_user error: %s", e)
            return None

    async def update_credits(self, telegram_id: int, amount: int) -> bool:
        """Update user credits by amount (positive = add, negative = deduct)."""
        try:
            user = await self.get_user(telegram_id)
            if not user:
                return False
            new_balance = user["credits"] + amount
            self.client.table("users").update({"credits": new_balance}).eq(
                "telegram_id", telegram_id
            ).execute()
            return True
        except Exception as e:
            logger.error("update_credits error: %s", e)
            return False

    async def get_all_users(self) -> list[dict[str, Any]]:
        """Get all users."""
        try:
            resp = self.client.table("users").select("*").execute()
            return resp.data or []
        except Exception as e:
            logger.error("get_all_users error: %s", e)
            return []

    async def get_user_count(self) -> int:
        """Get total user count."""
        try:
            resp = self.client.table("users").select("telegram_id", count="exact").execute()
            return resp.count or 0
        except Exception as e:
            logger.error("get_user_count error: %s", e)
            return 0

    async def set_banned(self, telegram_id: int, banned: bool) -> bool:
        """Ban or unban a user."""
        try:
            self.client.table("users").update({"is_banned": banned}).eq(
                "telegram_id", telegram_id
            ).execute()
            return True
        except Exception as e:
            logger.error("set_banned error: %s", e)
            return False

    # ── Transactions ───────────────────────────────────────

    async def create_transaction(
        self,
        telegram_id: int,
        tx_type: str,
        amount: int,
        description: str = "",
    ) -> Optional[dict[str, Any]]:
        """Record a credit transaction."""
        try:
            data = {
                "telegram_id": telegram_id,
                "type": tx_type,
                "amount": amount,
                "description": description,
            }
            resp = self.client.table("transactions").insert(data).execute()
            return resp.data[0] if resp.data else None
        except Exception as e:
            logger.error("create_transaction error: %s", e)
            return None

    async def get_transactions(
        self, telegram_id: int, limit: int = 10, offset: int = 0
    ) -> list[dict[str, Any]]:
        """Get transaction history for a user."""
        try:
            resp = (
                self.client.table("transactions")
                .select("*")
                .eq("telegram_id", telegram_id)
                .order("created_at", desc=True)
                .range(offset, offset + limit - 1)
                .execute()
            )
            return resp.data or []
        except Exception as e:
            logger.error("get_transactions error: %s", e)
            return []

    # ── Jobs ───────────────────────────────────────────────

    async def create_job(
        self,
        telegram_id: int,
        provider: str,
        command: str,
        input_prompt: Optional[str] = None,
        input_image_file_id: Optional[str] = None,
        style_preset: Optional[str] = None,
        credits_cost: int = 1,
    ) -> Optional[dict[str, Any]]:
        """Create a new job record."""
        try:
            data = {
                "telegram_id": telegram_id,
                "provider": provider,
                "command": command,
                "status": "queued",
                "input_prompt": input_prompt,
                "input_image_file_id": input_image_file_id,
                "style_preset": style_preset,
                "credits_cost": credits_cost,
            }
            resp = self.client.table("jobs").insert(data).execute()
            return resp.data[0] if resp.data else None
        except Exception as e:
            logger.error("create_job error: %s", e)
            return None

    async def get_job(self, job_id: str) -> Optional[dict[str, Any]]:
        """Get job by id."""
        try:
            resp = self.client.table("jobs").select("*").eq("id", job_id).execute()
            return resp.data[0] if resp.data else None
        except Exception as e:
            logger.error("get_job error: %s", e)
            return None

    async def update_job_status(self, job_id: str, status: str) -> bool:
        """Update job status."""
        try:
            self.client.table("jobs").update({"status": status}).eq("id", job_id).execute()
            return True
        except Exception as e:
            logger.error("update_job_status error: %s", e)
            return False

    async def complete_job(
        self,
        job_id: str,
        processing_time_ms: int,
        output_file_ids: Optional[list[str]] = None,
    ) -> bool:
        """Mark job as completed."""
        try:
            data: dict[str, Any] = {
                "status": "completed",
                "processing_time_ms": processing_time_ms,
                "completed_at": "now()",
            }
            if output_file_ids:
                data["output_image_file_ids"] = output_file_ids
            self.client.table("jobs").update(data).eq("id", job_id).execute()
            return True
        except Exception as e:
            logger.error("complete_job error: %s", e)
            return False

    async def fail_job(self, job_id: str, error_message: str) -> bool:
        """Mark job as failed."""
        try:
            self.client.table("jobs").update(
                {"status": "failed", "error_message": error_message}
            ).eq("id", job_id).execute()
            return True
        except Exception as e:
            logger.error("fail_job error: %s", e)
            return False

    async def get_user_jobs(
        self, telegram_id: int, limit: int = 10, offset: int = 0
    ) -> list[dict[str, Any]]:
        """Get job history for a user."""
        try:
            resp = (
                self.client.table("jobs")
                .select("*")
                .eq("telegram_id", telegram_id)
                .order("created_at", desc=True)
                .range(offset, offset + limit - 1)
                .execute()
            )
            return resp.data or []
        except Exception as e:
            logger.error("get_user_jobs error: %s", e)
            return []

    async def get_user_jobs_count(self, telegram_id: int) -> int:
        """Get total job count for a user."""
        try:
            resp = (
                self.client.table("jobs")
                .select("id", count="exact")
                .eq("telegram_id", telegram_id)
                .execute()
            )
            return resp.count or 0
        except Exception as e:
            logger.error("get_user_jobs_count error: %s", e)
            return 0

    async def get_jobs_stats(self) -> dict[str, int]:
        """Get job statistics for admin dashboard."""
        try:
            all_jobs = self.client.table("jobs").select("status", count="exact").execute()
            completed = (
                self.client.table("jobs")
                .select("id", count="exact")
                .eq("status", "completed")
                .execute()
            )
            failed = (
                self.client.table("jobs")
                .select("id", count="exact")
                .eq("status", "failed")
                .execute()
            )
            return {
                "total": all_jobs.count or 0,
                "completed": completed.count or 0,
                "failed": failed.count or 0,
            }
        except Exception as e:
            logger.error("get_jobs_stats error: %s", e)
            return {"total": 0, "completed": 0, "failed": 0}

    async def get_total_credits_spent(self) -> int:
        """Get total credits spent across all users."""
        try:
            resp = (
                self.client.table("transactions")
                .select("amount")
                .eq("type", "spend")
                .execute()
            )
            return sum(abs(t["amount"]) for t in (resp.data or []))
        except Exception as e:
            logger.error("get_total_credits_spent error: %s", e)
            return 0
