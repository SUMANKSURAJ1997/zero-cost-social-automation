"""Job definitions migrated from Zapier scheduled and webhook workflows."""

import re
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

import config
from clients.ai_client import generate_post_text
from clients.drive_client import DriveClient, pick_video_under_limit
from clients.meta_client import MetaClient
from clients.youtube_client import YouTubeClient

IST = timezone(timedelta(hours=5, minutes=30))


def get_ist_now() -> Tuple[str, int, int]:
    """Return (YYYY-MM-DD, hour_24, minute) in Asia/Kolkata."""
    now = datetime.now(IST)
    return now.strftime("%Y-%m-%d"), now.hour, now.minute


def build_yt_fb_title_desc(filename: Optional[str]) -> Tuple[str, str]:
    """Clean Drive filename into YouTube/Facebook title and description."""
    clean = Path(filename or "New Video").stem.strip()
    clean = re.sub(
        r"^\d+(\.\d+)?[KM]?\s*(views|shares)\s*·\s*\d+(\.\d+)?[KM]?\s*(reactions|comments)\s*",
        "",
        clean,
        flags=re.IGNORECASE,
    )
    clean = re.sub(r"\s+", " ", clean).strip() or "New Video"
    title = f"{clean[:92]}..." if len(clean) > 95 else clean
    description = (
        f"{clean}\n\n"
        "Subscribe to @surajsumansuraj-f5b and follow surajsumansuraj!\n\n"
        "#surajsumansuraj #shorts #viral"
    )
    return title, description


def build_ig_reel_caption(filename: Optional[str]) -> str:
    """Clean Drive filename into an Instagram Reel caption."""
    text = Path(filename or "Morning Prayer 🙏").stem
    text = re.sub(
        r"^\d+(\.\d+)?[KM]?\s*(views|shares)\s*·\s*\d+(\.\d+)?[KM]?\s*(reactions|comments)\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"\s*Blossom\s*Heart(\s*on\s*Reels)?\s*$", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*Bloss[oa]?\s*$", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*Bl\.?\s*$", "", text, flags=re.IGNORECASE)
    text = text.strip() or "Morning Prayer 🙏"

    if re.search(r"#\w+", text):
        return f"{text}\n\nType 'Amen' in the comments 🙏✨"

    default_tags = (
        "#gratefulthankfulblessed #FaithInGod #DailyPrayer "
        "#MorningPrayer #TrustGod #reels"
    )
    return f"{text}\n\nType 'Amen' in the comments 🙏✨\n\n{default_tags}"


def run_drive_to_yt_fb(
    hour_override: Optional[int] = None, force: bool = False
) -> Dict[str, Any]:
    """Post 1 video from Drive to YouTube (@surajsumansuraj-f5b) & FB, then delete."""
    date_str, hour, _ = get_ist_now()
    eff_hour = hour if hour_override is None else hour_override
    if eff_hour not in config.SLOTS_4X_HOURS and not force:
        return {"skipped": True, "reason": "outside-scheduled-hours", "hour": eff_hour}

    drive = DriveClient()
    files = drive.list_videos(config.DRIVE_YT_FB_FOLDER_ID)
    chosen = pick_video_under_limit(files)
    if not chosen:
        return {"skipped": True, "reason": "no-videos-in-drive-folder", "date": date_str}

    file_id = chosen["id"]
    file_name = chosen.get("name", "video.mp4")
    public_url = drive.share_public_read(file_id)
    title, description = build_yt_fb_title_desc(file_name)

    with tempfile.TemporaryDirectory() as tmpdir:
        local_path = Path(tmpdir) / file_name
        drive.download_file(file_id, local_path)

        yt = YouTubeClient(
            token_file_env="YT_SURAJSUMANSURAJ_TOKEN_FILE",
            token_json_env="YT_SURAJSUMANSURAJ_TOKEN_JSON",
        )
        yt_res = yt.upload_video(
            file_path=local_path, title=title, description=description
        )

    meta = MetaClient()
    fb_res = meta.post_facebook_video(
        page_id=config.FB_PAGE_SURAJSUMANSURAJ,
        video_url=public_url,
        title=title,
        description=description,
    )

    drive.delete_file(file_id)
    return {
        "posted": True,
        "deleted_from_drive": True,
        "file_id": file_id,
        "title": title,
        "youtube_id": yt_res.get("id"),
        "facebook_id": fb_res.get("id"),
    }


def run_drive_to_ig_reel(
    hour_override: Optional[int] = None, force: bool = False
) -> Dict[str, Any]:
    """Post 1 video Reel (<50 MB preferred) from Drive to Instagram, then delete."""
    date_str, hour, _ = get_ist_now()
    eff_hour = hour if hour_override is None else hour_override
    if eff_hour not in config.SLOTS_4X_HOURS and not force:
        return {"skipped": True, "reason": "outside-scheduled-hours", "hour": eff_hour}

    drive = DriveClient()
    files = drive.list_videos(config.DRIVE_IG_REELS_FOLDER_ID)
    chosen = pick_video_under_limit(files, max_bytes=50 * 1024 * 1024)
    if not chosen:
        return {"skipped": True, "reason": "no-videos-in-drive-folder", "date": date_str}

    file_id = chosen["id"]
    public_url = drive.share_public_read(file_id)
    caption = build_ig_reel_caption(chosen.get("name"))

    meta = MetaClient()
    ig_res = meta.post_instagram_reel(
        ig_user_id=config.IG_PAGE_ID, video_url=public_url, caption=caption
    )

    drive.delete_file(file_id)
    return {
        "posted": True,
        "deleted_from_drive": True,
        "file_id": file_id,
        "ig_result": ig_res,
    }


def run_ig_ai_posts(
    hour_override: Optional[int] = None, force: bool = False
) -> Dict[str, Any]:
    """Generate and publish AI + brand logo post to @suraj_suman_suraj."""
    date_str, hour, _ = get_ist_now()
    eff_hour = hour if hour_override is None else hour_override
    slot_label = config.IG_AI_SLOTS.get(eff_hour)
    if not slot_label and not force:
        return {"skipped": True, "reason": "outside-scheduled-hours", "hour": eff_hour}

    active_slot = slot_label or config.IG_AI_SLOTS[9]
    prompt = (
        "Write an inspiring, heartfelt Instagram caption for @suraj_suman_suraj "
        "(Bhushan Mani Suraj) matching the provided date and timeSlot. "
        "Focus on gratitude, morning/evening prayer, faith, or practical life lessons. "
        "Include: (1) an emotional hook, (2) 2-3 short uplifting lines, "
        "(3) a call-to-action like \"Type 'Amen' in the comments\" or a reflective question, "
        "and (4) 5-7 relevant hashtags (#gratefulthankfulblessed #faith #dailyinspiration "
        "#motivation #reels). Keep it under 100 words. Return only the ready-to-publish caption.\n\n"
        f"date: {date_str}\ntimeSlot: {active_slot}"
    )
    fallback = (
        "Pause for a moment today and breathe in gratitude. "
        "Every step forward, even the quiet ones, is building your strength.\n\n"
        "Type 'Amen' in the comments if you're grateful today.\n\n"
        "#gratefulthankfulblessed #faith #dailyinspiration #motivation #reels"
    )
    caption = generate_post_text(prompt, fallback)

    meta = MetaClient()
    ig_res = meta.post_instagram_photo(
        ig_user_id=config.IG_PAGE_ID,
        image_url=config.IG_BRAND_IMAGE_URL,
        caption=caption,
    )
    return {"posted": True, "slot": active_slot, "ig_result": ig_res}


def run_fb_7pages_ai_posts(
    hour_override: Optional[int] = None,
    force: bool = False,
    page_filter: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate and publish AI + brand logo posts to all 7 Facebook Pages."""
    date_str, hour, _ = get_ist_now()
    eff_hour = hour if hour_override is None else hour_override
    slot_label = config.FB_7PAGES_SLOTS.get(eff_hour)
    if not slot_label and not force:
        return {"skipped": True, "reason": "outside-scheduled-hours", "hour": eff_hour}

    active_slot = slot_label or config.FB_7PAGES_SLOTS[9]
    pages = config.FACEBOOK_7_PAGES
    if page_filter:
        pages = [
            p for p in pages if p.page_id == page_filter or p.slug == page_filter
        ]

    meta = MetaClient()
    results = []
    for page in pages:
        prompt = (
            f"Write an original, engaging Facebook photo caption for the Page '{page.name}'. "
            f"Niche: {page.niche} Tailor the topic to the date and timeSlot so every post feels fresh. "
            "Include: (1) a strong hook, (2) 2-3 concise sentences of value, "
            "(3) a short question to spark comments, and (4) 3-4 relevant hashtags. "
            "Keep it under 110 words. Return only the ready-to-publish caption text.\n\n"
            f"date: {date_str}\ntimeSlot: {active_slot}\npageName: {page.name}"
        )
        fallback = (
            f"Fresh perspective for {page.name} today! "
            "Small daily habits compound into extraordinary results over time.\n\n"
            "What is one thing you're focusing on today? Share below!\n\n"
            f"#{page.slug.replace('-', '')} #mindset #dailygrowth"
        )
        post_text = generate_post_text(prompt, fallback)
        image_url = f"{config.CARD_BASE_URL}/{page.image_file}"
        fb_res = meta.post_facebook_photo(
            page_id=page.page_id, image_url=image_url, caption=post_text
        )
        results.append({"page": page.name, "page_id": page.page_id, "result": fb_res})

    return {"posted": True, "slot": active_slot, "count": len(results), "results": results}


def run_fb_psychology_ai_posts(
    hour_override: Optional[int] = None, force: bool = False
) -> Dict[str, Any]:
    """Generate and publish AI text post to Psychology Simplified Facebook Page."""
    date_str, hour, _ = get_ist_now()
    eff_hour = hour if hour_override is None else hour_override
    slot_label = config.FB_PSYCHOLOGY_SLOTS.get(eff_hour)
    if not slot_label and not force:
        return {"skipped": True, "reason": "outside-scheduled-hours", "hour": eff_hour}

    active_slot = slot_label or config.FB_PSYCHOLOGY_SLOTS[9]
    prompt = (
        "Write an original, engaging, scientifically grounded psychology post for the "
        "Facebook Page 'Psychology Simplified'. Tailor the topic to the provided date and "
        "timeSlot so every post feels fresh and relevant. Include: (1) a curiosity-sparking hook, "
        "(2) a clear 2-3 sentence explanation of a real psychological concept or cognitive bias, "
        "(3) one practical takeaway, (4) a short question to encourage comments, and "
        "(5) 3-5 relevant hashtags. Keep the total post under 140 words. "
        "Return only the ready-to-publish Facebook post text.\n\n"
        f"date: {date_str}\ntimeSlot: {active_slot}"
    )
    fallback = (
        "Why do we remember unfinished tasks better than completed ones?\n\n"
        "It's called the Zeigarnik Effect: your brain keeps open loops active in working memory "
        "until they are resolved or written down.\n\n"
        "Takeaway: Write down tomorrow's top 3 tasks before bed to clear mental clutter.\n\n"
        "What's one open loop on your mind right now?\n\n"
        "#PsychologySimplified #CognitiveBias #Mindset #BrainScience"
    )
    post_text = generate_post_text(prompt, fallback)

    meta = MetaClient()
    fb_res = meta.post_facebook_text(
        page_id=config.FB_PAGE_PSYCHOLOGY_SIMPLIFIED, message=post_text
    )
    return {"posted": True, "slot": active_slot, "result": fb_res}


def run_reaction_webhook_job(
    video_url: str,
    title: str,
    description: Optional[str] = None,
    tags: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Download reaction video URL and upload to YouTube (@surajthoughts) & FB."""
    desc = description or (
        "Daily dose of motivation and mindset. Subscribe to @surajthoughts "
        "and follow @SurajSuman! #motivation #mindset #shorts"
    )
    tag_list = tags or ["motivation", "mindset", "shorts", "surajthoughts"]

    with tempfile.TemporaryDirectory() as tmpdir:
        local_path = Path(tmpdir) / "reaction_video.mp4"
        with requests.get(video_url, stream=True, timeout=120) as resp:
            resp.raise_for_status()
            with open(local_path, "wb") as fh:
                for chunk in resp.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        fh.write(chunk)

        yt = YouTubeClient(
            token_file_env="YT_SURAJTHOUGHTS_TOKEN_FILE",
            token_json_env="YT_SURAJTHOUGHTS_TOKEN_JSON",
        )
        yt_res = yt.upload_video(
            file_path=local_path,
            title=title,
            description=desc,
            tags=tag_list,
            notify_subscribers=True,
        )

    meta = MetaClient()
    fb_res = meta.post_facebook_video(
        page_id=config.FB_PAGE_SURAJSUMAN_REACTION,
        video_url=video_url,
        title=title,
        description=desc,
    )
    return {
        "uploaded": True,
        "youtube_id": yt_res.get("id"),
        "facebook_id": fb_res.get("id"),
    }
