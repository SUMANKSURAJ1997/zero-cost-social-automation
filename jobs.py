"""Job definitions migrated from Zapier scheduled and webhook workflows."""

import json
import re
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

import config
from clients.ai_client import generate_post_text
from clients.drive_client import DriveClient, pick_video_under_limit
from clients.meta_client import MetaClient
from clients.video_processor import (
    add_logo_watermark,
    build_character_audio_video,
    build_hindi_branded_video,
    synthesize_tts,
)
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


def _run_drive_folder_to_yt_fb(
    folder_id: str,
    yt_token_file_env: str,
    yt_token_json_env: str,
    fb_page_id: str,
    hour_override: Optional[int] = None,
    force: bool = False,
    allowed_hours: Optional[set[int]] = None,
) -> Dict[str, Any]:
    """Shared helper: download 1 video from Drive, watermark, upload to YT & FB, delete."""
    date_str, hour, _ = get_ist_now()
    eff_hour = hour if hour_override is None else hour_override
    valid_hours = allowed_hours if allowed_hours is not None else config.SLOTS_4X_HOURS
    if eff_hour not in valid_hours and not force:
        return {"skipped": True, "reason": "outside-scheduled-hours", "hour": eff_hour}

    drive = DriveClient()
    files = drive.list_videos(folder_id)
    chosen = pick_video_under_limit(files)
    if not chosen:
        return {"skipped": True, "reason": "no-videos-in-drive-folder", "date": date_str}

    file_id = chosen["id"]
    file_name = chosen.get("name", "video.mp4")
    title, description = build_yt_fb_title_desc(file_name)
    logo_path = Path(__file__).resolve().parent / config.BRAND_LOGO_FILE

    with tempfile.TemporaryDirectory() as tmpdir:
        raw_path = Path(tmpdir) / file_name
        yt_branded_path = Path(tmpdir) / "yt_branded.mp4"
        fb_hindi_path = Path(tmpdir) / "fb_hindi_branded.mp4"

        drive.download_file(file_id, raw_path)
        add_logo_watermark(raw_path, yt_branded_path, logo_path)
        build_hindi_branded_video(
            raw_path, fb_hindi_path, logo_path, fallback_title=title
        )

        yt = YouTubeClient(
            token_file_env=yt_token_file_env,
            token_json_env=yt_token_json_env,
        )
        yt_res = yt.upload_video(
            file_path=yt_branded_path, title=title, description=description
        )

        fb_id = None
        fb_error = None
        try:
            meta = MetaClient()
            fb_res = meta.post_facebook_video_file(
                page_id=fb_page_id,
                video_path=fb_hindi_path,
                title=title,
                description=description,
            )
            fb_id = fb_res.get("id")
        except Exception as exc:  # noqa: BLE001
            fb_error = str(exc)

    drive.delete_file(file_id)
    return {
        "posted": True,
        "deleted_from_drive": True,
        "logo_applied": True,
        "fb_hindi_dubbed": fb_id is not None,
        "file_id": file_id,
        "title": title,
        "youtube_id": yt_res.get("id"),
        "facebook_id": fb_id,
        "facebook_error": fb_error,
    }


def run_drive_to_yt_fb(
    hour_override: Optional[int] = None, force: bool = False
) -> Dict[str, Any]:
    """Post 1 video from Mind Hacks Drive to @surajsumansuraj-f5b & FB surajsumansuraj."""
    return _run_drive_folder_to_yt_fb(
        folder_id=config.DRIVE_YT_FB_FOLDER_ID,
        yt_token_file_env="YT_SURAJSUMANSURAJ_TOKEN_FILE",
        yt_token_json_env="YT_SURAJSUMANSURAJ_TOKEN_JSON",
        fb_page_id=config.FB_PAGE_SURAJSUMANSURAJ,
        hour_override=hour_override,
        force=force,
        allowed_hours=config.DRIVE_YT_FB_HOURS,
    )


def run_drive_reaction_to_yt_fb(
    hour_override: Optional[int] = None, force: bool = False
) -> Dict[str, Any]:
    """Post 1 video from REACTION Drive to @surajthoughts & FB SurajSuman."""
    return _run_drive_folder_to_yt_fb(
        folder_id=config.DRIVE_REACTION_FOLDER_ID,
        yt_token_file_env="YT_SURAJTHOUGHTS_TOKEN_FILE",
        yt_token_json_env="YT_SURAJTHOUGHTS_TOKEN_JSON",
        fb_page_id=config.FB_PAGE_SURAJSUMAN_REACTION,
        hour_override=hour_override,
        force=force,
        allowed_hours=config.DRIVE_REACTION_YT_FB_HOURS,
    )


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


_PAGE_CHARACTERS: Dict[str, str] = {
    "psychology-simplified": "Psychology Guide (calm, clear, science-backed voice)",
    "wealthwise": "Hinglish Money Mentor (relatable, simple Hinglish voice)",
    "the-wealth-lab": "Wealth Strategist (practical, numbers-first voice)",
    "unsolved-science": "Science Detective (curious, investigative voice)",
    "animal-life": "Wild Wonder's Explorer (vivid, awe-inspired nature voice)",
    "football-fifa": "Matchday Analyst (energetic, debate-sparking football voice)",
    "miko": "Anime Storyteller (imaginative, cinematic what-if voice)",
}


def _build_structured_post_prompt(
    account_name: str,
    character: str,
    niche: str,
    date_str: str,
    time_slot: str,
    cta_instruction: str,
    hashtags: str,
    max_words: int = 120,
) -> str:
    """Build a consistent-character 5-part structured prompt (Hook -> Problem -> Breakdown -> Payoff -> CTA)."""
    return (
        f"Write an original post for '{account_name}' using the consistent character and voice: {character}.\n"
        f"Niche: {niche}\n"
        "Follow this exact 5-part structure:\n"
        "1. Hook: 1 short curiosity-sparking or pattern-interrupt line.\n"
        "2. Problem: 1 sentence identifying the target audience's common misconception or struggle.\n"
        "3. Breakdown: 2-3 clear, easy-to-understand sentences explaining the core insight.\n"
        "4. Payoff: 1 memorable takeaway.\n"
        f"5. CTA: {cta_instruction}\n"
        f"Include {hashtags}. Keep total length under {max_words} words. "
        "Return only the ready-to-publish post text.\n\n"
        f"date: {date_str}\ntimeSlot: {time_slot}\naccount: {account_name}"
    )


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
    prompt = _build_structured_post_prompt(
        account_name="@suraj_suman_suraj",
        character="Bhushan Mani Suraj (warm, grounded, inspiring voice)",
        niche="Gratitude, morning/evening prayer, faith, and practical life lessons.",
        date_str=date_str,
        time_slot=active_slot,
        cta_instruction="Ask viewers to comment 'Amen' or share their thought, and follow @suraj_suman_suraj daily.",
        hashtags="5-7 relevant hashtags (#gratefulthankfulblessed #faith #dailyinspiration #motivation #reels)",
        max_words=110,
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
        character = _PAGE_CHARACTERS.get(page.slug, f"{page.name} Host (consistent, engaging voice)")
        prompt = _build_structured_post_prompt(
            account_name=page.name,
            character=character,
            niche=page.niche,
            date_str=date_str,
            time_slot=active_slot,
            cta_instruction=f"End with a specific comment question plus a follow/subscribe CTA for {page.name}.",
            hashtags="3-4 relevant hashtags",
            max_words=120,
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
    prompt = _build_structured_post_prompt(
        account_name="Psychology Simplified",
        character=_PAGE_CHARACTERS["psychology-simplified"],
        niche="Scientifically grounded psychology, cognitive biases, mindset, and everyday human behavior.",
        date_str=date_str,
        time_slot=active_slot,
        cta_instruction="End with a specific reflection question for comments and a follow CTA for Psychology Simplified.",
        hashtags="3-5 relevant hashtags",
        max_words=140,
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

    logo_path = Path(__file__).resolve().parent / config.BRAND_LOGO_FILE

    with tempfile.TemporaryDirectory() as tmpdir:
        raw_path = Path(tmpdir) / "reaction_video.mp4"
        yt_branded_path = Path(tmpdir) / "yt_reaction_branded.mp4"
        fb_hindi_path = Path(tmpdir) / "fb_reaction_hindi_branded.mp4"

        with requests.get(video_url, stream=True, timeout=120) as resp:
            resp.raise_for_status()
            with open(raw_path, "wb") as fh:
                for chunk in resp.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        fh.write(chunk)

        add_logo_watermark(raw_path, yt_branded_path, logo_path)
        build_hindi_branded_video(
            raw_path, fb_hindi_path, logo_path, fallback_title=title
        )

        yt = YouTubeClient(
            token_file_env="YT_SURAJTHOUGHTS_TOKEN_FILE",
            token_json_env="YT_SURAJTHOUGHTS_TOKEN_JSON",
        )
        yt_res = yt.upload_video(
            file_path=yt_branded_path,
            title=title,
            description=desc,
            tags=tag_list,
            notify_subscribers=True,
        )

        meta = MetaClient()
        fb_res = meta.post_facebook_video_file(
            page_id=config.FB_PAGE_SURAJSUMAN_REACTION,
            video_path=fb_hindi_path,
            title=title,
            description=desc,
        )
    return {
        "uploaded": True,
        "logo_applied": True,
        "fb_hindi_dubbed": True,
        "youtube_id": yt_res.get("id"),
        "facebook_id": fb_res.get("id"),
    }


def build_yt_to_fb_post_message(
    channel_name: str,
    title: Optional[str],
    description: Optional[str],
) -> str:
    """Format a Facebook Page post message from a YouTube video's title and description."""
    safe_title = (title or f"New video on {channel_name}!").strip()
    raw_desc = (description or "").strip()
    if not raw_desc:
        return f"{safe_title}\n\nWatch now!"
    first_paragraph = re.split(r"\n\s*\n", raw_desc, maxsplit=1)[0].strip() or raw_desc
    snippet = (
        f"{first_paragraph[:257]}..."
        if len(first_paragraph) > 260
        else first_paragraph
    )
    return f"{safe_title}\n\n{snippet}"


def fetch_youtube_rss_videos(channel_id: str, max_items: int = 10) -> List[Dict[str, str]]:
    """Fetch recent videos from a channel's free public YouTube Atom RSS feed."""
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    resp = requests.get(url, timeout=20)
    resp.raise_for_status()

    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015",
        "media": "http://search.yahoo.com/mrss/",
    }
    root = ET.fromstring(resp.text)
    videos: List[Dict[str, str]] = []
    for entry in root.findall("atom:entry", ns)[:max_items]:
        vid_el = entry.find("yt:videoId", ns)
        title_el = entry.find("atom:title", ns)
        pub_el = entry.find("atom:published", ns)
        desc_el = entry.find("media:group/media:description", ns)
        if vid_el is None or not vid_el.text:
            continue
        video_id = vid_el.text.strip()
        videos.append(
            {
                "id": video_id,
                "title": (title_el.text or "").strip() if title_el is not None else "",
                "description": (desc_el.text or "").strip() if desc_el is not None else "",
                "published": (pub_el.text or "").strip() if pub_el is not None else "",
                "link": f"https://www.youtube.com/watch?v={video_id}",
            }
        )
    return videos


def _load_seen_state(state_path: Path) -> Dict[str, List[str]]:
    if not state_path.exists():
        return {}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {k: list(v) for k, v in data.items() if isinstance(v, list)}
    except Exception:
        pass
    return {}


def _save_seen_state(state_path: Path, state: Dict[str, List[str]]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    trimmed = {k: v[-100:] for k, v in state.items()}
    state_path.write_text(json.dumps(trimmed, indent=2), encoding="utf-8")


def run_yt_to_fb_sync(
    hour_override: Optional[int] = None,
    force: bool = False,
    dry_run: bool = False,
    group_filter: Optional[str] = None,
    exclude_groups: Optional[set[str]] = None,
) -> Dict[str, Any]:
    """Poll free YouTube RSS feeds for configured channels and post new videos to Facebook Pages."""
    del hour_override, force  # Runs on every scheduler tick; deduplicated via state file.
    state_path = Path(__file__).resolve().parent / config.YT_FB_STATE_FILE
    seen_state = _load_seen_state(state_path)

    mappings = config.YOUTUBE_TO_FACEBOOK_MAPPINGS
    if group_filter:
        mappings = [m for m in mappings if m.group == group_filter]
    if exclude_groups:
        mappings = [m for m in mappings if m.group not in exclude_groups]

    meta = None if dry_run else MetaClient()
    summary: Dict[str, Any] = {
        "dry_run": dry_run,
        "group": group_filter or "all",
        "channels_checked": 0,
        "bootstrapped": [],
        "posted": [],
        "errors": [],
    }

    for mapping in mappings:
        summary["channels_checked"] += 1
        try:
            videos = fetch_youtube_rss_videos(mapping.channel_id)
        except Exception as exc:  # noqa: BLE001
            summary["errors"].append(
                {"channel": mapping.channel_name, "stage": "rss_fetch", "error": str(exc)}
            )
            continue

        if mapping.channel_id not in seen_state:
            # First run for this channel: record existing videos so we don't spam old uploads.
            seen_state[mapping.channel_id] = [v["id"] for v in videos]
            if not dry_run:
                _save_seen_state(state_path, seen_state)
            summary["bootstrapped"].append(
                {
                    "channel": mapping.channel_name,
                    "page": mapping.page_name,
                    "recorded_existing": len(videos),
                }
            )
            continue

        known_ids = set(seen_state[mapping.channel_id])
        # RSS is newest-first; reverse so multiple new videos post in chronological order.
        new_videos = [v for v in reversed(videos) if v["id"] not in known_ids]

        for video in new_videos:
            message = build_yt_to_fb_post_message(
                mapping.channel_name, video["title"], video["description"]
            )
            if dry_run:
                summary["posted"].append(
                    {
                        "channel": mapping.channel_name,
                        "page": mapping.page_name,
                        "video_id": video["id"],
                        "title": video["title"],
                        "link": video["link"],
                        "dry_run": True,
                    }
                )
                continue

            try:
                assert meta is not None
                fb_res = meta.post_facebook_link(
                    page_id=mapping.page_id,
                    message=message,
                    link_url=video["link"],
                )
                seen_state[mapping.channel_id].append(video["id"])
                _save_seen_state(state_path, seen_state)
                summary["posted"].append(
                    {
                        "channel": mapping.channel_name,
                        "page": mapping.page_name,
                        "video_id": video["id"],
                        "title": video["title"],
                        "facebook_id": fb_res.get("id"),
                    }
                )
            except Exception as exc:  # noqa: BLE001
                summary["errors"].append(
                    {
                        "channel": mapping.channel_name,
                        "page": mapping.page_name,
                        "video_id": video["id"],
                        "stage": "fb_post",
                        "error": str(exc),
                    }
                )

    return summary


TIER1_AI_VIDEO_PAGES: Tuple[Dict[str, str], ...] = (
    {
        "page_id": "1517203214800793",
        "page_name": "Animal Life",
        "channel_name": "Wild Wonder's Daily",
        "image_file": "animal_life.jpg",
        "voice": "en-US-BrianNeural",
        "character": "Wild Wonder's Explorer",
        "niche": "Wildlife behavior, animal survival secrets, and nature facts",
        "cta": "Comment YES or NO below, and follow Animal Life for daily wildlife mysteries!",
    },
    {
        "page_id": "1464217496764146",
        "page_name": "UnsolvedScience",
        "channel_name": "UnsolvedScience",
        "image_file": "unsolved_science.jpg",
        "voice": "en-US-AndrewNeural",
        "character": "Science Detective",
        "niche": "Mind-bending science mysteries, space paradoxes, and human brain facts",
        "cta": "Which mystery should we solve next? Comment below and follow UnsolvedScience!",
    },
)


def run_tier1_ai_videos(
    hour_override: Optional[int] = None, force: bool = False
) -> Dict[str, Any]:
    """Generate and post structured AI voiceover videos for Tier 1 pages with consistent character."""
    date_str, hour, _ = get_ist_now()
    eff_hour = hour if hour_override is None else hour_override
    if eff_hour not in config.FB_7PAGES_SLOTS and not force:
        return {"skipped": True, "reason": "outside-scheduled-hours", "hour": eff_hour}

    slot_label = config.FB_7PAGES_SLOTS.get(eff_hour, "Daily Feature")
    meta = MetaClient()
    fallback_logo = Path(__file__).resolve().parent / config.BRAND_LOGO_FILE
    posted: List[Dict[str, Any]] = []

    for item in TIER1_AI_VIDEO_PAGES:
        prompt = (
            f"Write a crisp 45-second spoken video script (90-115 words, plain spoken English only, "
            f"no stage directions or markdown) for {item['channel_name']} hosted by {item['character']}.\n"
            f"Niche: {item['niche']}\nSlot: {slot_label} ({date_str})\n"
            "Follow this exact 5-part structure:\n"
            "1. Pattern-interrupt hook (1 short question or surprising fact)\n"
            "2. Common audience misconception/problem\n"
            "3. Clear 2-point explanation in simple everyday words\n"
            "4. Satisfying payoff takeaway\n"
            f"5. End with this exact CTA: {item['cta']}"
        )
        fallback_script = (
            f"Have you ever wondered why nature and science still surprise experts every single day? "
            f"Most people skip the real reason behind {item['niche'].lower()}. "
            f"Here is the simple truth: small hidden patterns drive the biggest outcomes we see around us. "
            f"{item['cta']}"
        )
        script = generate_post_text(prompt, fallback_script)
        title = f"{item['channel_name']} — {slot_label}"

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            img_path = tmp_path / item["image_file"]
            audio_path = tmp_path / "voiceover.mp3"
            video_path = tmp_path / "tier1_ai_video.mp4"

            card_url = f"{config.CARD_BASE_URL}/{item['image_file']}"
            try:
                resp = requests.get(card_url, timeout=30)
                resp.raise_for_status()
                img_path.write_bytes(resp.content)
            except Exception:  # noqa: BLE001
                img_path = fallback_logo

            synthesize_tts(script, audio_path, voice=item["voice"])
            build_character_audio_video(img_path, audio_path, video_path)

            fb_res = meta.post_facebook_video_file(
                page_id=item["page_id"],
                video_path=video_path,
                title=title,
                description=f"{script}\n\n#shorts #viral",
            )
            posted.append(
                {
                    "page": item["page_name"],
                    "character": item["character"],
                    "voice": item["voice"],
                    "facebook_id": fb_res.get("id"),
                }
            )

    return {"posted_count": len(posted), "results": posted}
