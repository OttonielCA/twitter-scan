#!/usr/bin/env python3
"""
Kolscan.io Leaderboard Scraper - Simplified Version

A lightweight scraper for manual daily runs. Uses Supabase Python client
with service_role key. No proxies needed. Runs once and exits.

Setup:
    1. Get your Supabase service_role key from Project Settings > API
    2. Fill in SUPABASE_URL and SUPABASE_SERVICE_KEY below
    3. Create tables in Supabase (SQL provided below)

Dependencies:
    source .venv/bin/activate
    pip install playwright supabase
    playwright install chromium

Create Tables SQL (run in Supabase SQL Editor):
    
    CREATE TABLE IF NOT EXISTS kol_profiles (
        wallet TEXT PRIMARY KEY,
        display_name TEXT,
        extra_metadata JSONB
    );

    -- Daily Leaderboard Table
    CREATE TABLE IF NOT EXISTS leaderboard_daily (
        id SERIAL PRIMARY KEY,
        scrape_time TIMESTAMPTZ DEFAULT NOW(),
        rank INTEGER,
        wallet TEXT REFERENCES kol_profiles(wallet),
        display_name TEXT,
        pnl_sol FLOAT,
        pnl_usd FLOAT,
        buys INTEGER,
        sells INTEGER,
        extra_data JSONB
    );
    CREATE INDEX idx_daily_scrape ON leaderboard_daily(scrape_time);
    CREATE INDEX idx_daily_wallet ON leaderboard_daily(wallet);

    -- Weekly Leaderboard Table
    CREATE TABLE IF NOT EXISTS leaderboard_weekly (
        id SERIAL PRIMARY KEY,
        scrape_time TIMESTAMPTZ DEFAULT NOW(),
        rank INTEGER,
        wallet TEXT REFERENCES kol_profiles(wallet),
        display_name TEXT,
        pnl_sol FLOAT,
        pnl_usd FLOAT,
        buys INTEGER,
        sells INTEGER,
        extra_data JSONB
    );
    CREATE INDEX idx_weekly_scrape ON leaderboard_weekly(scrape_time);
    CREATE INDEX idx_weekly_wallet ON leaderboard_weekly(wallet);

    -- Monthly Leaderboard Table
    CREATE TABLE IF NOT EXISTS leaderboard_monthly (
        id SERIAL PRIMARY KEY,
        scrape_time TIMESTAMPTZ DEFAULT NOW(),
        rank INTEGER,
        wallet TEXT REFERENCES kol_profiles(wallet),
        display_name TEXT,
        pnl_sol FLOAT,
        pnl_usd FLOAT,
        buys INTEGER,
        sells INTEGER,
        extra_data JSONB
    );
    CREATE INDEX idx_monthly_scrape ON leaderboard_monthly(scrape_time);
    CREATE INDEX idx_monthly_wallet ON leaderboard_monthly(wallet);

    -- NOTE: Old 'leaderboard_entries' table is deprecated and replaced by daily/weekly/monthly tables.
    -- You can DROP TABLE leaderboard_entries if it still exists.

Usage:
    python kolscan_scraper_simple.py
"""

import asyncio
import logging
import os
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from playwright.async_api import async_playwright, Page
from supabase import create_client, Client

# Load .env from project root
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# =============================================================================
# CONFIGURATION
# =============================================================================

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_SERVICE_KEY = os.environ["SUPABASE_SERVICE_KEY"]

# =============================================================================
# ANTI-DETECTION CONFIG (no proxies needed for manual runs)
# =============================================================================

USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
]

VIEWPORT_SIZES = [
    {"width": 1920, "height": 1080},
    {"width": 1440, "height": 900},
    {"width": 1366, "height": 768},
]

# =============================================================================
# LOGGING
# =============================================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def parse_pnl(pnl_text: str) -> tuple[Optional[float], Optional[float]]:
    """Parse PnL like '+148.40 SOL ($15,528.50)' -> (148.4, 15528.5)"""
    if not pnl_text:
        return None, None
    try:
        sol_match = re.search(r'([+-]?[\d,]+\.?\d*)\s*SOL', pnl_text, re.IGNORECASE)
        pnl_sol = float(sol_match.group(1).replace(',', '')) if sol_match else None

        usd_match = re.search(r'\$([\d,]+\.?\d*)', pnl_text)
        pnl_usd = float(usd_match.group(1).replace(',', '')) if usd_match else None

        return pnl_sol, pnl_usd
    except Exception:
        return None, None


def parse_buys_sells(text: str) -> tuple[Optional[int], Optional[int]]:
    """Parse '105 / 69' -> (105, 69) where first is buys, second is sells"""
    if not text:
        return None, None
    try:
        # Match patterns like "105/69" or "105 / 69" - first is buys (green), second is sells (red)
        match = re.search(r'(\d+)\s*/\s*(\d+)', text)
        if match:
            buys = int(match.group(1))
            sells = int(match.group(2))
            return buys, sells
    except Exception:
        pass
    return None, None


async def random_sleep(min_sec: float = 2.0, max_sec: float = 5.0):
    """Random async sleep"""
    await asyncio.sleep(random.uniform(min_sec, max_sec))


# =============================================================================
# SUPABASE OPERATIONS
# =============================================================================

def get_supabase_client() -> Client:
    """Create Supabase client"""
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)


async def upsert_profile(supabase: Client, wallet: str, **kwargs) -> bool:
    """Upsert KOL profile. Returns True on success."""
    try:
        # Check if exists
        existing = supabase.table("kol_profiles").select("wallet").eq("wallet", wallet).execute()
        
        if existing.data:
            # Update only if new info provided
            update_data = {k: v for k, v in kwargs.items() if v is not None}
            if update_data:
                supabase.table("kol_profiles").update(update_data).eq("wallet", wallet).execute()
        else:
            # Insert new
            data = {"wallet": wallet, **{k: v for k, v in kwargs.items() if v is not None}}
            supabase.table("kol_profiles").insert(data).execute()
        return True
    except Exception as e:
        logger.error(f"Failed to upsert profile for {wallet}: {e}")
        return False


async def insert_entry(supabase: Client, wallet: str, timeframe: str, data: dict) -> bool:
    """Insert leaderboard entry into timeframe-specific table. Returns True on success."""
    try:
        # Determine table name based on timeframe
        table_name = f"leaderboard_{timeframe}"
        
        entry = {
            "wallet": wallet,
            "rank": data.get("rank", 0),
            "display_name": data.get("display_name"),
            "pnl_sol": data.get("pnl_sol"),
            "pnl_usd": data.get("pnl_usd"),
            "buys": data.get("buys"),
            "sells": data.get("sells"),
        }
        supabase.table(table_name).insert(entry).execute()
        return True
    except Exception as e:
        logger.error(f"Failed to insert entry for {wallet} into {table_name}: {e}")
        return False


# =============================================================================
# SCRAPING FUNCTIONS
# =============================================================================

async def extract_card_data(card, rank_counter: int = 0) -> Optional[dict]:
    """Extract data from a leaderboard card using exact selectors from context.md"""
    try:
        data = {}

        # Get card HTML to check for special rank classes
        card_class = await card.get_attribute('class') or ''
        
        # RANK: Handle special cases for 1st, 2nd, 3rd place
        rank = None
        if 'firstPlace' in card_class:
            rank = 1
        elif 'secondPlace' in card_class:
            rank = 2
        elif 'thirdPlace' in card_class:
            rank = 3
        else:
            # For other ranks: span with specific style containing h1 with number
            rank_span = await card.query_selector('span[style*="width:30px"][style*="display:flex"]')
            if rank_span:
                rank_h1 = await rank_span.query_selector('h1')
                if rank_h1:
                    rank_text = await rank_h1.inner_text()
                    try:
                        rank = int(rank_text.strip())
                    except ValueError:
                        pass
        
        # Fallback to counter if still no rank
        if not rank and rank_counter > 0:
            rank = rank_counter
            
        data['rank'] = rank

        # WALLET: Get from href attribute on the account link
        account_link = await card.query_selector('a[href*="/account/"]')
        if not account_link:
            logger.warning("Could not find account link")
            return None
            
        href = await account_link.get_attribute('href')
        if href:
            match = re.search(r'/account/([A-Za-z0-9]+)\?timeframe=', href)
            if match:
                data['wallet'] = match.group(1)
        
        if not data.get('wallet'):
            logger.warning("Could not extract wallet from href")
            return None

        # NAME: Try multiple strategies
        # Strategy 1: h1 with specific style inside account link
        name_elem = await account_link.query_selector('h1[style*="font-size:20px"]')
        if name_elem:
            data['display_name'] = (await name_elem.inner_text()).strip()
        else:
            # Strategy 2: Any h1 inside the card that isn't PnL
            all_h1s = await card.query_selector_all('h1')
            for h1 in all_h1s:
                text = (await h1.inner_text()).strip()
                # Skip if it looks like a rank (number) or PnL (contains $ or SOL)
                if not text.isdigit() and '$' not in text and 'SOL' not in text.upper():
                    data['display_name'] = text
                    break

        # PNL: Get from totalProfitNum class
        pnl_elem = await card.query_selector('[class*="totalProfitNum"]')
        if pnl_elem:
            pnl_h1s = await pnl_elem.query_selector_all('h1')
            pnl_text = ' '.join([await h.inner_text() for h in pnl_h1s])
            data['pnl_sol'], data['pnl_usd'] = parse_pnl(pnl_text)

        # BUYS/SELLS: Regex search on the entire card text
        # This matches "105/69" or "105 / 69" regardless of HTML structure
        card_text = await card.inner_text()
        
        # Look for pattern: Number / Number (e.g. "105/69")
        # Exclude dates or other patterns if necessary
        bs_match = re.search(r'(\d+)\s*/\s*(\d+)', card_text)
        if bs_match:
            try:
                data['buys'] = int(bs_match.group(1))
                data['sells'] = int(bs_match.group(2))
            except ValueError:
                pass

        return data
    except Exception as e:
        logger.warning(f"Error extracting card: {e}")
        return None


async def human_scroll(page: Page, max_attempts: int = 100):
    """Aggressive scroll until no new content loads using multiple strategies"""
    
    # Try to find the scrollable container first
    # Based on context.md, it might be the background or container div
    container_selector = None
    potential_containers = [
        'div[class*="leaderboardBackground"]',
        'div[class*="leaderboardContainer"]',
        'div[class*="infiniteScroll"]'  # Common naming
    ]
    
    for selector in potential_containers:
        elem = await page.query_selector(selector)
        if elem:
            # Check if it has overflow
            overflow = await elem.evaluate('el => window.getComputedStyle(el).overflowY')
            if overflow in ['auto', 'scroll']:
                container_selector = selector
                logger.info(f"Found scrollable container: {selector}")
                break
    
    last_height = 0
    same_count = 0
    attempts = 0
    cards_count = 0

    while same_count < 5 and attempts < max_attempts:
        # Strategy 1: Scroll specific container if found
        if container_selector:
            await page.evaluate(f"""
                const el = document.querySelector('{container_selector}');
                if (el) {{
                    el.scrollBy({{top: 1000, behavior: 'smooth'}});
                }}
            """)
        else:
            # Strategy 2: Window scroll
            await page.evaluate(f"window.scrollBy({{top: 1000, behavior: 'smooth'}})")
            
        # Strategy 3: Press End key (often works best for infinite scroll)
        await page.keyboard.press("End")
        
        # Wait for content load
        await random_sleep(2.0, 3.5)
        
        # Check progress
        new_cards = await page.query_selector_all('div[class*="leaderboardUser"]')
        new_cards_count = len(new_cards)
        
        # Check height (body or container)
        if container_selector:
            new_height = await page.evaluate(f"document.querySelector('{container_selector}').scrollHeight")
        else:
            new_height = await page.evaluate("document.body.scrollHeight")
        
        if new_cards_count == cards_count:
            same_count += 1
            logger.debug(f"No new cards loaded ({same_count}/5) - Count: {new_cards_count}")
            
            # If stuck, try scrolling back up a bit and down again to trigger observers
            if same_count == 2:
                await page.evaluate("window.scrollBy({top: -500, behavior: 'smooth'})")
                await random_sleep(1.0, 1.5)
        else:
            same_count = 0
            cards_count = new_cards_count
            logger.info(f"  Loaded {new_cards_count} cards so far...")
        
        attempts += 1

    logger.info(f"  Finished scrolling: {attempts} attempts, {cards_count} total cards")
    return cards_count


async def scrape_timeframe(page: Page, timeframe: str, supabase: Client) -> int:
    """Scrape one timeframe. Returns count of entries saved."""
    logger.info(f"\n📊 Scraping {timeframe.upper()}")

    tab_map = {'daily': 'Daily', 'weekly': 'Weekly', 'monthly': 'Monthly'}
    tab_text = tab_map.get(timeframe, timeframe.capitalize())

    try:
        # Click tab
        tab = await page.wait_for_selector(f'text="{tab_text}"', timeout=10000)
        if tab:
            await tab.click()
            logger.info(f"  Clicked {tab_text} tab")
            await random_sleep(3, 5)  # Longer wait after tab click

        # Wait for cards
        await page.wait_for_selector('div[class*="leaderboardUser"]', timeout=15000)
        await random_sleep(2, 3)

        # Scroll to load ALL content
        await human_scroll(page)

        # Extract cards
        cards = await page.query_selector_all('div[class*="leaderboardUser"]')
        logger.info(f"  Found {len(cards)} total cards")

        seen_wallets = set()
        saved = 0
        rank_counter = 0

        for card in cards:
            rank_counter += 1
            data = await extract_card_data(card, rank_counter)
            if not data:
                continue

            wallet = data.get('wallet')
            if not wallet or wallet in seen_wallets:
                continue

            seen_wallets.add(wallet)

            # Debug log for first few entries
            if saved < 3:
                logger.info(f"    Extracted: {data.get('display_name')} | Wallet: {wallet[:20]}... | Buys: {data.get('buys')} | Sells: {data.get('sells')}")

            # Save to Supabase
            profile_ok = await upsert_profile(
                supabase, wallet,
                display_name=data.get('display_name')
            )

            entry_ok = await insert_entry(supabase, wallet, timeframe, data)

            if profile_ok and entry_ok:
                saved += 1

        logger.info(f"  ✅ Saved {saved}/{len(cards)} entries")
        return saved

    except Exception as e:
        logger.error(f"  ❌ Error scraping {timeframe}: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return 0


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

async def run_scraper():
    """Run the scraper once - daily, weekly, monthly - then exit."""
    
    # Validate config
    if "your-project" in SUPABASE_URL or "..." in SUPABASE_SERVICE_KEY:
        logger.error("❌ Please configure SUPABASE_URL and SUPABASE_SERVICE_KEY")
        logger.error("   Get these from your Supabase Project Settings > API")
        sys.exit(1)

    logger.info("=" * 60)
    logger.info("🚀 Kolscan Leaderboard Scraper (Daily Run)")
    logger.info("=" * 60)
    start_time = datetime.now(timezone.utc)

    supabase = get_supabase_client()
    logger.info("✅ Connected to Supabase")

    async with async_playwright() as p:
        # Launch browser (no proxy, headless)
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport=random.choice(VIEWPORT_SIZES),
            user_agent=random.choice(USER_AGENTS)
        )

        # Anti-detection
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            Object.defineProperty(navigator, 'plugins', {get: () => [1,2,3]});
            window.chrome = {runtime: {}};
        """)

        page = await context.new_page()
        logger.info("🌐 Navigating to kolscan.io/leaderboard...")
        
        await page.goto("https://kolscan.io/leaderboard", wait_until="networkidle")
        await random_sleep(3, 5)

        # Scrape all timeframes
        total_saved = 0
        timeframes = ['daily', 'weekly', 'monthly']

        for i, tf in enumerate(timeframes):
            count = await scrape_timeframe(page, tf, supabase)
            total_saved += count

            if i < len(timeframes) - 1:
                delay = random.uniform(30, 60)
                logger.info(f"⏳ Waiting {delay:.0f}s before next timeframe...")
                await asyncio.sleep(delay)

        await context.close()
        await browser.close()

    duration = (datetime.now(timezone.utc) - start_time).total_seconds()
    logger.info("\n" + "=" * 60)
    logger.info(f"✅ Complete! Saved {total_saved} total entries in {duration:.0f}s")
    logger.info("=" * 60)


if __name__ == "__main__":
    try:
        asyncio.run(run_scraper())
    except KeyboardInterrupt:
        logger.info("\n🛑 Stopped by user")
    except Exception as e:
        logger.error(f"\n💥 Fatal error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        sys.exit(1)
