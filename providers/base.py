from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class GenResult:
    """Result from an image generation or edit operation."""

    success: bool
    images: list[bytes] = field(default_factory=list)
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
        **kwargs,
    ) -> GenResult:
        """Generate image(s) from text prompt."""

    @abstractmethod
    async def edit(
        self,
        image: bytes,
        prompt: str,
        **kwargs,
    ) -> GenResult:
        """Edit an existing image with a text prompt."""

    @abstractmethod
    async def health_check(self) -> bool:
        """Check if provider is available."""
