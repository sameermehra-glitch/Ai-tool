# src/core/video_service.py
import asyncio
import os
import random
import subprocess
import uuid
from pathlib import Path
from typing import Dict, Tuple

import httpx
import replicate
from gtts import gTTS

from src.config import REPLICATE_API_TOKEN, DAILY_CALL_LIMIT
from src.core.cache import load_from_cache, save_to_cache

# --------------------------------------------------------------------------- #
# 1️⃣  Rate‑limit handling (simple per‑process counter, persisted in cache)
# --------------------------------------------------------------------------- #
def _daily_counter() -> Tuple[int, Path]:
    key = "daily_calls"
    cache_path = Path(__file__).parent / ".." / "cache" / "daily_calls.json"
    data = {"date": "", "count": 0}
    if cache_path.is_file():
        data = json.loads(cache_path.read_text())
    return data["count"], cache_path


def _increment_daily_counter() -> None:
    count, path = _daily_counter()
    today = datetime.utcnow().strftime("%Y-%m-%d")
    data = {"date": today, "count": count + 1}
    path.write_text(json.dumps(data))


def _check_quota() -> None:
    count, _ = _daily_counter()
    if count >= DAILY_CALL_LIMIT:
        raise RuntimeError(
            f"❌ Daily quota of {DAILY_CALL_LIMIT} calls exhausted. Try tomorrow."
        )


# --------------------------------------------------------------------------- #
# 2️⃣  Replicate video generation (async wrapper)
# --------------------------------------------------------------------------- #
async def _run_replicate(prompt: str, seed: int) -> Dict:
    model = replicate.models.get("stability-ai/animate-diffusion")
    version = model.versions.get("c0c4c8e5e9e5f5d5d7c9c5f5c8d5e8a5")  # example version
    inputs = {
        "prompt": prompt,
        "seed": seed,
        "num_frames": 30,
        "width": 512,
        "height": 512,
        "guidance_scale": 7.5,
    }

    # Replicate Python client is sync → wrap in thread executor
    loop = asyncio.get_event_loop()
    prediction = await loop.run_in_executor(
        None, lambda: version.predict(**inputs)
    )
    return prediction


# --------------------------------------------------------------------------- #
# 3️⃣  Helper: ffmpeg wrappers
# --------------------------------------------------------------------------- #
def _ffmpeg_cmd(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["ffmpeg", "-y", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )


def extract_thumbnail(video_path: Path) -> Path:
    thumb_path = video_path.with_name(video_path.stem + "_thumb.jpg")
    _ffmpeg_cmd("-i", str(video_path), "-ss", "00:00:01", "-vframes", "1", str(thumb_path))
    return thumb_path


def add_audio(video_path: Path, audio_path: Path) -> Path:
    out = video_path.with_name(video_path.stem + "_audio.mp4")
    _ffmpeg_cmd("-i", str(video_path), "-i", str(audio_path), "-c:v", "copy", "-c:a", "aac", str(out))
    return out


def add_subtitles(video_path: Path, srt_path: Path) -> Path:
    out = video_path.with_name(video_path.stem + "_sub.mp4")
    _ffmpeg_cmd("-i", str(video_path), "-vf", f"subtitles={srt_path}", str(out))
    return out


def upscale_video(video_path: Path) -> Path:
    """Run Real‑ESRGAN (docker‑image) – placeholder for demo."""
    out = video_path.with_name(video_path.stem + "_upscaled.mp4")
    # Assume `realesrgan-ncnn-vulkan` is installed in the container.
    _ffmpeg_cmd(
        "-i",
        str(video_path),
        "-vf",
        "scale=1080:1080:flags=lanczos",
        str(out),
    )
    return out


# --------------------------------------------------------------------------- #
# 4️⃣  Public API – called from UI
# --------------------------------------------------------------------------- #
async def generate_video(
    prompt: str,
    seed: int | None = None,
    tts: bool = False,
    bgm_path: Path | None = None,
    subtitles: str | None = None,
    upscale: bool = False,
) -> Tuple[Path, Path]:
    """
    Returns (final_video_path, thumbnail_path)
    """
    _check_quota()
    seed = seed or random.randint(0, 2**32 - 1)

    cache_key = f"{prompt}|{seed}|{tts}|{bgm_path}|{subtitles}|{upscale}"
    cached = load_from_cache(cache_key)
    if cached:
        return Path(cached["video"]), Path(cached["thumb"])

    # 1️⃣  Run Replicate model
    prediction = await _run_replicate(prompt, seed)
    video_url = prediction["output"]
    video_bytes = httpx.get(video_url).content

    video_path = Path("outputs") / f"{uuid.uuid4()}.mp4"
    video_path.parent.mkdir(parents=True, exist_ok=True)
    video_path.write_bytes(video_bytes)

    # 2️⃣  Optional TTS
    if tts:
        tts_path = video_path.with_name(video_path.stem + "_tts.mp3")
        gTTS(text=prompt, lang="hi").save(str(tts_path))
        video_path = add_audio(video_path, tts_path)

    # 3️⃣  Optional background music
    if bgm_path and bgm_path.is_file():
        video_path = add_audio(video_path, bgm_path)

    # 4️⃣  Optional subtitles
    if subtitles:
        srt_path = video_path.with_name(video_path.stem + ".srt")
        srt_path.write_text(subtitles, encoding="utf-8")
        video_path = add_subtitles(video_path, srt_path)

    # 5️⃣  Optional up‑scale
    if upscale:
        video_path = upscale_video(video_path)

    # 6️⃣  Thumbnail
    thumb_path = extract_thumbnail(video_path)

    # 7️⃣  Cache result for future identical requests
    save_to_cache(
        cache_key,
        {"video": str(video_path), "thumb": str(thumb_path)},
    )
    _increment_daily_counter()

    return video_path, thumb_path
