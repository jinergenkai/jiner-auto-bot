import io
import logging
from typing import Optional

from google import genai
from google.genai import types
from PIL import Image

from providers.base import GenResult, ImageProvider

logger = logging.getLogger(__name__)


class GeminiImageProvider(ImageProvider):
    """Nano Banana 2 image generation via Google GenAI SDK."""

    def __init__(self, api_key: str, model_name: str = "gemini-2.0-flash-exp") -> None:
        self.client = genai.Client(api_key=api_key)
        self.model_name = model_name

    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        width: int = 512,
        height: int = 512,
        style_preset: Optional[str] = None,
        **kwargs,
    ) -> GenResult:
        """Generate image via Gemini API."""
        try:
            full_prompt = f"Generate an image: {prompt}"
            if negative_prompt:
                full_prompt += f". Avoid: {negative_prompt}"

            response = await self.client.aio.models.generate_content(
                model=self.model_name,
                contents=full_prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE", "TEXT"],
                ),
            )

            images = self._extract_images(response)
            if images:
                return GenResult(success=True, images=images)
            return GenResult(success=False, error="No image in Gemini response")

        except Exception as e:
            logger.exception("Gemini generate error")
            return GenResult(success=False, error=str(e))

    async def edit(self, image: bytes, prompt: str, **kwargs) -> GenResult:
        """Edit image via Gemini API (send image + text prompt)."""
        try:
            img = Image.open(io.BytesIO(image))

            response = await self.client.aio.models.generate_content(
                model=self.model_name,
                contents=[prompt, img],
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE", "TEXT"],
                ),
            )

            images = self._extract_images(response)
            if images:
                return GenResult(success=True, images=images)
            return GenResult(success=False, error="No image in Gemini edit response")

        except Exception as e:
            logger.exception("Gemini edit error")
            return GenResult(success=False, error=str(e))

    def _extract_images(self, response) -> list[bytes]:
        """Extract image bytes from Gemini response."""
        images = []
        try:
            for part in response.candidates[0].content.parts:
                if hasattr(part, "inline_data") and part.inline_data:
                    images.append(part.inline_data.data)
        except (IndexError, AttributeError) as e:
            logger.error("Failed to extract images from response: %s", e)
        return images

    async def health_check(self) -> bool:
        """Check if Gemini API is reachable."""
        try:
            response = await self.client.aio.models.generate_content(
                model=self.model_name,
                contents="test",
            )
            return response is not None
        except Exception:
            return False
