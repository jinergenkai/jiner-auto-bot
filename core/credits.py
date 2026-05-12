import logging

from db.supabase_client import SupabaseClient

logger = logging.getLogger(__name__)


class CreditManager:
    """Manages user credit operations."""

    def __init__(self, db: SupabaseClient) -> None:
        self.db = db

    async def check_balance(self, telegram_id: int) -> int:
        """Get current credit balance for a user."""
        user = await self.db.get_user(telegram_id)
        return user["credits"] if user else 0

    async def has_enough(self, telegram_id: int, cost: int) -> bool:
        """Check if user has enough credits."""
        return await self.check_balance(telegram_id) >= cost

    async def deduct(self, telegram_id: int, amount: int, description: str) -> bool:
        """Deduct credits. Called only on successful gen."""
        success = await self.db.update_credits(telegram_id, -amount)
        if success:
            await self.db.create_transaction(telegram_id, "spend", -amount, description)
        return success

    async def refund(self, telegram_id: int, amount: int, description: str) -> bool:
        """Refund credits on gen failure."""
        success = await self.db.update_credits(telegram_id, amount)
        if success:
            await self.db.create_transaction(telegram_id, "refund", amount, description)
        return success

    async def grant(self, telegram_id: int, amount: int, description: str) -> bool:
        """Admin grants credits to user."""
        success = await self.db.update_credits(telegram_id, amount)
        if success:
            await self.db.create_transaction(telegram_id, "admin_grant", amount, description)
        return success
