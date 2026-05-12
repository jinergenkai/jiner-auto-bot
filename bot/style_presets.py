"""Style presets for image generation."""

STYLE_PRESETS: dict[str, dict[str, str]] = {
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

QUALITY_SUFFIX = ", masterpiece, best quality, highly detailed, sharp focus"
NEGATIVE_PROMPT = "blurry, low quality, watermark, text, logo, deformed, ugly, duplicate"
