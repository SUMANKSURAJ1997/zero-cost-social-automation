"""Unit & integration tests for dedicated @surajthoughts Shorts (9AM/1PM/9PM) & 2-day Long (<15m) pipeline."""

from __future__ import annotations

import datetime
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config  # noqa: E402
import jobs  # noqa: E402
from clients import surajthoughts_long_builder  # noqa: E402
from clients.video_processor import probe_media_info  # noqa: E402


class TestSurajthoughtsSeparatePipeline(unittest.TestCase):
    def test_config_unblocked_and_exact_schedule(self):
        self.assertFalse(config.YOUTUBE_EMERGENCY_HOLD)
        self.assertTrue(config.SURAJTHOUGHTS_APPROVE_PUBLIC)
        self.assertEqual(config.SURAJTHOUGHTS_SHORTS_HOURS_IST, (9, 13, 21))
        self.assertEqual(config.SURAJTHOUGHTS_LONG_HOUR_IST, 19)
        self.assertEqual(config.SURAJTHOUGHTS_LONG_CADENCE, "alternate_days")
        self.assertLess(config.SURAJTHOUGHTS_LONG_MAX_MINUTES, 15.0)

    def test_shorts_due_slots_9am_1pm_9pm_ist(self):
        ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
        d9 = datetime.datetime(2026, 12, 31, 8, 30, tzinfo=ist)
        s9 = jobs.resolve_surajthoughts_due_slot(d9, set())
        self.assertIsNotNone(s9)
        self.assertEqual(s9["slot_key"], "2026-12-31_09")
        self.assertEqual(s9["publish_at_utc"], "2026-12-31T03:30:00Z")

        d13_late = datetime.datetime(2026, 12, 31, 14, 30, tzinfo=ist)
        s13 = jobs.resolve_surajthoughts_due_slot(d13_late, {"2026-12-31_09"})
        self.assertIsNotNone(s13)
        self.assertEqual(s13["slot_key"], "2026-12-31_13")

        d21 = datetime.datetime(2026, 12, 31, 20, 30, tzinfo=ist)
        s21 = jobs.resolve_surajthoughts_due_slot(d21, {"2026-12-31_09", "2026-12-31_13"})
        self.assertIsNotNone(s21)
        self.assertEqual(s21["slot_key"], "2026-12-31_21")
        self.assertEqual(s21["publish_at_utc"], "2026-12-31T15:30:00Z")

    def test_long_every_2_days_cadence_and_under_15m_gate(self):
        ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
        day0 = datetime.datetime(2026, 12, 31, 14, 45, tzinfo=ist)
        slot0 = surajthoughts_long_builder.resolve_long_due_slot(day0, set())
        self.assertIsNotNone(slot0)
        self.assertEqual(slot0["date_str"], "2026-12-31")
        self.assertEqual(slot0["publish_at_utc"], "2026-12-31T13:30:00Z")  # 7:00 PM IST

        # Next day (gap=1 day < 2) MUST skip cleanly
        day1 = datetime.datetime(2027, 1, 1, 18, 30, tzinfo=ist)
        self.assertIsNone(surajthoughts_long_builder.resolve_long_due_slot(day1, {"2026-12-31"}))

        # Day +2 (gap=2 days >= 2) IS due cleanly at 7:00 PM IST
        day2 = datetime.datetime(2027, 1, 2, 18, 30, tzinfo=ist)
        slot2 = surajthoughts_long_builder.resolve_long_due_slot(day2, {"2026-12-31"})
        self.assertIsNotNone(slot2)
        self.assertEqual(slot2["date_str"], "2027-01-02")
        self.assertEqual(slot2["publish_at_utc"], "2027-01-02T13:30:00Z")

        # Verify dry-run of Long job respects unique non-repeating title
        dry = jobs.run_surajthoughts_alternate_long(hour_override=18, minute_override=30, dry_run=True)
        self.assertTrue(dry.get("dry_run") or dry.get("skipped"))
        if dry.get("dry_run"):
            self.assertNotIn("#shorts", dry["planned_title"].lower())
            self.assertEqual(dry["cadence"], "every_2_days")
            self.assertLess(dry["max_minutes"], 15.0)

    def test_build_real_long_thumbnail_and_render_smoke(self):
        tmp = Path(tempfile.mkdtemp(prefix="st_long_smoke_"))
        try:
            thumb_p = tmp / "cover.jpg"
            font_p = surajthoughts_long_builder._resolve_hindi_font(ROOT)
            logo_p = ROOT / config.SURAJTHOUGHTS_LOGO_FILE
            surajthoughts_long_builder._render_long_thumbnail(thumb_p, logo_p, font_p, "मन की शांति")
            self.assertTrue(thumb_p.exists())
            self.assertGreater(thumb_p.stat().st_size, 15_000)
            self.assertLess(thumb_p.stat().st_size, 1_950_000)

            plate_p = tmp / "scene.png"
            surajthoughts_long_builder._render_scene_plate(
                plate_p, logo_p, font_p, 0, "अध्याय 1: शांति", "रोज के छोटे कदम जीवन बदलते हैं।", 1
            )
            info = probe_media_info(plate_p)
            self.assertEqual(info["width"], 1920)
            self.assertEqual(info["height"], 1080)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
