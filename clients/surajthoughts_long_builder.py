"""Dedicated <15-minute (every-2-days, 7:00 PM IST) Hindi Mindset Long Video Builder for @surajthoughts.

Self-contained inside `zero-cost-social-automation` so @surajthoughts stays completely separate
from the other 19 channels. Generates:
  - 100% original 5-chapter Hindi storytelling script (Gemini free tier or curated mindset archive)
  - Calm natural conversational Hindi voiceover (hi-IN-MadhurNeural / SwaraNeural) + soft ambient pad (-24 dB)
  - 1920x1080 atmospheric 16:9 chapter plates (zero distorted AI faces/bodies), top-right @surajthoughts logo,
    crisp Devanagari captions (SIL Open Font License NotoSansDevanagari-Bold), and -14 LUFS master audio
  - Custom 1280x720 (< 2 MB) high-contrast Hindi thumbnail with top-right channel logo
  - Strict verification: 60s <= duration <= 870s (< 15 min) + non-blank frame + audio checks
"""

from __future__ import annotations

import asyncio
import datetime
import json
import math
import os
import re
import subprocess
import tempfile
import textwrap
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import requests
from PIL import Image, ImageDraw, ImageFont, ImageStat

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
MAX_LONG_DURATION_SEC = 870.0  # Strictly below 15 minutes (900s)

CURATED_HINDI_LONG_TOPICS: Tuple[Dict[str, Any], ...] = (
    {
        "title": "ओवरथिंकिंग शांत करने के 5 गहरे नियम — मन को साफ कैसे रखें",
        "thumb_hook": "ओवरथिंकिंग से आजादी",
        "chapters": [
            ("अध्याय 1: रात को दिमाग क्यों नहीं रुकता", [
                "अक्सर दिन भर थकने के बाद जब हम सोने जाते हैं, तभी दिमाग सबसे तेज चलने लगता है।",
                "हम पुरानी बातों को दोहराते रहते हैं या आने वाले कल की चिंता में उलझ जाते हैं।",
                "मन की यह भागदौड़ आलस्य नहीं, बल्कि अनसुलझे विचारों का जमा हुआ बोझ होती है।",
                "आज हम ऐसे पांच व्यावहारिक नियम समझेंगे जो बिना किसी दिखावे के मन को शांत करते हैं।",
            ]),
            ("अध्याय 2: विचार और सच्चाई के बीच का फर्क", [
                "पहला नियम यह समझना है कि दिमाग में आने वाला हर विचार सच नहीं होता।",
                "डर और थकान अक्सर छोटी परेशानी को बहुत बड़ा बनाकर हमारे सामने रख देते हैं।",
                "जब आप किसी चिंता को कागज पर लिखते हैं, तो उसकी आधी धुंध वहीं छंट जाती है।",
                "लिखने से मन को यह संकेत मिल जाता है कि बात संभल चुकी है और अब आराम किया जा सकता है।",
            ]),
            ("अध्याय 3: नियंत्रण के दायरे को पहचानना", [
                "दूसरा नियम ऊर्जा को सही जगह लगाने का है, यानी जो हाथ में है केवल उसी पर ध्यान दें।",
                "लोग क्या सोचेंगे या बीता हुआ समय कैसा था, इसे बदलना किसी के बस में नहीं होता।",
                "लेकिन आज का एक शांत कदम और अपने शब्दों का चुनाव पूरी तरह हमारे हाथ में है।",
                "तीसरा नियम यह है कि लगातार सूचनाओं और मोबाइल शोर से दिन में कम से कम तीस मिनट दूर रहें।",
            ]),
            ("अध्याय 4: मौन, सांस और छोटे निर्णय", [
                "चौथा नियम गहरी सांस और धीमी गति का है, क्योंकि तेज सांसें दिमाग को खतरे का संकेत देती हैं।",
                "जब कोई बात मन को चुभे, तो तुरंत जवाब देने के बजाय चार गहरी सांसें लेकर रुकना सीखें।",
                "पांचवां नियम अधूरे कामों को छोटे हिस्सों में बांटकर एक समय में सिर्फ एक काम करना है।",
                "स्पष्टता बड़े भाषणों से नहीं, बल्कि रोज के शांत और ईमानदार फैसलों से आती है।",
            ]),
            ("अध्याय 5: रोजमर्रा की शांति का अभ्यास", [
                "हर शाम सोने से पहले खुद से सिर्फ यह पूछें कि आज मैंने क्या सीखा और क्या छोड़ा जा सकता है।",
                "दूसरों की दौड़ देखकर अपनी रफ्तार मत बिगाड़िए, क्योंकि हर इंसान का रास्ता अलग होता है।",
                "अगर ये बातें आपके जीवन में स्पष्टता लाती हैं, तो ऐसे ही शांत विचारों के लिए @surajthoughts को सब्सक्राइब करें।",
                "इस वीडियो को अपने किसी ऐसे मित्र के साथ साझा करें जो इन दिनों बहुत ज्यादा सोच रहा हो।",
            ]),
        ],
    },
    {
        "title": "अकेलेपन की असली ताकत: भीड़ से अलग खुद को मजबूत कैसे बनाएं",
        "thumb_hook": "अकेलेपन की शक्ति",
        "chapters": [
            ("अध्याय 1: अकेलापन कमजोरी क्यों लगता है", [
                "जब जीवन के किसी मोड़ पर आसपास के लोग व्यस्त हो जाते हैं, तो सन्नाटा डरावना लगने लगता है।",
                "भीड़ में रहकर भी इंसान खुद को खाली महसूस कर सकता है यदि वह अपने साथ सहज न हो।",
                "इतिहास और जीवन का अनुभव बताता है कि गहरा आत्मविश्वास हमेशा एकांत में ही पकता है।",
                "इस वीडियो में हम जानेंगे कि अकेलेपन को खालीपन से बदलकर अपनी ताकत कैसे बनाएं।",
            ]),
            ("अध्याय 2: बाहरी शोर बंद होते ही क्या दिखता है", [
                "जब लगातार बातचीत और तुलना बंद होती है, तब पहली बार अपनी असली आवाज सुनाई देती है।",
                "आपको समझ आता है कि कौन से लक्ष्य आपके अपने हैं और कौन से सिर्फ दूसरों की नकल थे।",
                "एकांत हमें अपनी कमियों को बिना किसी शर्म के देखने और सुधारने का सुरक्षित मौका देता है।",
                "यहीं से दिखावे की जगह भीतर की स्थिरता जन्म लेती है।",
            ]),
            ("अध्याय 3: खुद के साथ गुणवत्तापूर्ण समय", [
                "अकेले समय को बर्बाद करने के बजाय उसे पढ़ने, सोचने और कौशल सीखने में लगाएं।",
                "सुबह की शांत सैर या बिना फोन के एक कप चाय मन को अद्भुत संतुलन देती है।",
                "जब आप खुद की संगति का सम्मान करने लगते हैं, तो किसी के जाने का डर कम हो जाता है।",
                "यह आत्मनिर्भरता आपके हर रिश्ते को भी ज्यादा ईमानदार और हल्का बना देती है।",
            ]),
            ("अध्याय 4: सही सीमाएं और चुनिंदा रिश्ते", [
                "मजबूत इंसान वह नहीं जो सबसे कट जाए, बल्कि वह है जो अपनी सीमाएं शांति से तय करे।",
                "हर किसी को खुश रखने की कोशिश इंसान को भीतर से थका देती है और पहचान मिटाती है।",
                "कम लेकिन सच्चे लोग जीवन को उतना सहारा देते हैं जितना सौ सतही जान-पहचान नहीं दे सकतीं।",
                "भीड़ से ज्यादा मूल्य अपने चरित्र और समय की कद्र करने में है।",
            ]),
            ("अध्याय 5: शांत मन और अगला कदम", [
                "आज से दिन में कम से कम बीस मिनट बिना किसी स्क्रीन के सिर्फ अपने विचारों के साथ बैठें।",
                "धीरे-धीरे वही सन्नाटा आपकी सबसे बड़ी शक्ति और रचनात्मकता का स्रोत बन जाएगा।",
                "ऐसे ही गहरे और व्यावहारिक हिंदी विचारों के लिए @surajthoughts चैनल से जुड़े रहें और सब्सक्राइब करें।",
                "नीचे कमेंट में लिखें कि एकांत में आपको सबसे अच्छी कौन सी सीख मिली।",
            ]),
        ],
    },
    {
        "title": "सुबह के 30 मिनट जो पूरा दिन बदल देते हैं — स्पष्ट सोच के नियम",
        "thumb_hook": "सुबह के 30 मिनट",
        "chapters": [
            ("अध्याय 1: दिन की शुरुआत का असर", [
                "सुबह आंख खुलते ही पहले पंद्रह मिनट तय कर देते हैं कि आपका मन शांत रहेगा या बिखरा हुआ।",
                "अगर दिन की पहली नजर दूसरों की खबरों और तनाव भरे संदेशों पर पड़े, तो दिमाग तुरंत दबाव में आ जाता है।",
                "हम अपनी सुबह दूसरों की प्राथमिकताओं के हवाले कर देते हैं और शाम को थकान की शिकायत करते हैं।",
                "आइए देखते हैं कि बिना कठिन नियमों के सुबह के तीस मिनट जीवन को कैसे संवारते हैं।",
            ]),
            ("अध्याय 2: स्क्रीन से पहले वास्तविक दुनिया", [
                "उठने के बाद कम से कम बीस मिनट मोबाइल की नोटिफिकेशन से दूर रहने की आदत डालें।",
                "प्राकृतिक रोशनी देखना और पानी पीना शरीर व दिमाग को साफ तरीके से जगाता है।",
                "जब शुरुआत हड़बड़ी के बिना होती है, तो पूरे दिन काम करने की गुणवत्ता बदल जाती है।",
                "शांत शुरुआत बड़ी से बड़ी समस्या को भी छोटे और हल करने लायक टुकड़ों में दिखाती है।",
            ]),
            ("अध्याय 3: दिन के तीन जरूरी काम तय करना", [
                "सौ कामों की लंबी सूची बनाने के बजाय सुबह सिर्फ तीन सबसे जरूरी काम तय करें।",
                "जब मुख्य काम पहले पूरे हो जाते हैं, तो बाकी दिन आत्मविश्वास और हल्केपन से भर जाता है।",
                "यही छोटा अनुशासन महीनों बाद बड़े परिणामों में बदल जाता है।",
                "व्यस्त दिखने से कहीं ज्यादा जरूरी है कि काम सही दिशा में आगे बढ़े।",
            ]),
            ("अध्याय 4: वाणी और व्यवहार में धैर्य", [
                "सुबह का शांत मन पूरे दिन लोगों से बात करने के तरीके को भी सुंदर बना देता है।",
                "गुस्से और जल्दबाजी में लिए गए फैसले अक्सर बाद में पछतावे का कारण बनते हैं।",
                "धैर्य का अर्थ धीमे पड़ना नहीं, बल्कि सही समय पर सटीक कदम उठाना है।",
                "हर बातचीत में सुनने की आदत आपकी समझ और सम्मान दोनों को बढ़ाती है।",
            ]),
            ("अध्याय 5: कल सुबह से नई शुरुआत", [
                "बदलाव के लिए किसी बड़े सोमवार का इंतजार मत कीजिए, कल की सुबह ही काफी है।",
                "छोटा कदम लगातार उठाया जाए तो वह किसी भी बड़े जोश से ज्यादा टिकाऊ साबित होता है।",
                "हर दो दिन में ऐसे ही लंबे और व्यावहारिक हिंदी मार्गदर्शन के लिए @surajthoughts को सब्सक्राइब करें।",
                "इस विचार को सहेजें और कल सुबह पहला बीस मिनट अपने लिए रखें।",
            ]),
        ],
    },
    {
        "title": "क्रोध, तुलना और पछतावा छोड़कर शांत जीवन कैसे जीएं — व्यावहारिक हिंदी गाइड",
        "thumb_hook": "शांत जीवन के नियम",
        "chapters": [
            ("अध्याय 1: मन की तीन सबसे बड़ी उलझनें", [
                "इंसान की आधी ऊर्जा क्रोध, दूसरों से तुलना और बीते कल के पछतावे में खर्च हो जाती है।",
                "ये तीनों भावनाएं बाहर की दुनिया को कम और हमारे अपने भीतर के चैन को ज्यादा नुकसान पहुंचाती हैं।",
                "अक्सर हम इन्हें अपनी आदत मानकर चुपचाप इनके साथ जीते रहते हैं।",
                "आज समझेंगे कि व्यावहारिक सोच से इन तीनों बोझों को धीरे-धीरे कैसे हल्का किया जा सकता है।",
            ]),
            ("अध्याय 2: तुलना का अदृश्य जाल", [
                "हम दूसरों के सबसे चमकदार हिस्से की तुलना अपने संघर्ष के सबसे कठिन दिन से कर बैठते हैं।",
                "सोशल मीडिया की झलक किसी के पूरे जीवन की सच्चाई कभी नहीं दिखाती।",
                "असली तुलना सिर्फ इस बात से होनी चाहिए कि क्या आज का मैं कल से थोड़ा बेहतर है।",
                "जब ध्यान अपनी प्रगति पर आता है, तो ईर्ष्या अपने आप खत्म होने लगती है।",
            ]),
            ("अध्याय 3: क्रोध के पीछे छिपी थकान", [
                "ज्यादातर बार गुस्सा किसी और की गलती से नहीं, बल्कि हमारी अपनी थकान और अपेक्षाओं से निकलता है।",
                "तेज शब्दों से कुछ पल की जीत मिल सकती है, लेकिन भरोसे की दीवार में दरार पड़ जाती है।",
                "क्रोध उठते ही जगह बदल देना या कुछ मिनट चुप रहना समझदारी की सबसे बड़ी निशानी है।",
                "माफ करना दूसरे व्यक्ति को नहीं, बल्कि अपने मन को मुक्त करने का तरीका होता है।",
            ]),
            ("अध्याय 4: पछतावे को सीख में बदलना", [
                "बीते हुए फैसलों को कोसते रहने से न समय वापस आता है और न ही आज सुधरता है।",
                "हर गलती अपने साथ एक साफ सबक लेकर आती है ताकि आगे वही दोहराव न हो।",
                "खुद के साथ भी उतनी ही विनम्रता रखिए जितनी आप किसी अच्छे दोस्त के साथ रखते हैं।",
                "सीख लेकर आगे बढ़ना ही परिपक्वता और मानसिक मजबूती की असली पहचान है।",
            ]),
            ("अध्याय 5: सादगी और संतोष का रास्ता", [
                "कम चीजों, कम दिखावे और साफ विचारों के साथ जीवन कहीं ज्यादा हल्का हो जाता है।",
                "जो पास है उसके लिए कृतज्ञता और जो करना है उसके लिए ईमानदार मेहनत ही असली संतुलन है।",
                "नियमित प्रेरणादायक और शांत कहानियों के लिए @surajthoughts को सब्सक्राइब जरूर करें।",
                "अपना ध्यान रखें और आज अपने मन से कोई एक अनावश्यक बोझ उतार दें।",
            ]),
        ],
    },
)

CHAPTER_THEMES: Tuple[Tuple[Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int]], ...] = (
    ((16, 22, 38), (38, 56, 86), (245, 179, 53)),    # Midnight slate + gold
    ((22, 29, 25), (42, 72, 58), (134, 239, 172)),   # Deep forest + sage emerald
    ((34, 20, 26), (78, 38, 54), (251, 191, 114)),   # Warm dusk plum + amber
    ((24, 24, 30), (58, 52, 78), (196, 181, 253)),   # Reflective indigo + soft violet
    ((28, 22, 16), (76, 54, 34), (253, 224, 71)),    # Golden saffron earth
)


def _norm_key(text: str) -> str:
    return re.sub(r"[^0-9a-z\u0900-\u097f]+", "", (text or "").lower())


def resolve_long_due_slot(
    now_ist: datetime.datetime,
    completed_long_dates: Set[str],
    force: bool = False,
) -> Optional[Dict[str, Any]]:
    """Every-2-days cadence for 7:00 PM IST <15m Long videos on @surajthoughts."""
    today_d = now_ist.date()
    parsed_dates: List[datetime.date] = []
    for ds in completed_long_dates:
        try:
            parsed_dates.append(datetime.date.fromisoformat(str(ds).strip()[:10]))
        except ValueError:
            continue

    last_d = max(parsed_dates) if parsed_dates else None
    if force:
        target_d = today_d if not last_d or (today_d - last_d).days >= 2 else (last_d + datetime.timedelta(days=2))
        target_dt = datetime.datetime(target_d.year, target_d.month, target_d.day, 19, 0, 0, tzinfo=IST)
        pub_utc = (
            target_dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            if target_dt >= now_ist + datetime.timedelta(minutes=2)
            else None
        )
        return {"date_str": target_d.isoformat(), "target_ist": target_dt.isoformat(), "publish_at_utc": pub_utc}

    if today_d.isoformat() in completed_long_dates:
        return None
    if last_d is not None and (today_d - last_d).days < 2:
        return None

    # Allow 14:00 IST .. 22:55 IST so pre-scheduled publishAt (19:00 IST) or catch-up runs work reliably
    target_dt = datetime.datetime(today_d.year, today_d.month, today_d.day, 19, 0, 0, tzinfo=IST)
    win_start = datetime.datetime(today_d.year, today_d.month, today_d.day, 14, 0, 0, tzinfo=IST)
    win_end = datetime.datetime(today_d.year, today_d.month, today_d.day, 22, 55, 0, tzinfo=IST)
    if win_start <= now_ist <= win_end:
        pub_utc = (
            target_dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            if target_dt >= now_ist + datetime.timedelta(minutes=2)
            else None
        )
        return {"date_str": today_d.isoformat(), "target_ist": target_dt.isoformat(), "publish_at_utc": pub_utc}
    return None


def _try_gemini_long_spec(known_titles: Set[str], today_str: str) -> Optional[Dict[str, Any]]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    prompt = (
        f"Date: {today_str}. Write a calm, deeply thoughtful original Hindi Long-Form video script for '@surajthoughts' "
        "(mindset, clarity, daily habits, emotional balance). Strictly under 15 minutes (target ~600-780 spoken Hindi words). "
        "Rules: 100% original Devanagari Hindi, natural human storytelling speaking to one listener, NO '#Shorts' anywhere, "
        "NO medical/legal/financial advice or AI-doctor/advisor claims, NO copying other creators. "
        f"Avoid repeating any of these titles: {sorted(known_titles)[-10:]}. "
        'Return ONLY valid JSON: {"title": "...", "thumb_hook": "2-4 Hindi words", '
        '"chapters": [{"chapter_title": "...", "lines": ["sentence 1", "sentence 2", "sentence 3", "sentence 4"]}]} '
        "(exactly 5 chapters, each with 4 natural Hindi spoken sentences)."
    )
    try:
        resp = requests.post(
            url,
            json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.7, "maxOutputTokens": 1800}},
            timeout=50,
        )
        resp.raise_for_status()
        raw = "".join(p.get("text", "") for p in resp.json().get("candidates", [{}])[0].get("content", {}).get("parts", []))
        m = re.search(r"\{.*\}", raw, re.S)
        if not m:
            return None
        parsed = json.loads(m.group(0))
        title = str(parsed.get("title", "")).replace("#Shorts", "").replace("#shorts", "").strip()[:95]
        chaps = parsed.get("chapters") or []
        if not title or _norm_key(title) in {_norm_key(t) for t in known_titles} or len(chaps) < 4:
            return None
        norm_chapters: List[Tuple[str, List[str]]] = []
        total_words = 0
        for ch in chaps[:6]:
            ct = str(ch.get("chapter_title") or "अध्याय").strip()
            lns = [str(x).strip() for x in (ch.get("lines") or []) if len(str(x).strip()) >= 8]
            if lns:
                norm_chapters.append((ct, lns[:6]))
                total_words += sum(len(x.split()) for x in lns[:6])
        if len(norm_chapters) < 4 or total_words < 220:
            return None
        return {
            "title": title,
            "thumb_hook": str(parsed.get("thumb_hook") or title[:24]).strip(),
            "chapters": norm_chapters,
            "source": "gemini_original_hindi",
        }
    except Exception:
        return None


def pick_unique_long_spec(known_titles: Set[str], today_str: str, allow_gemini: bool = True) -> Dict[str, Any]:
    if allow_gemini:
        gem = _try_gemini_long_spec(known_titles, today_str)
        if gem:
            return gem

    used_norms = {_norm_key(t) for t in known_titles if t}
    for cand in CURATED_HINDI_LONG_TOPICS:
        if _norm_key(cand["title"]) not in used_norms:
            return {**cand, "source": "curated_mindset_hindi"}

    idx = len(used_norms) % len(CURATED_HINDI_LONG_TOPICS)
    base = CURATED_HINDI_LONG_TOPICS[idx]
    dt_lbl = datetime.date.fromisoformat(today_str).strftime("%d %b %Y")
    return {
        "title": f"{base['title'][:78]} ({dt_lbl})",
        "thumb_hook": base["thumb_hook"],
        "chapters": base["chapters"],
        "source": "curated_mindset_hindi_rotated",
    }


def _resolve_hindi_font(repo_root: Path) -> Path | None:
    for cand in (
        repo_root / "assets" / "fonts" / "NotoSansDevanagari-Bold.ttf",
        repo_root / "assets" / "fonts" / "NotoSans-Bold.ttf",
        Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"),
        Path("/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"),
        Path(r"C:\Windows\Fonts\Nirmala.ttc"),
    ):
        if cand.exists():
            return cand
    return None


def _load_font(font_path: Path | None, size: int):
    if font_path is None:
        return ImageFont.load_default()
    if str(font_path).lower().endswith(".ttc"):
        try:
            return ImageFont.truetype(str(font_path), size, index=1)
        except Exception:
            pass
    try:
        return ImageFont.truetype(str(font_path), size)
    except Exception:
        return ImageFont.load_default()


async def _synth_lines_edge(segments: List[Tuple[str, Path]], voice: str) -> None:
    import edge_tts

    for text, out_mp3 in segments:
        comm = edge_tts.Communicate(text, voice, rate="-3%", pitch="-1Hz")
        await comm.save(str(out_mp3))


def _render_scene_plate(
    out_png: Path,
    logo_path: Path,
    font_path: Path | None,
    chapter_idx: int,
    chapter_title: str,
    caption_line: str,
    beat_idx: int,
) -> None:
    w, h = 1920, 1080
    c_top, c_bot, accent = CHAPTER_THEMES[chapter_idx % len(CHAPTER_THEMES)]
    img = Image.new("RGBA", (w, h), (*c_top, 255))
    draw = ImageDraw.Draw(img)

    # Smooth vertical twilight atmospheric gradient
    for y in range(0, h, 4):
        t = y / float(h)
        r = int(c_top[0] * (1.0 - t) + c_bot[0] * t)
        g = int(c_top[1] * (1.0 - t) + c_bot[1] * t)
        b = int(c_top[2] * (1.0 - t) + c_bot[2] * t)
        draw.rectangle([0, y, w, min(h, y + 4)], fill=(r, g, b, 255))

    # Subtle ambient horizon bokeh circles & calm wave line (100% owner-generated)
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for k in range(5):
        cx = int((w * (0.18 + 0.17 * k + 0.04 * math.sin(beat_idx + k))) % w)
        cy = int(h * (0.28 + 0.10 * math.cos(chapter_idx + k)))
        rad = 110 + (k % 3) * 65
        od.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(*accent, 22))
    od.rectangle([0, int(h * 0.72), w, h], fill=(8, 12, 20, 165))
    img.alpha_composite(ov)
    draw = ImageDraw.Draw(img)

    # Official @surajthoughts logo in TOP-RIGHT corner (aspect-preserved)
    if logo_path.exists():
        lg = Image.open(logo_path).convert("RGBA")
        lw = 340
        lh = max(60, int(round(lg.height * (lw / float(max(1, lg.width))))))
        lg = lg.resize((lw, lh), Image.Resampling.LANCZOS)
        img.alpha_composite(lg, (w - lw - 44, 34))

    # Chapter header card top-left
    ch_font = _load_font(font_path, 40)
    draw.rounded_rectangle([72, 68, 960, 146], radius=16, fill=(10, 16, 28, 200), outline=(*accent, 220), width=3)
    draw.text((104, 107), chapter_title[:52], font=ch_font, fill=(*accent, 255), anchor="lm")

    # Central calm reflection panel
    sub_f = _load_font(font_path, 54)
    wrapped = "\n".join(textwrap.wrap(caption_line.strip(), width=38)[:2])
    draw.multiline_text((w // 2 + 3, int(h * 0.50) + 3), wrapped, font=sub_f, fill=(0, 0, 0, 220), anchor="mm", align="center", spacing=18)
    draw.multiline_text((w // 2, int(h * 0.50)), wrapped, font=sub_f, fill=(255, 255, 255, 255), anchor="mm", align="center", spacing=18)

    # Subtle bottom bar
    cap_f = _load_font(font_path, 30)
    draw.text((w // 2, h - 62), "@surajthoughts • शांत और स्पष्ट हिंदी विचार", font=cap_f, fill=(215, 225, 238, 230), anchor="mm")

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_png, quality=92)


def _render_long_thumbnail(
    out_jpg: Path,
    logo_path: Path,
    font_path: Path | None,
    thumb_hook: str,
) -> None:
    w, h = 1280, 720
    img = Image.new("RGBA", (w, h), (16, 24, 42, 255))
    draw = ImageDraw.Draw(img)
    for y in range(0, h, 4):
        t = y / float(h)
        draw.rectangle([0, y, w, min(h, y + 4)], fill=(int(18 + 24 * t), int(26 + 30 * t), int(46 + 24 * t), 255))
    draw.rectangle([42, 92, 54, h - 92], fill=(245, 179, 53, 255))

    if logo_path.exists():
        lg = Image.open(logo_path).convert("RGBA")
        lw = 270
        lh = max(50, int(round(lg.height * (lw / float(max(1, lg.width))))))
        lg = lg.resize((lw, lh), Image.Resampling.LANCZOS)
        img.alpha_composite(lg, (w - lw - 36, 30))

    hf = _load_font(font_path, 86)
    lines = "\n".join(textwrap.wrap(thumb_hook.strip() or "मन की शांति", width=16)[:2])
    draw.multiline_text((94, int(h * 0.48) + 4), lines, font=hf, fill=(0, 0, 0, 225), anchor="lm", spacing=16)
    draw.multiline_text((90, int(h * 0.48)), lines, font=hf, fill=(255, 255, 255, 255), anchor="lm", spacing=16)

    bf = _load_font(font_path, 30)
    draw.rounded_rectangle([90, h - 118, 520, h - 56], radius=14, fill=(245, 179, 53, 255))
    draw.text((305, h - 87), "HINDI MINDSET GUIDE", font=bf, fill=(14, 22, 38, 255), anchor="mm")

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_jpg, format="JPEG", quality=92)


def build_surajthoughts_long_package(
    repo_root: Path,
    work_dir: Path,
    known_titles: Set[str],
    today_str: str,
    allow_gemini: bool = True,
) -> Dict[str, Any]:
    """Build a verified <15-minute (1920x1080) Hindi Long MP4 + custom 1280x720 thumbnail."""
    logo_path = repo_root / "assets" / "surajthoughts_logo.png"
    if not logo_path.exists():
        raise FileNotFoundError(f"HARD STOP: Surajthoughts logo missing at {logo_path}")

    font_path = _resolve_hindi_font(repo_root)
    spec = pick_unique_long_spec(known_titles, today_str, allow_gemini=allow_gemini)
    voice = os.getenv("HINDI_TTS_VOICE", "hi-IN-MadhurNeural").strip()

    beats: List[Tuple[int, str, str, Path, Path]] = []
    seg_jobs: List[Tuple[str, Path]] = []
    beat_n = 0
    for ch_idx, (ch_title, lines) in enumerate(spec["chapters"]):
        for line in lines:
            beat_n += 1
            mp3_p = work_dir / f"beat_{beat_n:03d}.mp3"
            png_p = work_dir / f"plate_{beat_n:03d}.png"
            beats.append((ch_idx, ch_title, line, mp3_p, png_p))
            seg_jobs.append((line, mp3_p))

    asyncio.run(_synth_lines_edge(seg_jobs, voice))

    concat_list = work_dir / "audio_concat.txt"
    with open(concat_list, "w", encoding="utf-8") as fh:
        for _, _, _, mp3_p, _ in beats:
            fh.write(f"file '{str(mp3_p).replace(chr(39), '')}'\n")
    vo_mp3 = work_dir / "vo_full.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c:a", "libmp3lame", "-q:a", "3", str(vo_mp3)],
        check=True,
    )

    from clients.video_processor import probe_media_info  # noqa: PLC0415

    # Compute exact beat durations aligned to voice audio
    durations: List[float] = []
    for ch_idx, ch_title, line, mp3_p, png_p in beats:
        dur = max(2.0, float(probe_media_info(mp3_p).get("duration_sec") or 3.5))
        durations.append(dur)
        _render_scene_plate(png_p, logo_path, font_path, ch_idx, ch_title, line, len(durations))

    total_vo_dur = float(probe_media_info(vo_mp3).get("duration_sec") or sum(durations))
    # Cap strictly under 15 minutes (870s)
    if total_vo_dur > MAX_LONG_DURATION_SEC:
        raise RuntimeError(f"Generated Long VO {total_vo_dur:.1f}s exceeds 870s (<15m) cap.")

    vid_concat = work_dir / "vid_concat.txt"
    with open(vid_concat, "w", encoding="utf-8") as fh:
        for (_, _, _, _, png_p), d in zip(beats, durations):
            fh.write(f"file '{str(png_p).replace(chr(39), '')}'\n")
            fh.write(f"duration {d:.3f}\n")
        fh.write(f"file '{str(beats[-1][4]).replace(chr(39), '')}'\n")

    # Gentle owner-created procedural warm chord bed (-25 dB) mixed under -14 LUFS voiceover
    out_mp4 = work_dir / "surajthoughts_long_1080p.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "concat", "-safe", "0", "-i", str(vid_concat),
            "-i", str(vo_mp3),
            "-f", "lavfi", "-i", f"aevalsrc=0.04*sin(2*PI*220*t)+0.03*sin(2*PI*277.18*t)+0.02*sin(2*PI*329.63*t):s=48000:d={total_vo_dur + 2:.2f}",
            "-filter_complex",
            "[0:v]fps=30,scale=1920:1080,format=yuv420p[v];"
            "[1:a]aformat=sample_rates=48000:channel_layouts=stereo,loudnorm=I=-14:TP=-1.5:LRA=9[vo];"
            "[2:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.08[bgm];"
            "[vo][bgm]amix=inputs=2:duration=first:dropout_transition=2,loudnorm=I=-14:TP=-1.5:LRA=9[aout]",
            "-map", "[v]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
            "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
    )

    thumb_jpg = work_dir / "cover_long.jpg"
    _render_long_thumbnail(thumb_jpg, logo_path, font_path, spec.get("thumb_hook", ""))

    # Final media & thumbnail validation before returning
    v_info = probe_media_info(out_mp4)
    final_dur = float(v_info.get("duration_sec") or 0.0)
    if not (60.0 <= final_dur <= MAX_LONG_DURATION_SEC):
        raise RuntimeError(f"Long duration {final_dur:.1f}s outside valid 60-870s (<15m) range.")
    if v_info.get("width") != 1920 or v_info.get("height") != 1080 or not v_info.get("has_audio"):
        raise RuntimeError(f"Invalid Long geometry/audio: {v_info}")
    with Image.open(thumb_jpg) as th:
        st = ImageStat.Stat(th.convert("RGB"))
        if sum(st.stddev) / 3.0 < 10.0 or thumb_jpg.stat().st_size > 1_950_000:
            raise RuntimeError("Long thumbnail validation failed.")

    # Build clean timestamped description
    cur_t = 0.0
    ts_lines: List[str] = []
    chap_offsets: Dict[int, float] = {}
    for (ch_idx, ch_title, _, _, _), d in zip(beats, durations):
        if ch_idx not in chap_offsets:
            chap_offsets[ch_idx] = cur_t
            mm, ss = divmod(int(round(cur_t)), 60)
            ts_lines.append(f"{mm:02d}:{ss:02d} {ch_title}")
        cur_t += d

    description = (
        f"{spec['title']}\n\n"
        f"Timestamps:\n" + "\n".join(ts_lines) + "\n\n"
        "शैक्षिक व मानसिक स्पष्टता के लिए व्यावहारिक हिंदी विचार। "
        "ऐसे ही हर दो दिन में गहरे हिंदी गाइड और रोज़ाना 9 AM, 1 PM, 9 PM Shorts के लिए @surajthoughts को Subscribe करें।\n\n"
        "#Surajthoughts #HindiMindset #LifeLessons #PersonalGrowth #PositiveThinking"
    )
    return {
        "title": spec["title"],
        "description": description,
        "tags": ["surajthoughts", "hindi motivation", "hindi mindset", "life lessons", "self improvement"],
        "source": spec.get("source", "curated"),
        "mp4_path": out_mp4,
        "thumbnail_path": thumb_jpg,
        "duration_sec": final_dur,
        "chapters_count": len(spec["chapters"]),
    }
