"""Configuration migrated from Zapier workflows."""

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class FacebookPageConfig:
    page_id: str
    slug: str
    image_file: str
    name: str
    niche: str


@dataclass(frozen=True)
class YouTubeToFacebookMapping:
    channel_id: str
    channel_name: str
    page_id: str
    page_name: str
    group: str = "tier3_early"


# Google Drive Folder IDs
DRIVE_YT_FB_FOLDER_ID = "1qt0UVmpeC21AfTdVQEdD4kD7ND51SGeO"
DRIVE_REACTION_FOLDER_ID = "1JkB4eXAqUFeA7uynH211UdWsKBVGwFyw"
DRIVE_IG_REELS_FOLDER_ID = "1Z2AJhpg6TxTGnB01sf7H3TwWiF6oeRw6"
DRIVE_SURAJTHOUGHTS_FOLDER_ID = "1O-T5OpNjtv-T6EetJuUqlPvcbPTZ1RJH"
SURAJTHOUGHTS_UPLOADED_SUBFOLDER = "Uploaded"
SURAJTHOUGHTS_DRIVE_STATE_FILE = "state/surajthoughts_drive_state.json"
SURAJTHOUGHTS_LEDGER_CSV = "state/surajthoughts_publish_duplicate_ledger.csv"
SURAJTHOUGHTS_DELETE_AFTER_PUBLISH_HOURS = 2.0

# Local brand logo paths (relative to repo root)
BRAND_LOGO_FILE = "assets/brand_logo.jpg"
SURAJTHOUGHTS_LOGO_FILE = "assets/surajthoughts_logo.png"
SURAJTHOUGHTS_LOGO_POSITION = "top-right"
SURAJTHOUGHTS_OUTRO_VOICE_FILE = "assets/surajthoughts_subscribe_outro.wav"
SURAJTHOUGHTS_SUBSCRIBE_PILL_FILE = "assets/surajthoughts_subscribe_pill.png"

# Surajthoughts Drive Shorts schedule in IST (9 AM, 1 PM, 9 PM daily) + Alternate-day Long (< 15m) @ 7 PM IST
SURAJTHOUGHTS_SHORTS_HOURS_IST = (9, 13, 21)
SURAJTHOUGHTS_LONG_HOUR_IST = 19
SURAJTHOUGHTS_LONG_CADENCE = "alternate_days"
SURAJTHOUGHTS_LONG_MAX_MINUTES = 14.5
SURAJTHOUGHTS_MAX_SHORT_SEC = 175.0
SURAJTHOUGHTS_PRIORITY_SHORT_SEC = 60.0

# Facebook Page IDs
FB_PAGE_SURAJSUMANSURAJ = "1483652811501441"
FB_PAGE_SURAJSUMAN_REACTION = "1506884909182272"
FB_PAGE_PSYCHOLOGY_SIMPLIFIED = "150546121480843"

# Instagram Business Account ID (@suraj_suman_suraj)
IG_PAGE_ID = "17841435220041258"

# Branded card image URLs
CARD_BASE_URL = (
    "https://raw.githubusercontent.com/slnsurajkrsuman-maker/"
    "wildwondersdaily-suraj/main/shared_assets/fb_cards"
)
IG_BRAND_IMAGE_URL = f"{CARD_BASE_URL}/suraj_suman_suraj.jpg"

# IST Schedule Slots
SLOTS_4X_HOURS = {9, 13, 18, 21}
# Legacy bulk Drive-to-YouTube uploads disabled; @surajthoughts Drive Shorts require Private-first safety gate.
DRIVE_YT_FB_HOURS: set[int] = set()
DRIVE_REACTION_YT_FB_HOURS: set[int] = set()
ENABLE_AUTO_YOUTUBE_UPLOADS = False
YOUTUBE_EMERGENCY_HOLD = False  # Separate @surajthoughts Drive Shorts & Alt-Day Long (<15m) enabled per owner approval
SURAJTHOUGHTS_APPROVE_PUBLIC = True

IG_AI_SLOTS: Dict[int, str] = {
    9: "9:00 AM IST Morning Prayer & Gratitude",
    14: "2:00 PM IST Afternoon Life Lesson & Mindset",
    20: "8:00 PM IST Evening Faith & Reflection",
}

FB_7PAGES_SLOTS: Dict[int, str] = {
    9: "9:00 AM IST Morning Post",
    14: "2:00 PM IST Afternoon Post",
    20: "8:00 PM IST Evening Post",
}

FB_PSYCHOLOGY_SLOTS: Dict[int, str] = {
    9: "9:00 AM Morning Mindset & Motivation",
    13: "1:00 PM Focus, Habits & Decision-Making",
    18: "6:00 PM Social Psychology & Relationships",
    21: "9:00 PM Night Reflection, Memory & Sleep Science",
}

FACEBOOK_7_PAGES: List[FacebookPageConfig] = [
    FacebookPageConfig(
        page_id="150546121480843",
        slug="psychology-simplified",
        image_file="psychology_simplified.jpg",
        name="Psychology Simplified",
        niche=(
            "Scientifically grounded psychology, cognitive biases, mindset, "
            "and everyday human behavior in English."
        ),
    ),
    FacebookPageConfig(
        page_id="1463249860202518",
        slug="wealthwise",
        image_file="wealthwise.jpg",
        name="WealthWise",
        niche=(
            "Behavioral finance, money mindset, saving habits, and investing "
            "wisdom in simple Hinglish (Hindi written in Roman script)."
        ),
    ),
    FacebookPageConfig(
        page_id="1607926849060692",
        slug="the-wealth-lab",
        image_file="the_wealth_lab.jpg",
        name="The wealth Lab",
        niche=(
            "Practical personal finance, budgeting, compound interest math, "
            "and smart investing in English."
        ),
    ),
    FacebookPageConfig(
        page_id="1464217496764146",
        slug="unsolved-science",
        image_file="unsolved_science.jpg",
        name="UnsolvedScience",
        niche=(
            "Mind-bending science mysteries, neuroscience, space paradoxes, "
            "and unexplained natural phenomena in English."
        ),
    ),
    FacebookPageConfig(
        page_id="1517203214800793",
        slug="animal-life",
        image_file="animal_life.jpg",
        name="Animal Life",
        niche=(
            "Fascinating wildlife facts, unusual animal behaviors, and nature "
            "documentary highlights in English."
        ),
    ),
    FacebookPageConfig(
        page_id="1338716722668250",
        slug="football-fifa",
        image_file="football_fifa.jpg",
        name="FootballFifa",
        niche=(
            "Engaging football stories, Champions League debates, player "
            "comparisons, and FIFA culture in English."
        ),
    ),
    FacebookPageConfig(
        page_id="1531122606742642",
        slug="miko",
        image_file="miko.jpg",
        name="Miko",
        niche=(
            "Creative anime/fantasy 'what if' scenarios, superpower dilemmas, "
            "and adventure prompts in English."
        ),
    ),
]

YT_FB_STATE_FILE = "state/yt_to_fb_seen.json"

YOUTUBE_TO_FACEBOOK_MAPPINGS: List[YouTubeToFacebookMapping] = [
    YouTubeToFacebookMapping(
        channel_id="UCHacVMLp7bHDC7e4eoPi9Dw",
        channel_name="Psychology Simplified",
        page_id="150546121480843",
        page_name="Psychology Simplified",
        group="tier3_early",
    ),
    YouTubeToFacebookMapping(
        channel_id="UClyTaG_r431PZoQstNv1uQQ",
        channel_name="Miko",
        page_id="1531122606742642",
        page_name="Miko",
        group="tier3_early",
    ),
    YouTubeToFacebookMapping(
        channel_id="UCsvHrr4kuqFmlO4v7MwydCA",
        channel_name="The Wealth Lab",
        page_id="1607926849060692",
        page_name="The wealth Lab",
        group="tier3_early",
    ),
    YouTubeToFacebookMapping(
        channel_id="UCtA_SV-25hvz4p0P-YD2wPA",
        channel_name="fifalife",
        page_id="1338716722668250",
        page_name="Seasonal Beauty",
        group="tier3_early",
    ),
    YouTubeToFacebookMapping(
        channel_id="UCj-N9ruZT-znTWPp1c_q6SQ",
        channel_name="Wealth Wise",
        page_id="1463249860202518",
        page_name="History Life",
        group="tier2_medium",
    ),
    YouTubeToFacebookMapping(
        channel_id="UCDjUnkht0HUXCnyEJghBgpA",
        channel_name="Wild Wonder's Daily",
        page_id="1517203214800793",
        page_name="Animal Life",
        group="tier1_high",
    ),
    YouTubeToFacebookMapping(
        channel_id="UCBtsvnUdmNA2JZHCq5Fhy5Q",
        channel_name="UnsolvedScience",
        page_id="1464217496764146",
        page_name="UnsolvedScience",
        group="tier1_high",
    ),
]

YOUTUBE_MONETIZATION_GROUPS: Dict[str, List[str]] = {
    "tier1_high": ["Wild Wonder's Daily", "UnsolvedScience_Suraj"],
    "tier2_medium": ["Wealth Wise", "Surajthoughts"],
    "tier3_early": ["fifalife", "The Wealth Lab", "Psychology Simplified", "Miko"],
}

TIER1_MONETIZATION_CHANNELS: List[YouTubeToFacebookMapping] = [
    m for m in YOUTUBE_TO_FACEBOOK_MAPPINGS if m.group == "tier1_high"
]
