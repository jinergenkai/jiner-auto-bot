import asyncio
import json
import logging
import random
import uuid

import async_timeout
from pathlib import Path
from typing import Optional

import aiohttp

from config import settings
from providers.base import GenResult, ImageProvider

logger = logging.getLogger(__name__)

WORKFLOW_DIR = Path(__file__).parent.parent / "workflows"
WS_TIMEOUT = 60  # seconds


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
    """Load workflow JSON template and inject dynamic values."""
    with open(template_path, encoding="utf-8") as f:
        workflow = json.load(f)

    for _node_id, node in workflow.items():
        class_type = node.get("class_type", "")

        if class_type == "CheckpointLoaderSimple":
            node["inputs"]["ckpt_name"] = checkpoint

        elif class_type == "CLIPTextEncode":
            title = node.get("_meta", {}).get("title", "").lower()
            if "positive" in title:
                node["inputs"]["text"] = prompt
            elif "negative" in title:
                node["inputs"]["text"] = negative_prompt

        elif class_type == "KSampler":
            node["inputs"]["seed"] = seed if seed >= 0 else random.randint(0, 2**32)
            node["inputs"]["steps"] = steps

        elif class_type == "EmptyLatentImage":
            node["inputs"]["width"] = width
            node["inputs"]["height"] = height

    return workflow


class ComfyUIProvider(ImageProvider):
    """Local ComfyUI image generation provider."""

    def __init__(self, host: str, ws_host: str) -> None:
        self.host = host
        self.ws_host = ws_host
        self.client_id = str(uuid.uuid4())

    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        width: int = 512,
        height: int = 512,
        style_preset: Optional[str] = None,
        **kwargs,
    ) -> GenResult:
        """Generate image via ComfyUI API."""
        try:
            workflow = prepare_workflow(
                str(WORKFLOW_DIR / "text2img.json"),
                prompt=prompt,
                negative_prompt=negative_prompt,
                checkpoint=kwargs.get("checkpoint", settings.default_checkpoint),
                width=width,
                height=height,
                steps=kwargs.get("steps", settings.default_steps),
            )

            async with aiohttp.ClientSession() as session:
                # Queue prompt
                async with session.post(
                    f"{self.host}/prompt",
                    json={"prompt": workflow, "client_id": self.client_id},
                ) as resp:
                    if resp.status != 200:
                        return GenResult(success=False, error=f"ComfyUI returned {resp.status}")
                    data = await resp.json()
                    prompt_id = data["prompt_id"]

                # Wait for result via WebSocket
                images = await self._wait_for_result(session, prompt_id)
                if images:
                    return GenResult(success=True, images=images)
                return GenResult(success=False, error="No images returned from ComfyUI")

        except asyncio.TimeoutError:
            return GenResult(success=False, error="ComfyUI timeout")
        except Exception as e:
            logger.exception("ComfyUI generate error")
            return GenResult(success=False, error=str(e))

    async def _wait_for_result(
        self, session: aiohttp.ClientSession, prompt_id: str
    ) -> list[bytes]:
        """Monitor WebSocket for job completion, download output images."""
        try:
            async with async_timeout.timeout(WS_TIMEOUT):
                async with session.ws_connect(
                    f"{self.ws_host}/ws?clientId={self.client_id}"
                ) as ws:
                    async for msg in ws:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            data = json.loads(msg.data)
                            if (
                                data.get("type") == "executed"
                                and data["data"]["prompt_id"] == prompt_id
                            ):
                                outputs = data["data"]["output"].get("images", [])
                                images = []
                                for img_info in outputs:
                                    async with session.get(
                                        f"{self.host}/view",
                                        params={
                                            "filename": img_info["filename"],
                                            "subfolder": img_info.get("subfolder", ""),
                                            "type": img_info.get("type", "output"),
                                        },
                                    ) as img_resp:
                                        images.append(await img_resp.read())
                                return images
                        elif msg.type in (
                            aiohttp.WSMsgType.ERROR,
                            aiohttp.WSMsgType.CLOSED,
                        ):
                            break
        except asyncio.TimeoutError:
            logger.error("WebSocket timeout waiting for prompt %s", prompt_id)
        return []

    async def edit(self, image: bytes, prompt: str, **kwargs) -> GenResult:
        """ComfyUI edit not implemented in MVP — use Gemini for editing."""
        return GenResult(success=False, error="Image editing not supported via ComfyUI in MVP")

    async def health_check(self) -> bool:
        """Check if ComfyUI server is reachable."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.host}/system_stats", timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    return resp.status == 200
        except Exception:
            return False
