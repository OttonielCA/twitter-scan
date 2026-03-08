# pip install requests supabase rich python-dotenv

import requests
import time
import datetime
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich import box
from rich.table import Table
from supabase import create_client, Client

# Load .env from project root
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

console = Console()

# =============================================================================
# CONFIGURATION
# =============================================================================

# 1. Source Supabase (Public - Read Only)
SOURCE_SUPABASE_URL = os.environ["SOURCE_SUPABASE_URL"]
SOURCE_SUPABASE_REST_URL = f"{SOURCE_SUPABASE_URL}/rest/v1"
SOURCE_TABLE_NAME = "transactions_realtime"
SOURCE_SUPABASE_ANON_KEY = os.environ["SOURCE_SUPABASE_ANON_KEY"]

source_headers = {
    "apikey": SOURCE_SUPABASE_ANON_KEY,
    "Authorization": f"Bearer {SOURCE_SUPABASE_ANON_KEY}",
}

# 2. Destination Supabase (Your DB - Write)
DEST_SUPABASE_URL = os.environ["SUPABASE_URL"]
DEST_SUPABASE_KEY = os.environ["SUPABASE_SERVICE_KEY"]

# Global state
monitored_wallets = set()
latest_timestamp = 0

def get_dest_client() -> Client:
    return create_client(DEST_SUPABASE_URL, DEST_SUPABASE_KEY)

def load_monitored_wallets(supabase: Client):
    """Fetch all wallet addresses from kol_profiles table"""
    global monitored_wallets
    try:
        # Fetch only the wallet column
        response = supabase.table("kol_profiles").select("wallet").execute()
        
        current_wallets = set()
        if response.data:
            for record in response.data:
                w = record.get("wallet")
                if w:
                    current_wallets.add(w)
        
        count_diff = len(current_wallets) - len(monitored_wallets)
        if count_diff > 0 or len(current_wallets) != len(monitored_wallets):
            console.print(f"[blue]Loaded {len(current_wallets)} monitored wallets from DB (Change: {count_diff:+})[/blue]")
        
        monitored_wallets = current_wallets
        return True
    except Exception as e:
        console.print(f"[red]Error loading monitored wallets: {e}[/red]")
        return False

def save_trade_to_db(supabase: Client, trade: dict):
    """Insert the trade into the 'trades' table"""
    try:
        # Prepare the record for insertion
        # Mapping 'trades_scraper.py' fields to 'trades' table schema
        
        # Timestamp conversion
        ts = trade.get("timestamp")
        if ts and isinstance(ts, (int, float)):
            ts_iso = datetime.datetime.fromtimestamp(ts).isoformat()
        else:
            ts_iso = datetime.datetime.now().isoformat()

        # Determine token info based on direction
        direction = trade.get("spl_direction", "Unknown")
        is_buy = direction == "Buy"

        # Safe extraction helpers
        def safe_float(val):
            try:
                return float(val)
            except (ValueError, TypeError):
                return 0.0

        record = {
            "timestamp": ts_iso,
            "wallet_address": trade.get("wallet_address"),
            "spl_direction": direction,
            "dex": trade.get("dex"),
            "sol_change": safe_float(trade.get("sol_change")),
            "signature": trade.get("signature"),
            
            # Out Token (what left the wallet)
            "out_token_symbol": trade.get("out_token_symbol"),
            "out_token_address": trade.get("out_token_address"),
            "out_amount": safe_float(trade.get("out_amount")),
            "out_token_image": trade.get("out_token_image"),
            
            # In Token (what entered the wallet)
            "in_token_symbol": trade.get("in_token_symbol"),
            "in_token_address": trade.get("in_token_address"),
            "in_amount": safe_float(trade.get("in_amount")),
            "in_token_image": trade.get("in_token_image"),
        }

        # Insert ignoring duplicates (on conflict do nothing is not directly supported by simple insert without upsert config, 
        # but since 'signature' is UNIQUE, it will throw error if duplicate. We catch that.)
        
        # Using upsert with ignore_duplicates=True equivalent behavior 
        # Supabase-py 'upsert' usually overwrites. To skip duplicates with unique constraint, 
        # we can try insert and catch error, or use on_conflict='signature' if we want to update.
        # Ideally we want to ignore if exists.
        
        try:
            supabase.table("trades").insert(record).execute()
            return True, "Inserted"
        except Exception as insert_err:
            if "duplicate key value violates unique constraint" in str(insert_err):
                return False, "Duplicate"
            else:
                raise insert_err

    except Exception as e:
        # Clean error message
        msg = str(e).split('\n')[0]
        if "duplicate key" in msg: 
            return False, "Duplicate"
        console.print(f"[red]DB Save Error: {msg}[/red]")
        return False, str(e)

def display_trade(trade, saved_status):
    # Timestamp
    ts = trade.get("timestamp")
    time_str = datetime.datetime.fromtimestamp(ts).strftime("%H:%M:%S") if ts else "Now"

    # Direction
    direction = trade.get("spl_direction", "Unknown")
    is_buy = direction == "Buy"
    action_color = "green" if is_buy else "red"
    action = "BUY" if is_buy else "SELL"
    action_emoji = "🟢" if is_buy else "🔴"

    # Wallet
    wallet = trade.get("wallet_address", "Unknown")
    wallet_short = f"{wallet[:4]}...{wallet[-4:]}"

    # Token
    if is_buy:
        token_symbol = trade.get("out_token_symbol") or "?"
        token_amt = f"{trade.get('out_amount', 0):,.2f}"
    else:
        token_symbol = trade.get("in_token_symbol") or "?"
        token_amt = f"{trade.get('in_amount', 0):,.2f}"

    # Status icon
    status_icon = "💾" if saved_status == "Inserted" else "⏭️"
    
    console.print(f"{time_str} | {action_emoji} {action} | {wallet_short} | {token_amt} {token_symbol} | {status_icon} {saved_status}")


def fetch_source_trades(since_ts=None, limit=50):
    params = {
        "select": "*",
        "order": "timestamp.desc",
        "limit": str(limit)
    }
    if since_ts:
        params["timestamp"] = f"gt.{since_ts}"

    try:
        resp = requests.get(f"{SOURCE_SUPABASE_REST_URL}/{SOURCE_TABLE_NAME}", headers=source_headers, params=params, timeout=10)
        if resp.status_code == 200:
            return resp.json()
        return []
    except Exception as e:
        console.print(f"[yellow]Fetch error: {e}[/yellow]")
        return []

def main_loop():
    global latest_timestamp
    
    console.print("[bold magenta]🕵️  KOL Monitor - Live Trade Scraper[/bold magenta]")
    console.print(f"[dim]Source: {SOURCE_SUPABASE_URL}[/dim]")
    console.print(f"[dim]Dest:   {DEST_SUPABASE_URL}[/dim]")
    
    dest_client = get_dest_client()
    
    # 1. Load Monitored Wallets
    if not load_monitored_wallets(dest_client):
        console.print("[red]Failed to load monitored wallets. Exiting.[/red]")
        return

    # 2. Initial Fetch (to set timestamp)
    trades = fetch_source_trades(limit=10)
    if trades:
        latest_timestamp = max(t.get("timestamp", 0) for t in trades)
        console.print(f"[green]Initialized with latest timestamp: {latest_timestamp}[/green]")
    else:
        latest_timestamp = int(time.time())

    console.print("[bold green]🚀 Monitoring started...[/bold green]\n")

    # 3. Polling Loop
    while True:
        # Reload wallets occasionally (every ~60s) - simplified here just poll logic
        # For now, we assume static list or restart script to update
        
        new_trades = fetch_source_trades(since_ts=latest_timestamp)
        
        if new_trades:
            # Process oldest first if we want order, but usually newest first for display
            # Let's sort by timestamp ascending to process in order
            new_trades.sort(key=lambda x: x.get("timestamp", 0))
            
            for trade in new_trades:
                ts = trade.get("timestamp", 0)
                if ts > latest_timestamp:
                    latest_timestamp = ts
                
                wallet = trade.get("wallet_address")
                
                # FILTER: Only process if wallet is in our monitored list
                if wallet in monitored_wallets:
                    success, status = save_trade_to_db(dest_client, trade)
                    display_trade(trade, status)
                # else:
                #     # Optional: Debug print ignored trades
                #     # console.print(f"[dim]Ignored {wallet[:6]}[/dim]")
                #     pass

        time.sleep(5)

if __name__ == "__main__":
    try:
        main_loop()
    except KeyboardInterrupt:
        console.print("\n[bold red]🛑 Stopped[/bold red]")
