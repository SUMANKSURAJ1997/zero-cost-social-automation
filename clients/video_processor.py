"""Zero-cost video processing: brand logo overlay and English-to-Hindi dubbing."""

import asyncio
import base64
import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, Tuple

import requests

from clients.ai_client import generate_post_text


def probe_media_info(input_video: Path) -> Dict[str, Any]:
    """Return width, height, duration_sec, and has_audio for a local video file."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=codec_type,width,height",
        "-of",
        "json",
        str(input_video),
    ]
    data = json.loads(subprocess.check_output(cmd, text=True))
    width = 0
    height = 0
    has_audio = False
    for st in data.get("streams", []):
        if st.get("codec_type") == "video" and not width:
            width = int(st.get("width") or 0)
            height = int(st.get("height") or 0)
        elif st.get("codec_type") == "audio":
            has_audio = True
    dur = float(data.get("format", {}).get("duration") or 0.0)
    return {
        "width": width,
        "height": height,
        "duration_sec": round(dur, 2),
        "has_audio": has_audio,
    }


def add_top_left_brand_logo(
    input_video: Path,
    output_video: Path,
    logo_path: Path,
    target_width: int = 1080,
    target_height: int = 1920,
    margin_px: int = 24,
    logo_width_pct: int = 36,
    opacity: float = 0.94,
) -> Path:
    """Scale video cleanly to Shorts/Long frame and overlay transparent channel logo in TOP-LEFT corner."""
    if not logo_path.exists():
        raise FileNotFoundError(f"HARD STOP: Top-left channel logo missing at {logo_path}")

    info = probe_media_info(input_video)
    logo_w = max(180, int(round(target_width * (max(10, logo_width_pct) / 100.0))))
    alpha = max(0.2, min(1.0, float(opacity)))

    # Preserve portrait/landscape framing without stretching; scale + center-crop cleanly
    fc = (
        f"[0:v]scale={target_width}:{target_height}:force_original_aspect_ratio=increase,"
        f"crop={target_width}:{target_height},setsar=1,fps=30,format=yuv420p[base];"
        f"[1:v]scale={logo_w}:-1,format=rgba,colorchannelmixer=aa={alpha:.2f}[logo];"
        f"[base][logo]overlay=x={int(margin_px)}:y={int(margin_px)}[vout]"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_video),
        "-i",
        str(logo_path),
        "-filter_complex",
        fc,
        "-map",
        "[vout]",
    ]
    if info.get("has_audio"):
        cmd.extend(["-map", "0:a", "-c:a", "aac", "-b:a", "160k", "-af", "loudnorm=I=-14:TP=-1.5:LRA=9"])
    else:
        cmd.extend(["-an"])
    cmd.extend(
        [
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "21",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(output_video),
        ]
    )
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if not output_video.exists() or output_video.stat().st_size < 10_000:
        raise RuntimeError(f"FFmpeg rendered invalid video: {output_video}")
    return output_video


def add_logo_watermark(
    input_video: Path,
    output_video: Path,
    logo_path: Path,
) -> Path:
    """Overlay the brand logo in the top-right corner of a video using ffmpeg."""
    if not logo_path.exists():
        raise FileNotFoundError(f"Brand logo not found at {logo_path}")

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_video),
        "-i",
        str(logo_path),
        "-filter_complex",
        "[1:v]scale=108:108[logo];[0:v][logo]overlay=W-w-24:24[v]",
        "-map",
        "[v]",
        "-map",
        "0:a?",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "23",
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
        str(output_video),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return output_video


def translate_video_audio_to_hindi(
    input_video: Path,
    fallback_title: str = "",
) -> str:
    """Extract video audio and translate English speech into natural Hindi via Gemini."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return fallback_title or "इस वीडियो को अंत तक ज़रूर देखें!"

    with tempfile.TemporaryDirectory() as tmpdir:
        audio_path = Path(tmpdir) / "extracted.mp3"
        extract_cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(input_video),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-b:a",
            "32k",
            str(audio_path),
        ]
        try:
            subprocess.run(
                extract_cmd,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            audio_b64 = base64.b64encode(audio_path.read_bytes()).decode("ascii")
            model = os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest").strip()
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent?key={api_key}"
            )
            payload = {
                "contents": [
                    {
                        "parts": [
                            {
                                "text": (
                                    "Listen to the English speech in this video and rewrite it "
                                    "into natural, conversational Indian Hindi (Devanagari script) "
                                    "like a real human storyteller speaking on Reels/Shorts. "
                                    "Use everyday spoken words, short punchy sentences, and natural "
                                    "commas for breathing pauses. Avoid stiff textbook Hindi. "
                                    "Match the video's length. Return ONLY the spoken Hindi text."
                                )
                            },
                            {
                                "inlineData": {
                                    "mimeType": "audio/mp3",
                                    "data": audio_b64,
                                }
                            },
                        ]
                    }
                ],
                "generationConfig": {"temperature": 0.4, "maxOutputTokens": 600},
            }
            resp = requests.post(url, json=payload, timeout=60)
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                hindi_text = "".join(p.get("text", "") for p in parts).strip()
                if hindi_text:
                    return hindi_text
        except Exception:
            pass

    prompt = (
        "Translate this video title into a short, engaging 2-sentence Hindi voiceover "
        "(Devanagari script). Return ONLY the Hindi text:\n\n"
        f"{fallback_title}"
    )
    return generate_post_text(prompt, fallback_title or "इस वीडियो को अंत तक ज़रूर देखें!")


async def _run_edge_tts(
    text: str, output_audio: Path, voice: str, rate: str, pitch: str
) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    await communicate.save(str(output_audio))


def synthesize_tts(
    text: str,
    output_audio: Path,
    voice: str = "en-US-AndrewNeural",
    rate: str = "+2%",
    pitch: str = "+0Hz",
) -> Path:
    """Synthesize a consistent neural voiceover MP3 using Edge TTS."""
    asyncio.run(_run_edge_tts(text, output_audio, voice, rate, pitch))
    return output_audio


def synthesize_hindi_tts(
    hindi_text: str,
    output_audio: Path,
    voice: str = "",
    rate: str = "+4%",
    pitch: str = "-2Hz",
) -> Path:
    """Synthesize natural conversational Hindi voiceover MP3 using Edge neural TTS."""
    chosen_voice = voice or os.getenv("HINDI_TTS_VOICE", "hi-IN-MadhurNeural").strip()
    return synthesize_tts(hindi_text, output_audio, voice=chosen_voice, rate=rate, pitch=pitch)


def build_character_audio_video(
    image_path: Path,
    audio_path: Path,
    output_video: Path,
) -> Path:
    """Render a 1080x1920 vertical video from a consistent character/brand image and voiceover."""
    if not image_path.exists():
        raise FileNotFoundError(f"Character/brand image not found at {image_path}")
    if not audio_path.exists():
        raise FileNotFoundError(f"Audio file not found at {audio_path}")

    cmd = [
        "ffmpeg",
        "-y",
        "-loop",
        "1",
        "-i",
        str(image_path),
        "-i",
        str(audio_path),
        "-vf",
        "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=yuv420p",
        "-c:v",
        "libx264",
        "-tune",
        "stillimage",
        "-preset",
        "fast",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(output_video),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return output_video


def _probe_video_dimensions(input_video: Path) -> Tuple[int, int]:
    """Return (width, height) of the primary video stream using ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height",
        "-of",
        "csv=p=0:s=x",
        str(input_video),
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    w_str, h_str = out.split("x", 1)
    return int(w_str), int(h_str)


def build_hindi_branded_video(
    input_video: Path,
    output_video: Path,
    logo_path: Path,
    fallback_title: str = "",
    remove_subtitles: bool = True,
) -> Path:
    """Create a Facebook-ready video with Hindi dubbed voiceover, subtitle removal, and brand logo."""
    if not logo_path.exists():
        raise FileNotFoundError(f"Brand logo not found at {logo_path}")

    hindi_text = translate_video_audio_to_hindi(input_video, fallback_title=fallback_title)
    delogo_filter = ""
    if remove_subtitles:
        vw, vh = _probe_video_dimensions(input_video)
        dx = max(1, int(vw * 0.05))
        dy = max(1, int(vh * 0.66))
        dw = max(10, min(vw - dx - 2, int(vw * 0.90)))
        dh = max(10, min(vh - dy - 2, int(vh * 0.22)))
        delogo_filter = f"[0:v]delogo=x={dx}:y={dy}:w={dw}:h={dh}[clean];"

    with tempfile.TemporaryDirectory() as tmpdir:
        hindi_mp3 = Path(tmpdir) / "hindi_voice.mp3"
        synthesize_hindi_tts(hindi_text, hindi_mp3)

        video_chain = (
            f"{delogo_filter}[1:v]scale=108:108[logo];[clean][logo]overlay=W-w-24:24[v];[2:a]apad[a]"
            if delogo_filter
            else "[1:v]scale=108:108[logo];[0:v][logo]overlay=W-w-24:24[v];[2:a]apad[a]"
        )

        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(input_video),
            "-i",
            str(logo_path),
            "-i",
            str(hindi_mp3),
            "-filter_complex",
            video_chain,
            "-map",
            "[v]",
            "-map",
            "[a]",
            "-shortest",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "23",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            str(output_video),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return output_video
