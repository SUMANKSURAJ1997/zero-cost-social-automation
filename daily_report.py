"""Generate and optionally upload the daily all-accounts Excel workbook to Google Drive."""

import argparse
import html
import json
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Tuple

from dotenv import load_dotenv

import config
from clients.drive_client import DriveClient
from clients.google_auth import YOUTUBE_SCOPES, load_credentials
from googleapiclient.discovery import build

load_dotenv()

IST = timezone(timedelta(hours=5, minutes=30))
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _col_letter(idx: int) -> str:
    """Convert 1-based column index to Excel column letter."""
    res = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        res = chr(65 + rem) + res
    return res


def _build_sheet_xml(rows: List[List[str]]) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
        "<sheetData>",
    ]
    for r_idx, row in enumerate(rows, start=1):
        lines.append(f'<row r="{r_idx}">')
        for c_idx, val in enumerate(row, start=1):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            lines.append(
                f'<c r="{ref}" t="inlineStr"><is><t>{html.escape(str(val))}</t></is></c>'
            )
        lines.append("</row>")
    lines.append("</sheetData></worksheet>")
    return "".join(lines)


def write_xlsx(output_path: Path, sheets: List[Tuple[str, List[List[str]]]]) -> Path:
    """Write a multi-sheet .xlsx workbook using only the Python standard library."""
    content_types = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
    ]
    wb_sheets, wb_rels = [], []
    for idx, (name, _) in enumerate(sheets, start=1):
        content_types.append(
            f'<Override PartName="/xl/worksheets/sheet{idx}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
        wb_sheets.append(
            f'<sheet name="{html.escape(name)}" sheetId="{idx}" r:id="rId{idx}"/>'
        )
        wb_rels.append(
            f'<Relationship Id="rId{idx}" '
            'Type="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml" '
            f'Target="worksheets/sheet{idx}.xml"/>'
        )
    content_types.append("</Types>")
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{''.join(wb_sheets)}</sheets></workbook>"
    )
    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{''.join(wb_rels)}</Relationships>"
    )

    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "".join(content_types))
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml)
        for idx, (_, rows) in enumerate(sheets, start=1):
            zf.writestr(f"xl/worksheets/sheet{idx}.xml", _build_sheet_xml(rows))
    return output_path


def _fetch_youtube_stats(channel_ids: List[str]) -> Dict[str, Dict[str, int]]:
    """Fetch public subscriber & view counts for channels (1 API unit total)."""
    try:
        creds = load_credentials(
            scopes=YOUTUBE_SCOPES,
            token_file_env="YT_SURAJSUMANSURAJ_TOKEN_FILE",
            token_json_env="YT_SURAJSUMANSURAJ_TOKEN_JSON",
        )
        yt = build("youtube", "v3", credentials=creds)
        resp = (
            yt.channels()
            .list(part="statistics", id=",".join(channel_ids))
            .execute()
        )
        stats: Dict[str, Dict[str, int]] = {}
        for item in resp.get("items", []):
            s = item.get("statistics", {})
            stats[item["id"]] = {
                "subs": int(s.get("subscriberCount", 0)),
                "views": int(s.get("viewCount", 0)),
                "videos": int(s.get("videoCount", 0)),
            }
        return stats
    except Exception:  # noqa: BLE001
        return {}


def _progress_bar(pct: float, width: int = 10) -> str:
    """Render a clean text progress bar for Excel/Google Sheets."""
    filled = max(0, min(width, round(pct / 100 * width)))
    return ("#" * filled) + ("-" * (width - filled)) + f" {pct:.1f}%"


def build_report(output_path: Path) -> Path:
    """Build the up-to-date all-accounts Excel workbook from config and local sync state."""
    now_ist = datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")
    state_path = Path(__file__).resolve().parent / config.YT_FB_STATE_FILE
    seen_state: Dict[str, List[str]] = {}
    if state_path.exists():
        try:
            seen_state = json.loads(state_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            seen_state = {}

    accounts_rows: List[List[str]] = [
        [
            "Account / Channel Name",
            "Platform",
            "Tier / Group",
            "Content Type",
            "Automation Source",
            "Schedule (IST)",
            "Account / Page URL",
            "Upload / Source / Automation URL",
            "Last Updated (IST)",
        ]
    ]

    for m in config.YOUTUBE_TO_FACEBOOK_MAPPINGS:
        is_tier1 = m.group == "tier1_high"
        make_url = (
            "https://us2.make.com/3680361/scenarios/7520118/edit"
            if m.channel_id == "UCDjUnkht0HUXCnyEJghBgpA"
            else "https://us2.make.com/3680361/scenarios/7520218/edit"
        )
        accounts_rows.append(
            [
                m.channel_name,
                "YouTube",
                m.group,
                "Videos / Shorts -> Auto FB",
                "Make.com" if is_tier1 else "GitHub Actions (yt_to_fb)",
                "Every 3 hrs (180 min)" if is_tier1 else "Every 30 min",
                f"https://www.youtube.com/channel/{m.channel_id}",
                f"https://www.youtube.com/feeds/videos.xml?channel_id={m.channel_id}",
                now_ist,
            ]
        )
        accounts_rows.append(
            [
                m.page_name,
                "Facebook Page",
                m.group,
                "YT Links + AI Posts" + (" + AI Videos" if is_tier1 else ""),
                ("Make.com + " if is_tier1 else "") + "GitHub Actions",
                ("Every 3 hrs + " if is_tier1 else "Every 30 min + ") + "09:00, 14:00, 20:00",
                f"https://www.facebook.com/{m.page_id}",
                make_url if is_tier1 else "https://github.com/SUMANKSURAJ1997/zero-cost-social-automation/actions",
                now_ist,
            ]
        )

    extra_accounts = [
        [
            "@surajsumansuraj-f5b",
            "YouTube",
            "tier2_medium",
            "Drive Videos (Logo Watermark)",
            "GitHub Actions (drive_yt_fb)",
            "09:30, 13:30, 21:30 IST",
            "https://www.youtube.com/@surajsumansuraj-f5b",
            f"https://drive.google.com/drive/folders/{config.DRIVE_YT_FB_FOLDER_ID}",
            now_ist,
        ],
        [
            "surajsumansuraj",
            "Facebook Page",
            "tier2_medium",
            "Drive Videos (Hindi Dubbed)",
            "GitHub Actions (drive_yt_fb)",
            "09:30, 13:30, 21:30 IST",
            f"https://www.facebook.com/{config.FB_PAGE_SURAJSUMANSURAJ}",
            f"https://drive.google.com/drive/folders/{config.DRIVE_YT_FB_FOLDER_ID}",
            now_ist,
        ],
        [
            "@surajthoughts",
            "YouTube",
            "tier2_medium",
            "Reaction Videos (Drive + Cloud Webhook)",
            "GitHub Actions (drive_reaction_yt_fb + reaction)",
            "09:30, 18:30, 21:30 IST + Webhook",
            "https://www.youtube.com/@surajthoughts",
            f"https://drive.google.com/drive/folders/{config.DRIVE_REACTION_FOLDER_ID}",
            now_ist,
        ],
        [
            "SurajSuman (Reaction)",
            "Facebook Page",
            "tier2_medium",
            "Reaction Videos (Drive + Cloud Webhook)",
            "GitHub Actions (drive_reaction_yt_fb + reaction)",
            "09:30, 18:30, 21:30 IST + Webhook",
            f"https://www.facebook.com/{config.FB_PAGE_SURAJSUMAN_REACTION}",
            f"https://drive.google.com/drive/folders/{config.DRIVE_REACTION_FOLDER_ID}",
            now_ist,
        ],
        [
            "@suraj_suman_suraj",
            "Instagram",
            "personal_brand",
            "Drive Reels (4/day) + AI Posts (3/day)",
            "GitHub Actions (drive_ig_reel, ig_ai)",
            "09:00, 13:00, 14:00, 18:00, 20:00, 21:00 IST",
            "https://www.instagram.com/suraj_suman_suraj/",
            f"https://drive.google.com/drive/folders/{config.DRIVE_IG_REELS_FOLDER_ID}",
            now_ist,
        ],
    ]
    accounts_rows.extend(extra_accounts)

    sync_rows: List[List[str]] = [
        ["Channel Name", "Channel ID", "Target FB Page", "Latest Tracked Video URL", "Tracked Count", "Report Updated (IST)"]
    ]
    for m in config.YOUTUBE_TO_FACEBOOK_MAPPINGS:
        ids = seen_state.get(m.channel_id, [])
        latest_url = f"https://www.youtube.com/watch?v={ids[-1]}" if ids else "Managed on Make.com / Pending sync"
        sync_rows.append([m.channel_name, m.channel_id, m.page_name, latest_url, str(len(ids)), now_ist])

    date_only = datetime.now(IST).strftime("%Y-%m-%d")
    yt_stats = _fetch_youtube_stats([m.channel_id for m in config.YOUTUBE_TO_FACEBOOK_MAPPINGS])
    progress_rows: List[List[str]] = [
        [
            "Date (IST)",
            "Channel Name",
            "Tier",
            "Channel URL",
            "Current Subscribers",
            "Required Subscribers",
            "Remaining Subscribers",
            "Progress Chart",
            "Total Channel Views",
            "Watch Hrs / Shorts Criteria",
            "Target Date",
        ]
    ]
    for m in config.YOUTUBE_TO_FACEBOOK_MAPPINGS:
        st = yt_stats.get(m.channel_id)
        if st:
            subs = st["subs"]
            rem = max(0, 1000 - subs)
            pct = min(100.0, (subs / 1000.0) * 100.0)
            subs_str, rem_str, bar_str, views_str = (
                str(subs),
                str(rem),
                _progress_bar(pct),
                str(st["views"]),
            )
        else:
            subs_str, rem_str, bar_str, views_str = (
                "N/A (Run in Cloud)",
                "1000",
                _progress_bar(0.0),
                "N/A",
            )
        progress_rows.append(
            [
                date_only,
                m.channel_name,
                m.group,
                f"https://www.youtube.com/channel/{m.channel_id}",
                subs_str,
                "1000",
                rem_str,
                bar_str,
                views_str,
                "4,000 Watch Hrs OR 10M Shorts Views (90d)",
                "2027-01-31",
            ]
        )

    return write_xlsx(
        output_path,
        [
            ("All Accounts & URLs", accounts_rows),
            ("Monetization Progress", progress_rows),
            ("Daily Sync Status", sync_rows),
        ],
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Build daily all-accounts Excel report")
    parser.add_argument(
        "--output",
        default="all_accounts_upload_plan.xlsx",
        help="Output .xlsx path",
    )
    parser.add_argument(
        "--upload-drive",
        action="store_true",
        help="Upload/update the generated .xlsx in Google Drive",
    )
    args = parser.parse_args()

    date_only = datetime.now(IST).strftime("%Y-%m-%d")
    out_path = Path(args.output).resolve()
    dated_path = out_path.with_name(f"{out_path.stem}_{date_only}{out_path.suffix}")
    build_report(out_path)
    dated_path.write_bytes(out_path.read_bytes())

    result: Dict[str, object] = {
        "generated": str(out_path),
        "dated_copy": str(dated_path),
    }
    if args.upload_drive:
        drive = DriveClient()
        result["drive_latest"] = drive.upsert_file(out_path, XLSX_MIME)
        result["drive_dated"] = drive.upsert_file(dated_path, XLSX_MIME)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
