from typing import Optional

from providers.base import GenResult, ImageProvider


class Veo3Provider(ImageProvider):
    """Veo3 video generation stub — placeholder for future implementation."""

    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        width: int = 512,
        height: int = 512,
        style_preset: Optional[str] = None,
        **kwargs,
    ) -> GenResult:
        raise NotImplementedError("Veo3 video generation not yet implemented")

    async def edit(self, image: bytes, prompt: str, **kwargs) -> GenResult:
        raise NotImplementedError("Veo3 editing not yet implemented")

    async def health_check(self) -> bool:
        return False
