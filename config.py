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


# Google Drive Folder IDs
DRIVE_YT_FB_FOLDER_ID = "1qt0UVmpeC21AfTdVQEdD4kD7ND51SGeO"
DRIVE_IG_REELS_FOLDER_ID = "1Z2AJhpg6TxTGnB01sf7H3TwWiF6oeRw6"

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
