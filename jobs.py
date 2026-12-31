"""Job definitions migrated from Zapier scheduled and webhook workflows."""

import csv
import json
import math
import re
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import requests

import config
from clients.ai_client import generate_post_text
from clients.drive_client import DriveClient, pick_video_under_limit
from clients.meta_client import MetaClient
from clients.video_processor import (
    add_logo_watermark,
    add_top_left_brand_logo,
    add_top_right_logo_and_outro,
    build_character_audio_video,
    build_hindi_branded_video,
    probe_media_info,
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
            file_path=yt_branded_path,
            title=title,
            description=description,
            privacy_status="private",
            publish_at_utc=None,
            approve_public=False,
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

    return {
        "posted": True,
        "deleted_from_drive": False,
        "privacy_status": "private",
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
    """Disabled: surajsumansuraj permanently excluded from automation per user request."""
    del hour_override, force
    return {
        "skipped": True,
        "reason": "surajsumansuraj permanently excluded from automation per user request.",
    }


def run_drive_reaction_to_yt_fb(
    hour_override: Optional[int] = None, force: bool = False
) -> Dict[str, Any]:
    """Deprecated legacy job disabled to prevent wrong-logo or duplicate uploads onto @surajthoughts."""
    del hour_override, force
    return {
        "skipped": True,
        "reason": "Replaced by run_surajthoughts_drive_shorts using Surajthoughts folder and top-left branding.",
    }


def normalize_story_key(filename: Optional[str]) -> str:
    """Normalize a Drive video filename (NFKD + strip Hindi nukta) to catch repeat story copies."""
    stem = Path(filename or "").stem
    decomposed = unicodedata.normalize("NFKD", stem)
    # Strip combining Hindi nukta (\u093c) & zero-width chars so माफ़==माफ and पहाड़े==पहाड़े
    no_nukta = "".join(ch for ch in decomposed if ch not in ("\u093c", "\u200c", "\u200d"))
    canonical = unicodedata.normalize("NFC", no_nukta)
    no_tags = re.sub(r"#[\w\u0900-\u097F]+", " ", canonical)
    no_copy = re.sub(r"\(\s*\d+\s*\)", " ", no_tags)
    no_part = re.sub(r"\bpart\s*\d+\b", " ", no_copy, flags=re.IGNORECASE)
    cleaned = re.sub(r"[^\w\u0900-\u097F]+", "", no_part.lower())
    return cleaned[:18] or re.sub(r"[^\w\u0900-\u097F]+", "", canonical.lower())[:18]


def build_surajthoughts_short_meta(filename: Optional[str]) -> Tuple[str, str, List[str]]:
    """Create clean Hindi Shorts title, description, and tags strictly for @surajthoughts."""
    raw = Path(filename or "प्रेरणादायक विचार").stem.strip()
    no_copy = re.sub(r"\s*\(\s*\d+\s*\)\s*$", "", raw)
    # Strip trailing hashtag cluster for a clean headline while ensuring #Shorts
    head = re.sub(r"(#[\w\u0900-\u097F]+\s*)+$", "", no_copy).strip(" .,|-–—")
    head = re.sub(r"\s+", " ", head).strip() or "प्रेरणादायक हिंदी विचार"
    if len(head) > 88:
        head = head[:85].rstrip(" ,.;-") + "..."
    title = f"{head} #Shorts" if "#short" not in head.lower() else head
    description = (
        f"{head}\n\n"
        "ऐसे ही शांत और प्रेरक हिंदी विचारों के लिए @surajthoughts को Subscribe करें।\n\n"
        "#Shorts #Surajthoughts #HindiThoughts #Motivation #LifeLessons"
    )
    tags = ["surajthoughts", "hindi motivation", "hindi story", "life lessons", "shorts"]
    return title[:100], description, tags


LEDGER_FIELDNAMES = [
    "record_type",
    "slot_key",
    "channel",
    "status",
    "file_id",
    "file_name",
    "story_key",
    "md5_checksum",
    "title",
    "youtube_id",
    "youtube_url",
    "uploaded_at_ist",
    "published_at_ist",
    "delete_after_ist",
    "deleted_from_drive_at_ist",
    "duplicate_reason",
    "duplicate_of_ref",
    "detected_at_ist",
]


def _parse_utc_iso(value: Optional[str]) -> Optional[datetime]:
    """Parse an ISO-8601 UTC string into an aware UTC datetime."""
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _utc_to_ist_str(value: Optional[str]) -> str:
    """Format an ISO timestamp as `YYYY-MM-DD HH:MM:SS IST` when parseable."""
    dt = _parse_utc_iso(value)
    return dt.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S IST") if dt else ""


def _upsert_surajthoughts_ledger_rows(csv_path: Path, updates: List[Dict[str, Any]]) -> None:
    """Persist publish, duplicate-block, and 2h-cleanup rows to permanent CSV ledger."""
    if not updates:
        return
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    existing: List[Dict[str, str]] = []
    if csv_path.exists():
        with open(csv_path, newline="", encoding="utf-8") as fh:
            existing = list(csv.DictReader(fh))

    index_map = {
        (row.get("record_type", ""), row.get("file_id", "")): i
        for i, row in enumerate(existing)
        if row.get("file_id")
    }
    for upd in updates:
        key = (str(upd.get("record_type", "")), str(upd.get("file_id", "")))
        clean_row = {k: str(upd.get(k, "") or "") for k in LEDGER_FIELDNAMES}
        if key in index_map:
            idx = index_map[key]
            for k, val in clean_row.items():
                if val:
                    existing[idx][k] = val
        else:
            index_map[key] = len(existing)
            existing.append(clean_row)

    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=LEDGER_FIELDNAMES)
        writer.writeheader()
        writer.writerows(existing)


def _load_drive_state(path: Path) -> Dict[str, Any]:
    default_state = {
        "completed_slots": [],
        "completed_long_dates": [],
        "long_completed_titles": [],
        "uploaded_file_ids": [],
        "uploaded_story_keys": [],
        "uploaded_md5s": [],
        "pending_drive_deletions": [],
        "duplicate_records": [],
        "deleted_history": [],
        "history": [],
        "long_history": [],
    }
    if not path.exists():
        return default_state
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        for key, empty_val in default_state.items():
            data.setdefault(key, list(empty_val))
        return data
    except Exception:
        return default_state


def _save_drive_state(path: Path, state: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Keep permanent dedup keys (`uploaded_file_ids`, `uploaded_story_keys`, `uploaded_md5s`, `duplicate_records`) unbounded
    state["completed_slots"] = state["completed_slots"][-200:]
    state["completed_long_dates"] = state.get("completed_long_dates", [])[-200:]
    state["long_completed_titles"] = state.get("long_completed_titles", [])[-200:]
    state["history"] = state["history"][-250:]
    state["long_history"] = state.get("long_history", [])[-200:]
    state["deleted_history"] = state.get("deleted_history", [])[-300:]
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def resolve_surajthoughts_due_slot(
    now_ist: datetime,
    completed_slots: Set[str],
    slot_hour: Optional[int] = None,
    force: bool = False,
) -> Optional[Dict[str, Any]]:
    """Determine which daily IST slot (9, 13, 21) should be uploaded/scheduled now."""
    allowed_hours = config.SURAJTHOUGHTS_SHORTS_HOURS_IST
    date_str = now_ist.strftime("%Y-%m-%d")

    if force:
        h = int(slot_hour) if slot_hour in allowed_hours else min(
            allowed_hours, key=lambda x: (x - now_ist.hour) % 24
        )
        target_dt = datetime(now_ist.year, now_ist.month, now_ist.day, h, 0, 0, tzinfo=IST)
        if target_dt < now_ist - timedelta(hours=1):
            target_dt += timedelta(days=1)
        s_date = target_dt.strftime("%Y-%m-%d")
        s_key = f"{s_date}_{h:02d}"
        pub_utc = (
            target_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            if target_dt >= now_ist + timedelta(minutes=2)
            else None
        )
        return {"slot_hour": h, "slot_key": s_key, "target_ist": target_dt.isoformat(), "publish_at_utc": pub_utc}

    for h in allowed_hours:
        s_key = f"{date_str}_{h:02d}"
        if s_key in completed_slots:
            continue
        target_dt = datetime(now_ist.year, now_ist.month, now_ist.day, h, 0, 0, tzinfo=IST)
        # Allow up to 55m early (to schedule exact publishAt) and 175m late catch-up so cron delays never skip a slot
        end_of_day_cap = datetime(now_ist.year, now_ist.month, now_ist.day, 23, 55, 0, tzinfo=IST)
        late_limit = min(target_dt + timedelta(minutes=175), end_of_day_cap)
        if target_dt - timedelta(minutes=55) <= now_ist <= late_limit:
            pub_utc = (
                target_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                if target_dt >= now_ist + timedelta(minutes=2)
                else None
            )
            return {"slot_hour": h, "slot_key": s_key, "target_ist": target_dt.isoformat(), "publish_at_utc": pub_utc}
    return None


def select_surajthoughts_drive_candidates(
    files: List[Dict[str, Any]],
    known_story_keys: Set[str],
    uploaded_file_ids: Set[str],
    known_md5s: Optional[Set[str]] = None,
    skipped_out: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[List[Dict[str, Any]], int]:
    """Return prioritized vertical Shorts candidates (<=60s first, then <=180s), auto-skipping duplicates."""
    seen_batch_keys: Dict[str, str] = {}
    seen_batch_md5s: Dict[str, str] = {}
    md5_blocklist = {m for m in (known_md5s or set()) if m}
    tier1_under_60: List[Dict[str, Any]] = []
    tier2_under_180: List[Dict[str, Any]] = []
    skipped_dups = 0

    for item in files:
        fid = str(item.get("id", ""))
        if not fid:
            continue
        name = str(item.get("name", ""))
        skey = normalize_story_key(name)
        md5 = str(item.get("md5Checksum", "") or "")

        dup_reason = ""
        dup_ref = ""
        if fid in uploaded_file_ids:
            dup_reason = "already_uploaded_file_id"
            dup_ref = fid
        elif md5 and md5 in md5_blocklist:
            dup_reason = "duplicate_md5_published"
            dup_ref = md5
        elif md5 and md5 in seen_batch_md5s:
            dup_reason = "duplicate_md5_in_drive_folder"
            dup_ref = seen_batch_md5s[md5]
        elif skey and skey in known_story_keys:
            dup_reason = "duplicate_story_key_published"
            dup_ref = skey
        elif skey and skey in seen_batch_keys:
            dup_reason = "duplicate_story_key_in_drive_folder"
            dup_ref = seen_batch_keys[skey]

        if dup_reason:
            skipped_dups += 1
            if skipped_out is not None:
                skipped_out.append(
                    {
                        "file_id": fid,
                        "file_name": name,
                        "story_key": skey,
                        "md5_checksum": md5,
                        "duplicate_reason": dup_reason,
                        "duplicate_of_ref": dup_ref,
                    }
                )
            continue

        vm = item.get("videoMediaMetadata") or {}
        try:
            w = int(vm.get("width") or 0)
            h = int(vm.get("height") or 0)
        except (TypeError, ValueError):
            w, h = 0, 0
        if w > 0 and h > 0 and w > h:
            # Skip horizontal clips from Shorts queue
            continue

        try:
            dur_s = float(vm.get("durationMillis") or 0.0) / 1000.0
        except (TypeError, ValueError):
            dur_s = 0.0
        if dur_s > config.SURAJTHOUGHTS_MAX_SHORT_SEC:
            continue

        if skey:
            seen_batch_keys[skey] = fid
        if md5:
            seen_batch_md5s[md5] = fid
        enriched = {**item, "_story_key": skey, "_meta_dur": dur_s, "_md5": md5}
        if 0 < dur_s <= config.SURAJTHOUGHTS_PRIORITY_SHORT_SEC:
            tier1_under_60.append(enriched)
        else:
            tier2_under_180.append(enriched)

    return tier1_under_60 + tier2_under_180, skipped_dups


def _record_surajthoughts_duplicates(
    state: Dict[str, Any],
    csv_path: Path,
    skipped_items: List[Dict[str, Any]],
    detected_ist: str,
) -> int:
    """Persist blocked duplicate Drive clips into state + permanent CSV ledger."""
    if not skipped_items:
        return 0
    existing_by_id = {
        str(r.get("file_id", "")): r
        for r in state.get("duplicate_records", [])
        if r.get("file_id")
    }
    ledger_updates: List[Dict[str, Any]] = []
    added = 0
    for item in skipped_items:
        fid = item["file_id"]
        if fid not in existing_by_id:
            added += 1
        rec = existing_by_id.get(fid, {})
        rec.update(
            {
                "file_id": fid,
                "file_name": item.get("file_name", ""),
                "story_key": item.get("story_key", ""),
                "md5_checksum": item.get("md5_checksum", ""),
                "duplicate_reason": item.get("duplicate_reason", ""),
                "duplicate_of_ref": item.get("duplicate_of_ref", ""),
                "first_detected_ist": rec.get("first_detected_ist") or detected_ist,
                "last_seen_ist": detected_ist,
                "status": "BLOCKED_DUPLICATE",
            }
        )
        existing_by_id[fid] = rec
        ledger_updates.append(
            {
                "record_type": "DUPLICATE_SKIPPED",
                "channel": "@surajthoughts",
                "status": "BLOCKED_DUPLICATE",
                "file_id": fid,
                "file_name": item.get("file_name", ""),
                "story_key": item.get("story_key", ""),
                "md5_checksum": item.get("md5_checksum", ""),
                "duplicate_reason": item.get("duplicate_reason", ""),
                "duplicate_of_ref": item.get("duplicate_of_ref", ""),
                "detected_at_ist": detected_ist,
            }
        )
    state["duplicate_records"] = list(existing_by_id.values())
    _upsert_surajthoughts_ledger_rows(csv_path, ledger_updates)
    return added


def cleanup_published_surajthoughts_drive_files(
    hour_override: Optional[int] = None,
    force: bool = False,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Delete Drive source files >=2h AFTER actual YouTube publish time while preserving permanent duplicate records."""
    del hour_override
    repo_root = Path(__file__).resolve().parent
    state_path = repo_root / config.SURAJTHOUGHTS_DRIVE_STATE_FILE
    csv_path = repo_root / config.SURAJTHOUGHTS_LEDGER_CSV
    state = _load_drive_state(state_path)
    pending = list(state.get("pending_drive_deletions", []))
    if not pending:
        return {"deleted": [], "waiting": [], "deleted_count": 0, "waiting_count": 0, "dry_run": dry_run}

    now_utc = datetime.now(timezone.utc)
    now_utc_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    now_ist_str = now_utc.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S IST")
    wait_hours = float(getattr(config, "SURAJTHOUGHTS_DELETE_AFTER_PUBLISH_HOURS", 2.0))

    drive = None if dry_run else DriveClient()
    still_pending: List[Dict[str, Any]] = []
    deleted_now: List[Dict[str, Any]] = []
    waiting_list: List[Dict[str, Any]] = []
    ledger_updates: List[Dict[str, Any]] = []

    for item in pending:
        fid = str(item.get("file_id", ""))
        pub_dt = _parse_utc_iso(item.get("published_at_utc")) or _parse_utc_iso(item.get("uploaded_at_utc")) or now_utc
        del_after_dt = _parse_utc_iso(item.get("delete_after_utc")) or (pub_dt + timedelta(hours=wait_hours))

        if not force and now_utc < del_after_dt:
            still_pending.append(item)
            waiting_list.append(
                {
                    "file_id": fid,
                    "file_name": item.get("file_name", ""),
                    "youtube_id": item.get("youtube_id", ""),
                    "delete_after_ist": del_after_dt.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S IST"),
                    "remaining_minutes": round((del_after_dt - now_utc).total_seconds() / 60.0, 1),
                }
            )
            continue

        # Lock permanent duplicate keys BEFORE deleting the Drive source file
        if fid and fid not in state["uploaded_file_ids"]:
            state["uploaded_file_ids"].append(fid)
        skey = str(item.get("story_key", ""))
        if skey and skey not in state["uploaded_story_keys"]:
            state["uploaded_story_keys"].append(skey)
        md5 = str(item.get("md5_checksum", ""))
        if md5 and md5 not in state["uploaded_md5s"]:
            state["uploaded_md5s"].append(md5)

        if dry_run:
            deleted_now.append(
                {
                    "file_id": fid,
                    "file_name": item.get("file_name", ""),
                    "youtube_id": item.get("youtube_id", ""),
                    "would_delete_after_ist": del_after_dt.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S IST"),
                }
            )
            still_pending.append(item)
            continue

        removed = drive.delete_file(fid) if drive else False
        del_status = "DELETED_FROM_DRIVE_AFTER_2H" if removed else "ALREADY_MISSING_IN_DRIVE"
        done_entry = {
            **item,
            "deleted_from_drive_at_utc": now_utc_iso,
            "deleted_from_drive_at_ist": now_ist_str,
            "delete_status": del_status,
        }
        state["deleted_history"].append(done_entry)
        for hist in state.get("history", []):
            if hist.get("file_id") == fid:
                hist["deleted_from_drive_at_utc"] = now_utc_iso
                hist["delete_status"] = del_status

        ledger_updates.append(
            {
                "record_type": "PUBLISHED",
                "slot_key": item.get("slot_key", ""),
                "channel": "@surajthoughts",
                "status": del_status,
                "file_id": fid,
                "file_name": item.get("file_name", ""),
                "story_key": skey,
                "md5_checksum": md5,
                "youtube_id": item.get("youtube_id", ""),
                "youtube_url": f"https://youtu.be/{item.get('youtube_id', '')}" if item.get("youtube_id") else "",
                "published_at_ist": _utc_to_ist_str(pub_dt.strftime("%Y-%m-%dT%H:%M:%SZ")),
                "delete_after_ist": del_after_dt.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S IST"),
                "deleted_from_drive_at_ist": now_ist_str,
            }
        )
        deleted_now.append(
            {
                "file_id": fid,
                "file_name": item.get("file_name", ""),
                "youtube_id": item.get("youtube_id", ""),
                "delete_status": del_status,
                "deleted_from_drive_at_ist": now_ist_str,
            }
        )

    if not dry_run:
        state["pending_drive_deletions"] = still_pending
        _save_drive_state(state_path, state)
        _upsert_surajthoughts_ledger_rows(csv_path, ledger_updates)

    return {
        "dry_run": dry_run,
        "deleted": deleted_now,
        "waiting": waiting_list,
        "deleted_count": len(deleted_now),
        "waiting_count": len(waiting_list),
        "ledger_csv": str(csv_path),
    }


def run_surajthoughts_drive_shorts(
    hour_override: Optional[int] = None,
    minute_override: Optional[int] = None,
    force: bool = False,
    dry_run: bool = False,
    slot_hour: Optional[int] = None,
    approve_public: bool = False,
) -> Dict[str, Any]:
    """Download 1 unique Short from Surajthoughts Drive, add top-right logo + subscribe outro, upload Private-first unless approved."""
    if getattr(config, "YOUTUBE_EMERGENCY_HOLD", False) and not dry_run:
        return {
            "skipped": True,
            "reason": "YOUTUBE_EMERGENCY_HOLD active — uploads paused pending Studio audit & approval.",
        }
    cleanup_summary: Dict[str, Any] = {}
    try:
        cleanup_summary = cleanup_published_surajthoughts_drive_files(dry_run=dry_run)
    except Exception as exc:  # noqa: BLE001
        cleanup_summary = {"error": str(exc)}

    now_ist = datetime.now(IST)
    if hour_override is not None or minute_override is not None:
        now_ist = now_ist.replace(
            hour=now_ist.hour if hour_override is None else int(hour_override),
            minute=now_ist.minute if minute_override is None else int(minute_override),
            second=0,
            microsecond=0,
        )

    repo_root = Path(__file__).resolve().parent
    state_path = repo_root / config.SURAJTHOUGHTS_DRIVE_STATE_FILE
    csv_path = repo_root / config.SURAJTHOUGHTS_LEDGER_CSV
    state = _load_drive_state(state_path)
    slot_info = resolve_surajthoughts_due_slot(
        now_ist=now_ist,
        completed_slots=set(state.get("completed_slots", [])),
        slot_hour=slot_hour,
        force=force,
    )
    if not slot_info:
        return {
            "skipped": True,
            "reason": "outside-slot-window-or-slot-already-done",
            "ist_now": now_ist.isoformat(timespec="minutes"),
            "cleanup_2h": cleanup_summary,
        }

    logo_path = repo_root / config.SURAJTHOUGHTS_LOGO_FILE
    if not logo_path.exists():
        raise FileNotFoundError(f"HARD STOP: Surajthoughts brand logo missing at {logo_path}")
    outro_voice_path = repo_root / config.SURAJTHOUGHTS_OUTRO_VOICE_FILE
    sub_pill_path = repo_root / config.SURAJTHOUGHTS_SUBSCRIBE_PILL_FILE
    outro_dur = (
        float(probe_media_info(outro_voice_path).get("duration_sec", 0.0))
        if outro_voice_path.exists()
        else 0.0
    )

    drive = DriveClient()
    files = drive.list_videos(config.DRIVE_SURAJTHOUGHTS_FOLDER_ID)
    uploaded_sub_videos = drive.list_subfolder_videos(
        config.DRIVE_SURAJTHOUGHTS_FOLDER_ID, config.SURAJTHOUGHTS_UPLOADED_SUBFOLDER
    )
    known_keys: Set[str] = set(state.get("uploaded_story_keys", [])) | {
        normalize_story_key(v.get("name")) for v in uploaded_sub_videos if v.get("name")
    }
    known_md5s: Set[str] = set(state.get("uploaded_md5s", [])) | {
        str(v.get("md5Checksum")) for v in uploaded_sub_videos if v.get("md5Checksum")
    }
    skipped_details: List[Dict[str, Any]] = []
    candidates, skipped_dups = select_surajthoughts_drive_candidates(
        files=files,
        known_story_keys=known_keys,
        uploaded_file_ids=set(state.get("uploaded_file_ids", [])),
        known_md5s=known_md5s,
        skipped_out=skipped_details,
    )
    detected_ist = now_ist.strftime("%Y-%m-%d %H:%M:%S IST")
    if not dry_run and skipped_details:
        _record_surajthoughts_duplicates(state, csv_path, skipped_details, detected_ist)

    if not candidates:
        if not dry_run:
            _save_drive_state(state_path, state)
        return {
            "skipped": True,
            "reason": "no-eligible-unique-short-in-drive-folder",
            "total_in_folder": len(files),
            "duplicates_skipped": skipped_dups,
            "cleanup_2h": cleanup_summary,
        }

    chosen = None
    media_info: Dict[str, Any] = {}
    yt_res: Dict[str, Any] = {}
    moved_folder_id = ""
    chosen_title = ""

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_dir = Path(tmpdir)
        for cand in candidates[:8]:
            raw_path = tmp_dir / f"{cand['id']}_raw.mp4"
            drive.download_file(cand["id"], raw_path)
            info = probe_media_info(raw_path)
            if info["width"] > info["height"]:
                continue
            if info["duration_sec"] + outro_dur > 180.0:
                continue
            chosen = cand
            media_info = info
            chosen_title, description, tags = build_surajthoughts_short_meta(cand.get("name"))
            if dry_run:
                return {
                    "dry_run": True,
                    "slot": slot_info,
                    "selected_file_id": cand["id"],
                    "selected_name": cand.get("name"),
                    "story_key": cand["_story_key"],
                    "md5_checksum": cand.get("md5Checksum", ""),
                    "media_info": media_info,
                    "outro_duration_sec": outro_dur,
                    "estimated_final_duration_sec": round(info["duration_sec"] + outro_dur, 2),
                    "logo_position": config.SURAJTHOUGHTS_LOGO_POSITION,
                    "title": chosen_title,
                    "description": description,
                    "tags": tags,
                    "logo_path": str(logo_path),
                    "outro_voice_path": str(outro_voice_path) if outro_voice_path.exists() else "",
                    "candidates_remaining": len(candidates),
                    "duplicates_skipped": skipped_dups,
                    "cleanup_2h": cleanup_summary,
                }

            branded_path = tmp_dir / f"{cand['id']}_surajthoughts_1080x1920.mp4"
            add_top_right_logo_and_outro(
                input_video=raw_path,
                output_video=branded_path,
                logo_path=logo_path,
                outro_voice_path=outro_voice_path if outro_voice_path.exists() else None,
                subscribe_pill_path=sub_pill_path if sub_pill_path.exists() else None,
                target_width=1080,
                target_height=1920,
                margin_px=24,
                logo_width_pct=36,
                opacity=0.94,
            )

            can_publish = bool(
                (approve_public or getattr(config, "SURAJTHOUGHTS_APPROVE_PUBLIC", False))
                and not getattr(config, "YOUTUBE_EMERGENCY_HOLD", False)
            )
            yt = YouTubeClient(
                token_file_env="YT_SURAJTHOUGHTS_TOKEN_FILE",
                token_json_env="YT_SURAJTHOUGHTS_TOKEN_JSON",
            )
            yt_res = yt.upload_video(
                file_path=branded_path,
                title=chosen_title,
                description=description,
                tags=tags,
                privacy_status="public" if can_publish else "private",
                default_language="hi",
                category_id="27",
                publish_at_utc=slot_info["publish_at_utc"] if can_publish else None,
                expected_channel_id="UCRgsMbrQxx5taF40M9tONiA",
                approve_public=can_publish,
            )
            moved_folder_id = drive.ensure_subfolder(
                config.DRIVE_SURAJTHOUGHTS_FOLDER_ID,
                config.SURAJTHOUGHTS_UPLOADED_SUBFOLDER,
            )
            drive.move_file_to_folder(
                cand["id"],
                config.DRIVE_SURAJTHOUGHTS_FOLDER_ID,
                moved_folder_id,
            )
            break

    if not chosen:
        return {
            "skipped": True,
            "reason": "all-probed-candidates-outside-shorts-bounds",
            "cleanup_2h": cleanup_summary,
        }

    uploaded_utc = datetime.now(timezone.utc)
    uploaded_utc_iso = uploaded_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    can_publish = bool(
        (approve_public or getattr(config, "SURAJTHOUGHTS_APPROVE_PUBLIC", False))
        and not getattr(config, "YOUTUBE_EMERGENCY_HOLD", False)
    )
    published_utc_iso = (slot_info["publish_at_utc"] if can_publish else None) or uploaded_utc_iso
    pub_dt = _parse_utc_iso(published_utc_iso) or uploaded_utc
    wait_hours = float(getattr(config, "SURAJTHOUGHTS_DELETE_AFTER_PUBLISH_HOURS", 2.0))
    delete_after_utc_iso = (pub_dt + timedelta(hours=wait_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    yt_id = str(yt_res.get("id", "") or "")
    yt_url = f"https://youtu.be/{yt_id}" if yt_id else ""
    md5 = str(chosen.get("md5Checksum", "") or "")

    if slot_info["slot_key"] not in state["completed_slots"]:
        state["completed_slots"].append(slot_info["slot_key"])
    if chosen["id"] not in state["uploaded_file_ids"]:
        state["uploaded_file_ids"].append(chosen["id"])
    if chosen["_story_key"] not in state["uploaded_story_keys"]:
        state["uploaded_story_keys"].append(chosen["_story_key"])
    if md5 and md5 not in state["uploaded_md5s"]:
        state["uploaded_md5s"].append(md5)

    pending_entry = {
        "file_id": chosen["id"],
        "file_name": chosen.get("name", ""),
        "story_key": chosen["_story_key"],
        "md5_checksum": md5,
        "youtube_id": yt_id,
        "youtube_url": yt_url,
        "slot_key": slot_info["slot_key"],
        "uploaded_at_utc": uploaded_utc_iso,
        "published_at_utc": published_utc_iso,
        "delete_after_utc": delete_after_utc_iso,
        "uploaded_subfolder_id": moved_folder_id,
        "privacy_status": "public" if can_publish else "private",
    }
    if can_publish:
        state["pending_drive_deletions"].append(pending_entry)
    state["history"].append(
        {
            "uploaded_at_ist": now_ist.isoformat(timespec="seconds"),
            "slot_key": slot_info["slot_key"],
            "publish_at_utc": slot_info["publish_at_utc"] or "immediate_public",
            "published_at_utc": published_utc_iso,
            "delete_after_utc": delete_after_utc_iso,
            "file_id": chosen["id"],
            "file_name": chosen.get("name", ""),
            "story_key": chosen["_story_key"],
            "md5_checksum": md5,
            "duration_sec": media_info.get("duration_sec", 0.0),
            "youtube_id": yt_id,
            "moved_to_uploaded_folder": moved_folder_id,
            "delete_status": "PENDING_DELETE_2H",
        }
    )
    _save_drive_state(state_path, state)
    _upsert_surajthoughts_ledger_rows(
        csv_path,
        [
            {
                "record_type": "PUBLISHED",
                "slot_key": slot_info["slot_key"],
                "channel": "@surajthoughts",
                "status": "PENDING_DELETE_2H",
                "file_id": chosen["id"],
                "file_name": chosen.get("name", ""),
                "story_key": chosen["_story_key"],
                "md5_checksum": md5,
                "title": chosen_title,
                "youtube_id": yt_id,
                "youtube_url": yt_url,
                "uploaded_at_ist": now_ist.strftime("%Y-%m-%d %H:%M:%S IST"),
                "published_at_ist": _utc_to_ist_str(published_utc_iso),
                "delete_after_ist": _utc_to_ist_str(delete_after_utc_iso),
                "detected_at_ist": detected_ist,
            }
        ],
    )

    return {
        "posted": True,
        "channel": "@surajthoughts",
        "slot": slot_info,
        "file_id": chosen["id"],
        "file_name": chosen.get("name", ""),
        "duration_sec": round(media_info.get("duration_sec", 0.0) + outro_dur, 2),
        "logo_applied": config.SURAJTHOUGHTS_LOGO_POSITION,
        "outro_voice_added": outro_voice_path.exists(),
        "moved_to_subfolder": config.SURAJTHOUGHTS_UPLOADED_SUBFOLDER,
        "uploaded_subfolder_id": moved_folder_id,
        "youtube_id": yt_id,
        "youtube_url": yt_url,
        "delete_after_ist": _utc_to_ist_str(delete_after_utc_iso),
        "duplicates_skipped": skipped_dups,
        "cleanup_2h": cleanup_summary,
    }


def run_surajthoughts_alternate_long(
    hour_override: Optional[int] = None,
    minute_override: Optional[int] = None,
    force: bool = False,
    dry_run: bool = False,
    approve_public: bool = False,
) -> Dict[str, Any]:
    """Upload one <15-minute (every-2-days, 7:00 PM IST) Long video strictly for @surajthoughts."""
    if getattr(config, "YOUTUBE_EMERGENCY_HOLD", False) and not dry_run:
        return {
            "skipped": True,
            "reason": "YOUTUBE_EMERGENCY_HOLD active — @surajthoughts Long uploads paused.",
        }

    from clients import surajthoughts_long_builder  # noqa: PLC0415

    now_ist = datetime.now(IST)
    if hour_override is not None or minute_override is not None:
        now_ist = now_ist.replace(
            hour=now_ist.hour if hour_override is None else int(hour_override),
            minute=now_ist.minute if minute_override is None else int(minute_override),
            second=0,
            microsecond=0,
        )

    repo_root = Path(__file__).resolve().parent
    state_path = repo_root / config.SURAJTHOUGHTS_DRIVE_STATE_FILE
    csv_path = repo_root / config.SURAJTHOUGHTS_LEDGER_CSV
    state = _load_drive_state(state_path)
    completed_dates = set(state.get("completed_long_dates", []))
    slot_info = surajthoughts_long_builder.resolve_long_due_slot(
        now_ist=now_ist, completed_long_dates=completed_dates, force=force
    )
    if not slot_info:
        return {
            "skipped": True,
            "reason": "every-2-days Long not due yet or outside 7 PM IST window",
            "ist_now": now_ist.isoformat(timespec="minutes"),
            "completed_long_dates": sorted(completed_dates)[-5:],
        }

    known_titles = set(state.get("long_completed_titles", []))
    for row in state.get("long_history", []):
        if row.get("title"):
            known_titles.add(str(row["title"]))

    if dry_run:
        spec = surajthoughts_long_builder.pick_unique_long_spec(
            known_titles, slot_info["date_str"], allow_gemini=False
        )
        return {
            "dry_run": True,
            "channel": "@surajthoughts",
            "cadence": "every_2_days",
            "max_minutes": config.SURAJTHOUGHTS_LONG_MAX_MINUTES,
            "slot": slot_info,
            "planned_title": spec["title"],
            "chapters_count": len(spec["chapters"]),
            "source": spec.get("source"),
        }

    with tempfile.TemporaryDirectory() as tmpdir:
        pkg = surajthoughts_long_builder.build_surajthoughts_long_package(
            repo_root=repo_root,
            work_dir=Path(tmpdir),
            known_titles=known_titles,
            today_str=slot_info["date_str"],
            allow_gemini=True,
        )
        can_publish = bool(
            (approve_public or getattr(config, "SURAJTHOUGHTS_APPROVE_PUBLIC", False))
            and not getattr(config, "YOUTUBE_EMERGENCY_HOLD", False)
        )
        yt = YouTubeClient(
            token_file_env="YT_SURAJTHOUGHTS_TOKEN_FILE",
            token_json_env="YT_SURAJTHOUGHTS_TOKEN_JSON",
        )
        yt_res = yt.upload_video(
            file_path=pkg["mp4_path"],
            title=pkg["title"],
            description=pkg["description"],
            tags=pkg["tags"],
            privacy_status="public" if can_publish else "private",
            default_language="hi",
            category_id="27",
            publish_at_utc=slot_info["publish_at_utc"] if can_publish else None,
            contains_synthetic_media=True,
            expected_channel_id="UCRgsMbrQxx5taF40M9tONiA",
            approve_public=can_publish,
        )
        yt_id = str(yt_res.get("id", "") or "")
        if yt_id and pkg.get("thumbnail_path"):
            try:
                yt.set_thumbnail(yt_id, pkg["thumbnail_path"])
            except Exception:
                pass

    yt_url = f"https://youtu.be/{yt_id}" if yt_id else ""
    uploaded_utc_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    pub_iso = (slot_info["publish_at_utc"] if can_publish else None) or uploaded_utc_iso
    if slot_info["date_str"] not in state["completed_long_dates"]:
        state["completed_long_dates"].append(slot_info["date_str"])
    if pkg["title"] not in state["long_completed_titles"]:
        state["long_completed_titles"].append(pkg["title"])
    state["long_history"].append(
        {
            "uploaded_at_ist": now_ist.isoformat(timespec="seconds"),
            "slot_date": slot_info["date_str"],
            "publish_at_utc": slot_info["publish_at_utc"] or ("immediate_public" if can_publish else "private"),
            "title": pkg["title"],
            "duration_sec": pkg["duration_sec"],
            "source": pkg["source"],
            "youtube_id": yt_id,
            "youtube_url": yt_url,
            "privacy_status": ("scheduled" if (can_publish and slot_info["publish_at_utc"]) else ("public" if can_publish else "private")),
        }
    )
    _save_drive_state(state_path, state)
    _upsert_surajthoughts_ledger_rows(
        csv_path,
        [
            {
                "record_type": "PUBLISHED_LONG",
                "slot_key": f"{slot_info['date_str']}_19",
                "channel": "@surajthoughts",
                "status": f"LONG_{round(pkg['duration_sec'])}S",
                "file_id": f"LONG-{slot_info['date_str']}",
                "file_name": pkg["title"],
                "story_key": normalize_story_key(pkg["title"]),
                "md5_checksum": "",
                "title": pkg["title"],
                "youtube_id": yt_id,
                "youtube_url": yt_url,
                "uploaded_at_ist": now_ist.strftime("%Y-%m-%d %H:%M:%S IST"),
                "published_at_ist": _utc_to_ist_str(pub_iso),
                "delete_after_ist": "",
                "detected_at_ist": now_ist.strftime("%Y-%m-%d %H:%M:%S IST"),
            }
        ],
    )
    return {
        "posted": True,
        "channel": "@surajthoughts",
        "format": "long_under_15m",
        "cadence": "every_2_days",
        "slot": slot_info,
        "title": pkg["title"],
        "duration_sec": pkg["duration_sec"],
        "youtube_id": yt_id,
        "youtube_url": yt_url,
        "privacy_status": ("scheduled" if (can_publish and slot_info["publish_at_utc"]) else ("public" if can_publish else "private")),
    }


def audit_surajthoughts_drive_inventory(
    hour_override: Optional[int] = None,
    force: bool = False,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Audit Drive folder inventory, persist duplicate block ledger, and write state/surajthoughts_drive_inventory.json."""
    del hour_override, force
    repo_root = Path(__file__).resolve().parent
    state_path = repo_root / config.SURAJTHOUGHTS_DRIVE_STATE_FILE
    csv_path = repo_root / config.SURAJTHOUGHTS_LEDGER_CSV
    inv_path = repo_root / "state" / "surajthoughts_drive_inventory.json"
    outro_voice_path = repo_root / config.SURAJTHOUGHTS_OUTRO_VOICE_FILE
    outro_dur = (
        float(probe_media_info(outro_voice_path).get("duration_sec", 0.0))
        if outro_voice_path.exists()
        else 3.43
    )

    state = _load_drive_state(state_path)
    drive = DriveClient()
    files = drive.list_videos(config.DRIVE_SURAJTHOUGHTS_FOLDER_ID)
    uploaded_sub_videos = drive.list_subfolder_videos(
        config.DRIVE_SURAJTHOUGHTS_FOLDER_ID, config.SURAJTHOUGHTS_UPLOADED_SUBFOLDER
    )
    known_keys: Set[str] = set(state.get("uploaded_story_keys", [])) | {
        normalize_story_key(v.get("name")) for v in uploaded_sub_videos if v.get("name")
    }
    known_md5s: Set[str] = set(state.get("uploaded_md5s", [])) | {
        str(v.get("md5Checksum")) for v in uploaded_sub_videos if v.get("md5Checksum")
    }
    skipped_details: List[Dict[str, Any]] = []
    candidates, skipped_dups = select_surajthoughts_drive_candidates(
        files=files,
        known_story_keys=known_keys,
        uploaded_file_ids=set(state.get("uploaded_file_ids", [])),
        known_md5s=known_md5s,
        skipped_out=skipped_details,
    )

    detected_ist = datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")
    new_dups = 0
    if not dry_run:
        new_dups = _record_surajthoughts_duplicates(state, csv_path, skipped_details, detected_ist)
        _save_drive_state(state_path, state)

    eligible_summary = [
        {
            "id": c.get("id", ""),
            "name": c.get("name", ""),
            "story_key": c.get("_story_key", ""),
            "md5Checksum": c.get("_md5", ""),
            "duration_sec": round(float(c.get("_meta_dur") or 0.0), 2),
            "createdTime": c.get("createdTime", ""),
            "width": int((c.get("videoMediaMetadata") or {}).get("width") or 0),
            "height": int((c.get("videoMediaMetadata") or {}).get("height") or 0),
        }
        for c in candidates
    ]
    payload = {
        "audited_at_ist": detected_ist,
        "folder_id": config.DRIVE_SURAJTHOUGHTS_FOLDER_ID,
        "total_raw_in_folder": len(files),
        "uploaded_subfolder_count": len(uploaded_sub_videos),
        "eligible_count": len(eligible_summary),
        "duplicates_skipped_count": skipped_dups,
        "new_duplicates_logged": new_dups,
        "outro_duration_sec": round(outro_dur, 2),
        "eligible_candidates": eligible_summary,
        "duplicates_skipped_details": skipped_details,
    }
    if not dry_run:
        inv_path.parent.mkdir(parents=True, exist_ok=True)
        inv_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    return {
        "audited_at_ist": detected_ist,
        "total_raw_in_folder": len(files),
        "uploaded_subfolder_count": len(uploaded_sub_videos),
        "eligible_count": len(eligible_summary),
        "duplicates_skipped_count": skipped_dups,
        "new_duplicates_logged": new_dups,
        "inventory_json": str(inv_path),
        "ledger_csv": str(csv_path),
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
            privacy_status="private",
            publish_at_utc=None,
            approve_public=False,
            notify_subscribers=False,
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
