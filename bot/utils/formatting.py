"""Text formatting helpers."""


def truncate(text: str, max_len: int = 50) -> str:
    """Truncate text with ellipsis if too long."""
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def format_job_status(status: str) -> str:
    """Format job status with emoji."""
    status_map = {
        "queued": "🕐",
        "processing": "🎨",
        "completed": "✅",
        "failed": "❌",
    }
    return f"{status_map.get(status, '❓')} {status}"


def format_credits(amount: int) -> str:
    """Format credit amount with emoji."""
    return f"💎 {amount} credit{'s' if amount != 1 else ''}"
