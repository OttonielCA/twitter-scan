import json
import logging
import os
import re
import requests
import time
from difflib import SequenceMatcher
from pathlib import Path
from typing import Optional, Dict, List, Set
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

KOL_LIST_PATH = "context/kol-list.md"
SIMILARITY_THRESHOLD = 0.8

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

def get_supabase_client() -> Client:
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)

def extract_username(url: str) -> Optional[str]:
    match = re.search(r'x\.com/([A-Za-z0-9_]+)', url)
    if not match:
        match = re.search(r'twitter\.com/([A-Za-z0-9_]+)', url)
    return match.group(1) if match else None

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

def normalize(text: str) -> str:
    return text.lower().strip() if text else ""

def similar(a, b):
    return SequenceMatcher(None, a, b).ratio()

def main():
    supabase = get_supabase_client()
    
    # 1. Fetch profiles
    logger.info("Fetching profiles from DB...")
    response = supabase.table("kol_profiles").select("*").execute()
    profiles = response.data
    
    # Filter for unlinked profiles (targets for matching)
    unlinked_profiles = []
    
    # Create set of already linked handles to avoid API calls
    linked_handles: Set[str] = set()
    
    for p in profiles:
        handle = p.get("twitter_handle")
        if handle:
            linked_handles.add(handle.lower())
        else:
            unlinked_profiles.append(p)
            
    logger.info(f"DB Stats: {len(profiles)} total, {len(linked_handles)} linked, {len(unlinked_profiles)} unlinked targets.")

    # 2. Read Twitter Links
    logger.info(f"Reading links from {KOL_LIST_PATH}...")
    with open(KOL_LIST_PATH, 'r') as f:
        links = [line.strip() for line in f if line.strip().startswith("https://")]

    processed_count = 0
    skipped_count = 0
    matched_count = 0

    for i, link in enumerate(links):
        username = extract_username(link)
        if not username: 
            continue

        # CHECK: Is this username already in our linked set?
        if username.lower() in linked_handles:
            skipped_count += 1
            continue

        processed_count += 1
        logger.info(f"Processing Unlinked ({processed_count}): {username}")
        
        # Fetch API
        user_data = fetch_twitter_user(username)
        if not user_data: 
            logger.warning(f"  Failed to fetch user data for {username}")
            continue

        # Add to linked handles to avoid re-processing duplicates in the list immediately
        linked_handles.add(username.lower())

        t_name = normalize(user_data.get("name", ""))
        t_user = normalize(user_data.get("userName", ""))

        best_match = None
        best_score = 0

        for p in unlinked_profiles:
            p_name = normalize(p.get("display_name", ""))
            if not p_name: continue

            # Check similarity
            score1 = similar(t_name, p_name)
            score2 = similar(t_user, p_name)
            max_score = max(score1, score2)
            
            # Check containment (if one name is inside the other)
            if (len(t_name) > 3 and len(p_name) > 3) and (t_name in p_name or p_name in t_name):
                max_score = max(max_score, 0.9) 
            
            if max_score > best_score:
                best_score = max_score
                best_match = p

        if best_score >= SIMILARITY_THRESHOLD and best_match:
            logger.info(f"  ⚡ Fuzzy Match ({best_score:.2f}): '{user_data.get('name')}' ~ '{best_match['display_name']}'")
            
            # Update
            wallet = best_match['wallet']
            
            update_data = {
                "twitter_link": link,
                "twitter_handle": user_data.get('userName'),
                "twitter_id": user_data.get('id')
            }
            
            try:
                supabase.table("kol_profiles").update(update_data).eq("wallet", wallet).execute()
                logger.info(f"  ✅ Updated {wallet}")
                matched_count += 1
                
                # Remove from unlinked list to avoid double matching
                if best_match in unlinked_profiles:
                    unlinked_profiles.remove(best_match)
            except Exception as e:
                logger.error(f"Error updating: {e}")
        else:
            logger.info(f"  No match found (Best score: {best_score:.2f})")
        
        time.sleep(1.0)

    logger.info("="*60)
    logger.info(f"Fuzzy Matching Complete.")
    logger.info(f"Links Skipped (Already Linked): {skipped_count}")
    logger.info(f"Links Processed (API Called): {processed_count}")
    logger.info(f"New Matches Found: {matched_count}")
    logger.info("="*60)

if __name__ == "__main__":
    main()
