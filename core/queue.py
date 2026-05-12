import asyncio
import logging

logger = logging.getLogger(__name__)


class JobQueue:
    """Async job queue with one-job-per-user limit."""

    def __init__(self, max_size: int = 5) -> None:
        self._queue: asyncio.Queue = asyncio.Queue(maxsize=max_size)
        self._active_users: set[int] = set()

    def has_pending_job(self, telegram_id: int) -> bool:
        """Check if user already has a job in queue/processing."""
        return telegram_id in self._active_users

    async def enqueue(self, job: dict) -> bool:
        """Add job to queue. Returns False if queue full or user has pending job."""
        if self._queue.full():
            return False
        if self.has_pending_job(job["telegram_id"]):
            return False
        self._active_users.add(job["telegram_id"])
        await self._queue.put(job)
        return True

    async def dequeue(self) -> dict:
        """Get next job from queue."""
        return await self._queue.get()

    def complete(self, telegram_id: int) -> None:
        """Mark user's job as complete, allowing new jobs."""
        self._active_users.discard(telegram_id)

    @property
    def size(self) -> int:
        """Current queue size."""
        return self._queue.qsize()

    @property
    def max_size(self) -> int:
        """Maximum queue capacity."""
        return self._queue.maxsize

    @property
    def is_full(self) -> bool:
        """Check if queue is full."""
        return self._queue.full()
