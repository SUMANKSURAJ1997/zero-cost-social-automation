"""Zero-cost video processing: brand logo overlay and English-to-Hindi dubbing."""

import asyncio
import base64
import os
import subprocess
import tempfile
from pathlib import Path

import requests

from clients.ai_client import generate_post_text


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
                                    "Listen to the English speech in this video and translate "
                                    "it into natural, engaging spoken Hindi (Devanagari script) "
                                    "for a voiceover of roughly the same duration. "
                                    "Return ONLY the spoken Hindi text with no markdown or notes."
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


async def _run_edge_tts(text: str, output_audio: Path, voice: str) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(output_audio))


def synthesize_hindi_tts(
    hindi_text: str,
    output_audio: Path,
    voice: str = "hi-IN-MadhurNeural",
) -> Path:
    """Synthesize Hindi voiceover MP3 using free Microsoft Edge neural TTS."""
    asyncio.run(_run_edge_tts(hindi_text, output_audio, voice))
    return output_audio


def build_hindi_branded_video(
    input_video: Path,
    output_video: Path,
    logo_path: Path,
    fallback_title: str = "",
) -> Path:
    """Create a Facebook-ready video with Hindi dubbed voiceover and brand logo."""
    if not logo_path.exists():
        raise FileNotFoundError(f"Brand logo not found at {logo_path}")

    hindi_text = translate_video_audio_to_hindi(input_video, fallback_title=fallback_title)
    with tempfile.TemporaryDirectory() as tmpdir:
        hindi_mp3 = Path(tmpdir) / "hindi_voice.mp3"
        synthesize_hindi_tts(hindi_text, hindi_mp3)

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
            "[1:v]scale=108:108[logo];[0:v][logo]overlay=W-w-24:24[v];[2:a]apad[a]",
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
