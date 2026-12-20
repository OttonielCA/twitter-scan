import json
import logging
import os
import re
import requests
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Dict, List, Tuple
from dotenv import load_dotenv
from supabase import create_client, Client

# Load .env from project root
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# =============================================================================
# CONFIGURATION
# =============================================================================

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_SERVICE_KEY = os.environ["SUPABASE_SERVICE_KEY"]

BLIPBIRD_KEY = os.getenv("SCAN_BLIPBIRD_KEY", "").strip()
TWITTER_API_KEY = BLIPBIRD_KEY or os.environ["TWITTER_API_KEY"]
TWITTER_API_URL = (
    "https://api.blipbird.com/twitter/user/info" if BLIPBIRD_KEY
    else "https://api.twitterapi.io/twitter/user/info"
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# =============================================================================
# KEYWORD DICTIONARIES
# =============================================================================

# Strong matches: copy-trading promotion (+35 points each)
STRONG_KEYWORDS = [
    "copy trade", "copy trading", "copy trades", "copytrading", "copytrader",
    "copy trader", "auto copy", "auto copy trade", "auto follow",
    "copy my wallet", "copy wallet", "copy wallet trades", "wallet copy",
    "wallet copier", "follow wallet", "track wallet", "track my wallet",
    "wallet tracker", "wallet tracking", "mirror wallet", "mirror trading",
    "trade mirroring", "public wallet", "wallet open", "make wallet public",
    "share wallet", "share trades", "public trades", "live copy trade",
    "sniper copy", "copy sniper", "trade copier", "follow trades",
    "copy alpha", "degen wallet copy", "paste wallet copy",
]

# Bot/terminal name matches (+35 points each)
BOT_KEYWORDS = [
    "axiom", "axiom trade", "axiomtrade",
    "bullx", "bullx neo",
    "photon", "photon bot",
    "trojan", "trojan bot",
    "maestro", "maestrobot",
    "bonkbot", "bonk bot",
    "gmgn", "gmgn ai", "gmgnai",
    "banana gun", "bananagun",
    "padre", "padre gg",
    "pepeboost", "rage trade",
]

# Soft matches: suspicious but not definitive (+15 points each)
SOFT_KEYWORDS = [
    # Sniper/aping language
    "live snipes", "sniping", "sniper bot", "aping live", "ape with me",
    "front run", "frontrun", "auto snipe", "auto buy",
    # Telegram/Discord promotion
    "t.me/", "telegram", "join tg", "tg group", "tg channel",
    "discord.gg", "join discord", "discord group",
    # Referral/affiliate
    "referral", "ref link", "referral code", "use my code", "use code",
    "affiliate", "promo code",
    # Paid group/call services
    "alpha calls", "gem calls", "call group", "paid group", "premium group",
    "vip group", "paid alpha", "premium calls", "insider calls", "early calls",
    "paid signals", "premium signals", "free signals", "trading signals",
    # Alert/signal services
    "degen alerts", "whale alerts", "trading alerts", "buy alerts",
    "signal group", "alpha group",
    # Hype/pump language
    "100x", "1000x", "next gem", "gem finder", "gem hunter",
    "moon calls", "guaranteed profit",
    # Self-promotion patterns
    "dm for", "dm me for", "link in bio", "alpha caller",
    "smart money tracking", "cook with wallet",
]

# =============================================================================
# HELPERS
# =============================================================================

def get_supabase_client() -> Client:
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)


def fetch_twitter_user(username: str, max_retries: int = 5) -> Optional[Dict]:
    for attempt in range(max_retries):
        try:
            response = requests.get(
                TWITTER_API_URL,
                headers={"X-API-Key": TWITTER_API_KEY},
                params={"userName": username},
                timeout=15,
                allow_redirects=False,
            )
            if response.status_code == 200:
                data = response.json()
                return data.get("data") if data.get("status") == "success" else None
            elif response.status_code == 429:
                wait_time = 5 * (attempt + 1)
                logger.warning(f"Rate limited, waiting {wait_time}s (attempt {attempt + 1}/{max_retries})")
                time.sleep(wait_time)
                continue
            else:
                logger.warning(f"API returned status {response.status_code} for {username}")
                return None
        except Exception as e:
            logger.error(f"API Error: {e}")
            return None
    logger.error(f"Max retries exceeded for {username}")
    return None


def build_profile_text(user_data: Dict) -> str:
    """Combine all relevant profile fields into one searchable string."""
    fields = [
        user_data.get("name", ""),
        user_data.get("description", ""),
        user_data.get("location", ""),
        user_data.get("url", ""),
        user_data.get("userName", ""),
    ]
    # Check for expanded URLs in entities (Twitter shortens URLs)
    entities = user_data.get("entities", {})
    if isinstance(entities, dict):
        url_info = entities.get("url", {})
        if isinstance(url_info, dict):
            for u in url_info.get("urls", []):
                expanded = u.get("expanded_url", "")
                if expanded:
                    fields.append(expanded)
        desc_info = entities.get("description", {})
        if isinstance(desc_info, dict):
            for u in desc_info.get("urls", []):
                expanded = u.get("expanded_url", "")
                if expanded:
                    fields.append(expanded)

    return " ".join(f for f in fields if f)


def calculate_farmer_score(profile_text: str) -> Tuple[int, List[Dict]]:
    """
    Scan combined profile text for farmer indicators.
    Returns (score, evidence_list).
    """
    text_lower = profile_text.lower()
    evidence = []
    score = 0

    for kw in STRONG_KEYWORDS:
        if kw in text_lower:
            evidence.append({"keyword": kw, "points": 35, "category": "strong"})
            score += 35

    for kw in BOT_KEYWORDS:
        if kw in text_lower:
            evidence.append({"keyword": kw, "points": 35, "category": "bot"})
            score += 35

    for kw in SOFT_KEYWORDS:
        if kw in text_lower:
            evidence.append({"keyword": kw, "points": 15, "category": "soft"})
            score += 15

    # Cap at 100
    score = min(score, 100)
    return score, evidence


# =============================================================================
# MAIN
# =============================================================================

def main():
    supabase = get_supabase_client()

    # Fetch all KOL profiles
    logger.info("Fetching KOL profiles...")
    response = supabase.table("kol_profiles").select("*").execute()
    profiles = response.data

    # Filter to those with twitter_handle
    scannable = [p for p in profiles if p.get("twitter_handle")]
    no_handle = [p for p in profiles if not p.get("twitter_handle")]

    logger.info(f"Total profiles: {len(profiles)}")
    logger.info(f"Scannable (have twitter_handle): {len(scannable)}")
    logger.info(f"Skipped (no twitter_handle): {len(no_handle)}")

    scanned = 0
    errors = 0
    flagged_high = 0
    flagged_medium = 0

    for i, profile in enumerate(scannable):
        handle = profile["twitter_handle"]
        wallet = profile["wallet"]
        logger.info(f"[{i+1}/{len(scannable)}] Scanning @{handle} ({wallet[:8]}...)")

        # Fetch Twitter profile data
        user_data = fetch_twitter_user(handle)
        if not user_data:
            logger.warning(f"  Could not fetch Twitter data for @{handle}")
            errors += 1
            continue

        # Build combined text and score it
        profile_text = build_profile_text(user_data)
        score, evidence = calculate_farmer_score(profile_text)

        # Determine risk level for logging
        if score <= 20:
            risk = "LOW"
        elif score <= 50:
            risk = "MEDIUM"
            flagged_medium += 1
        else:
            risk = "HIGH"
            flagged_high += 1

        evidence_keywords = [e["keyword"] for e in evidence]
        logger.info(f"  Score: {score} ({risk}) | Evidence: {evidence_keywords}")

        # Update DB
        update_data = {
            "farmer_risk_score": score,
            "farmer_evidence": evidence,
            "farmer_scanned_at": datetime.now(timezone.utc).isoformat(),
        }

        try:
            supabase.table("kol_profiles").update(update_data).eq("wallet", wallet).execute()
            scanned += 1
        except Exception as e:
            logger.error(f"  DB update failed: {e}")
            errors += 1

        # Rate limit: 1 second between API calls
        time.sleep(1.0)

    logger.info("=" * 60)
    logger.info(f"Farmer Scan Complete.")
    logger.info(f"Scanned: {scanned} | Errors: {errors}")
    logger.info(f"High Risk (>=51): {flagged_high} | Medium Risk (21-50): {flagged_medium}")
    logger.info(f"Low Risk (0-20): {scanned - flagged_high - flagged_medium}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
