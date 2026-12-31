"""CLI entrypoint for running scheduled jobs locally or via GitHub Actions."""

import argparse
import json
import sys
from typing import Any, Callable, Dict

from dotenv import load_dotenv

import config
import jobs

REPO_ROOT = jobs.Path(__file__).resolve().parent
load_dotenv(REPO_ROOT / ".env")

JOB_MAP: Dict[str, Callable[..., Dict[str, Any]]] = {
    "drive_yt_fb": jobs.run_drive_to_yt_fb,
    "drive_reaction_yt_fb": jobs.run_drive_reaction_to_yt_fb,
    "surajthoughts_drive_shorts": jobs.run_surajthoughts_drive_shorts,
    "surajthoughts_alternate_long": jobs.run_surajthoughts_alternate_long,
    "surajthoughts_cleanup_published": jobs.cleanup_published_surajthoughts_drive_files,
    "surajthoughts_audit_duplicates": jobs.audit_surajthoughts_drive_inventory,
    "drive_ig_reel": jobs.run_drive_to_ig_reel,
    "ig_ai": jobs.run_ig_ai_posts,
    "fb_7pages_ai": jobs.run_fb_7pages_ai_posts,
    "fb_psych_ai": jobs.run_fb_psychology_ai_posts,
    "yt_to_fb": jobs.run_yt_to_fb_sync,
    "tier1_ai_video": jobs.run_tier1_ai_videos,
}


def run_auto(hour_override: int | None, minute_override: int | None) -> Dict[str, Any]:
    """Run only the jobs matching the current IST hour and minute window."""
    date_str, hour, minute = jobs.get_ist_now()
    eff_hour = hour if hour_override is None else hour_override
    eff_min = minute if minute_override is None else minute_override

    results: Dict[str, Any] = {
        "ist_date": date_str,
        "ist_hour": eff_hour,
        "ist_minute": eff_min,
        "jobs": {},
    }

    # Dedicated @surajthoughts Drive Shorts (9 AM, 1 PM, 9 PM IST) + Every-2-days 7 PM Long (<15m)
    try:
        results["jobs"]["surajthoughts_drive_shorts"] = jobs.run_surajthoughts_drive_shorts(
            hour_override=eff_hour, minute_override=eff_min
        )
    except Exception as exc:  # noqa: BLE001
        results["jobs"]["surajthoughts_drive_shorts"] = {"error": str(exc)}

    try:
        results["jobs"]["surajthoughts_alternate_long"] = jobs.run_surajthoughts_alternate_long(
            hour_override=eff_hour, minute_override=eff_min
        )
    except Exception as exc:  # noqa: BLE001
        results["jobs"]["surajthoughts_alternate_long"] = {"error": str(exc)}

    # Also enforce >=2h post-publish Drive deletion even outside upload slot hours
    if results["jobs"].get("surajthoughts_drive_shorts", {}).get("skipped"):
        try:
            results["jobs"]["surajthoughts_cleanup_published"] = (
                jobs.cleanup_published_surajthoughts_drive_files()
            )
        except Exception as exc:  # noqa: BLE001
            results["jobs"]["surajthoughts_cleanup_published"] = {"error": str(exc)}

    # :30 slot -> Legacy bulk Drive-to-YouTube jobs remain disabled
    if 20 <= eff_min <= 45:
        if getattr(config, "ENABLE_AUTO_YOUTUBE_UPLOADS", False):
            for name in ("drive_yt_fb", "drive_reaction_yt_fb"):
                try:
                    results["jobs"][name] = JOB_MAP[name](hour_override=eff_hour)
                except Exception as exc:  # noqa: BLE001
                    results["jobs"][name] = {"error": str(exc)}
        else:
            results["jobs"]["youtube_drive_auto"] = {
                "skipped": True,
                "reason": "Legacy bulk jobs disabled; @surajthoughts Drive Shorts handled by surajthoughts_drive_shorts.",
            }
    else:
        # :00 slot -> Instagram & Facebook scheduled jobs
        for name in ("drive_ig_reel", "ig_ai", "fb_7pages_ai", "fb_psych_ai", "tier1_ai_video"):
            try:
                results["jobs"][name] = JOB_MAP[name](hour_override=eff_hour)
            except Exception as exc:  # noqa: BLE001
                results["jobs"][name] = {"error": str(exc)}

    # Check YouTube RSS -> Facebook Pages on every scheduler tick
    # (Skip tier1_high since those channels are handled by Make.com)
    try:
        results["jobs"]["yt_to_fb"] = jobs.run_yt_to_fb_sync(
            exclude_groups={"tier1_high"}
        )
    except Exception as exc:  # noqa: BLE001
        results["jobs"]["yt_to_fb"] = {"error": str(exc)}

    return results


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    parser = argparse.ArgumentParser(description="Zero-cost social media scheduler")
    parser.add_argument(
        "--job",
        choices=list(JOB_MAP.keys()) + ["reaction"],
        help="Run a specific job instead of --auto",
    )
    parser.add_argument(
        "--auto",
        action="store_true",
        help="Automatically run jobs matching the current IST hour/minute",
    )
    parser.add_argument("--hour", type=int, default=None, help="Override IST hour (0-23)")
    parser.add_argument("--minute", type=int, default=None, help="Override IST minute (0-59)")
    parser.add_argument("--slot-hour", type=int, default=None, help="Target IST slot hour (9, 13, 17, 21)")
    parser.add_argument("--force", action="store_true", help="Ignore schedule hour check")
    parser.add_argument("--dry-run", action="store_true", help="Preview without posting")
    parser.add_argument(
        "--approve-public",
        action="store_true",
        help="Explicitly approve Public/scheduled release (default uploads Private only)",
    )
    parser.add_argument("--group", default=None, help="Filter channel group for yt_to_fb (tier1_high, tier2_medium, tier3_early)")
    parser.add_argument("--video-url", default=None, help="Video URL for --job reaction")
    parser.add_argument("--title", default=None, help="Video title for --job reaction")
    parser.add_argument("--description", default=None, help="Optional description for --job reaction")
    parser.add_argument("--tags", default=None, help="Comma-separated tags for --job reaction")
    args = parser.parse_args()

    if not args.job and not args.auto:
        parser.error("Specify either --job <name> or --auto")

    if args.auto:
        output = run_auto(args.hour, args.minute)
    elif args.job == "surajthoughts_drive_shorts":
        output = jobs.run_surajthoughts_drive_shorts(
            hour_override=args.hour,
            minute_override=args.minute,
            force=args.force,
            dry_run=args.dry_run,
            slot_hour=args.slot_hour,
            approve_public=args.approve_public,
        )
    elif args.job == "surajthoughts_alternate_long":
        output = jobs.run_surajthoughts_alternate_long(
            hour_override=args.hour,
            minute_override=args.minute,
            force=args.force,
            dry_run=args.dry_run,
            approve_public=args.approve_public,
        )
    elif args.job == "surajthoughts_cleanup_published":
        output = jobs.cleanup_published_surajthoughts_drive_files(
            force=args.force,
            dry_run=args.dry_run,
        )
    elif args.job == "surajthoughts_audit_duplicates":
        output = jobs.audit_surajthoughts_drive_inventory(
            dry_run=args.dry_run,
        )
    elif args.job == "reaction":
        if not args.video_url or not args.title:
            parser.error("--job reaction requires --video-url and --title")
        tag_list = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else None
        output = jobs.run_reaction_webhook_job(
            video_url=args.video_url,
            title=args.title,
            description=args.description,
            tags=tag_list,
        )
    elif args.job == "yt_to_fb":
        output = jobs.run_yt_to_fb_sync(dry_run=args.dry_run, group_filter=args.group)
    else:
        output = JOB_MAP[args.job](hour_override=args.hour, force=args.force)

    print(json.dumps(output, indent=2, ensure_ascii=False))
    if isinstance(output, dict):
        jobs_map = output.get("jobs")
        if isinstance(jobs_map, dict):
            for critical in ("surajthoughts_drive_shorts", "surajthoughts_alternate_long", "surajthoughts_cleanup_published"):
                if isinstance(jobs_map.get(critical), dict) and jobs_map[critical].get("error"):
                    return 1
        elif output.get("error"):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
