# pip install requests rich python-dotenv

import os
import requests
import json
import time
import datetime
from pathlib import Path
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich import box
from rich.table import Table

# Load .env from project root
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

console = Console()

# Supabase configuration
SUPABASE_URL = os.environ["SOURCE_SUPABASE_URL"]
SUPABASE_REST_URL = f"{SUPABASE_URL}/rest/v1"
TABLE_NAME = "transactions_realtime"
SUPABASE_ANON_KEY = os.environ["SOURCE_SUPABASE_ANON_KEY"]

headers = {
    "apikey": SUPABASE_ANON_KEY,
    "Authorization": f"Bearer {SUPABASE_ANON_KEY}",
}

latest_timestamp = 0

def handle_new_trade(record):
    # Timestamp
    ts = record.get("timestamp")
    if ts and isinstance(ts, (int, float)):
        time_str = datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
    else:
        time_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Direction
    direction = record.get("spl_direction", "Unknown")
    is_buy = direction == "Buy"
    action_color = "green" if is_buy else "red"
    action = "BUY" if is_buy else "SELL"
    action_emoji = "🟢" if is_buy else "🔴"

    # Wallet (shortened)
    wallet = record.get("wallet_address", "Unknown")
    wallet_short = f"{wallet[:6]}...{wallet[-4:]}" if len(wallet) > 10 else wallet

    # DEX
    dex = record.get("dex", "Unknown")

    # Token symbol, amount – direction-aware
    if is_buy:
        token_symbol = record.get("out_token_symbol") or (record.get("out_token_address", "?")[:6] + "...")
        token_amount = f"{record.get('out_amount', '?'):,}"
    else:
        token_symbol = record.get("in_token_symbol") or (record.get("in_token_address", "?")[:6] + "...")
        token_amount = f"{record.get('in_amount', '?'):,}"

    # SOL change (formatted)
    sol_change_raw = record.get("sol_change", 0)
    sol_change = f"{sol_change_raw:.6f}" if isinstance(sol_change_raw, (int, float)) else "?"

    # TX link
    signature = record.get("signature", "")
    tx_link = f"https://solscan.io/tx/{signature}" if signature else "N/A"

    # Token image
    token_image = record.get("out_token_image" if is_buy else "in_token_image", "")

    # Title
    title = Text()
    title.append(f"{action_emoji} NEW {action} ", style=f"bold {action_color}")
    title.append(token_symbol, style="bold white")
    title.append(f" ({token_amount})", style=f"bold {action_color}")

    # Content table
    table = Table(box=box.MINIMAL, show_header=False, padding=(0, 1))
    table.add_column(style="dim", width=12)
    table.add_column()

    table.add_row("Time", time_str)
    table.add_row("Wallet", wallet_short)
    table.add_row("DEX", dex)
    table.add_row("SOL Δ", f"{sol_change} SOL")
    table.add_row("TX", tx_link)
    if token_image:
        table.add_row("Image", token_image)

    console.print(Panel(table, title=title, border_style=action_color, padding=(1, 2)))
    console.print()  # Spacing

def fetch_trades(since_ts=None, limit=50):
    params = {
        "select": "*",
        "order": "timestamp.desc",
        "limit": str(limit)
    }
    if since_ts:
        params["timestamp"] = f"gt.{since_ts}"

    try:
        resp = requests.get(f"{SUPABASE_REST_URL}/{TABLE_NAME}", headers=headers, params=params, timeout=10)
        if resp.status_code == 200:
            return resp.json()
        else:
            console.print(f"[yellow]Fetch error {resp.status_code}: {resp.text}[/yellow]")
            return []
    except Exception as e:
        console.print(f"[red]Fetch exception: {e}[/red]")
        return []

def main_loop(poll_interval=5):
    global latest_timestamp

    console.print("[bold magenta]🚀 Kolscan Real-Time Trades Monitor (Polling Mode)[/bold magenta]")
    console.print("[dim]Polling every few seconds for new transactions (reliable fallback since WS pushes unreliable)[/dim]\n")

    # Initial load
    trades = fetch_trades(limit=30)
    if trades:
        trades.sort(key=lambda x: x.get("timestamp", 0))  # Oldest first for initial display
        console.print(f"[bold green]Loaded {len(trades)} recent trades[/bold green]\n")
        for trade in trades:
            handle_new_trade(trade)
            latest_timestamp = max(latest_timestamp, trade.get("timestamp", 0))

    console.print("[bold green]✅ Monitoring for new trades...[/bold green]\n")

    # Polling loop
    while True:
        new_trades = fetch_trades(since_ts=latest_timestamp)
        if new_trades:
            # Newest first for live updates
            new_trades.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
            for trade in new_trades:
                handle_new_trade(trade)
                latest_timestamp = max(latest_timestamp, trade.get("timestamp", 0))

        time.sleep(poll_interval)

if __name__ == "__main__":
    main_loop(poll_interval=5)  # Adjust interval if needed (5-10s is fast but polite)