# Kolscan.io Real-Time Trades Scraper – Full Context & Architecture
Last updated: 2026-02-03  
Project goal: Continuously monitor new trades visible on https://kolscan.io/trades and display them in a clean, human-readable terminal format.

## 1. Core Discovery & Architecture Summary

Kolscan.io uses Supabase (PostgreSQL + Realtime) as backend.

- Project ref: odllxoobvwycaojooxvl
- Realtime WebSocket: wss://odllxoobvwycaojooxvl.supabase.co/realtime/v1/websocket?apikey=...
- Anon key (public): eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im9kbGx4b29idnd5Y2Fvam9veHZsIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NDg0MDYyNTcsImV4cCI6MjA2Mzk4MjI1N30.p8yssMZkn-TwOEkCRgO668egOlYBZuVJT0TRmqRzoqk
- Channel / Topic: realtime:new-transactions-all
- Table name: transactions_realtime (public schema)
- Change type subscribed to: INSERT only

Important findings:
- WebSocket subscription connects and receives "phx_reply" ok + "Subscribed to PostgreSQL" messages
- HOWEVER — new INSERT events are NOT pushed over WebSocket in practice (despite browser receiving them)
  → Probable cause: Row Level Security (RLS) or broadcast filtering on Supabase side — public anon key only sees pushes when authenticated via browser session/cookies or specific config
- REST endpoint (GET /rest/v1/transactions_realtime) works reliably with anon key → returns newest rows when ordered by timestamp.desc

Conclusion → Most stable & currently used solution = **short polling of REST API** (every 5–10 seconds)

## 2. Data Shape – transactions_realtime table (observed fields)

All records contain (not exhaustive – based on live samples):

| Field                  | Type     | Example / Meaning                                                                 | Used for display? |
|-----------------------|----------|-----------------------------------------------------------------------------------|-------------------|
| wallet_address        | string   | "9qdiDGhXrGqPN4CTGvyKwFKHrgJSGn836cjkVcGfPd6N"                                 | Yes – shortened   |
| signature             | string   | Solana tx hash                                                                    | Yes – solscan link|
| dex                   | string   | "Pump.fun", "Raydium CPMM", "Pump AMM", "Raydium"                                 | Yes               |
| in_amount             | number   | 0 (for buys), large number (for sells)                                            | Conditional       |
| in_token_address      | string   | Mint address or empty                                                             | Conditional       |
| in_token_symbol       | string   | e.g. "CONCH", ""                                                                  | Conditional       |
| in_token_image        | string   | IPFS / https URL or empty                                                         | Yes if present    |
| out_amount            | number   | large number (for buys), 0 (for sells)                                            | Conditional       |
| out_token_address     | string   | Mint address or empty                                                             | Conditional       |
| out_token_symbol      | string   | e.g. "BANKR", "BOBO"                                                              | Conditional       |
| out_token_image       | string   | IPFS / https URL or empty                                                         | Yes if present    |
| sol_change            | float    | Net SOL movement / fee (usually positive small value ~0.1–5 SOL)                  | Yes               |
| spl_direction         | string   | "Buy" or "Sell" — **most reliable direction indicator**                          | Yes – critical    |
| timestamp             | integer  | Unix timestamp (seconds) – e.g. 1770023395                                        | Yes – sorting & display |

Key insight:
- Use **spl_direction** to determine buy/sell (not inferred from amounts)
- For buys: show out_token_symbol + out_amount
- For sells: show in_token_symbol + in_amount
- sol_change is **not** the trade value in SOL — it's usually the SOL fee or net change

## 3. Current Implementation (Polling – working version)

Language:        Python 3
Dependencies:    requests, rich
Polling interval: 5 seconds (adjustable)
Strategy:
1. On startup: fetch last 30 rows ordered by timestamp.desc
2. Track highest seen timestamp
3. Every 5 s: fetch rows where timestamp > latest_seen (using ?timestamp=gt.{value})
4. Display new rows in rich-formatted panels

Display features:
- Green (🟢 BUY) / Red (🔴 SELL) colored panels
- Title: action + token symbol + formatted token amount
- Table layout: Time, Wallet (short), DEX, SOL Δ, TX link, Image URL (if present)
- Numbers formatted with commas (e.g. 1,234,567)
- Timestamp includes date (because trades span days)

Limitations / Known issues:
- Shows ALL new trades on Solana (not filtered to KOLs)
  → kolscan.io filters client-side using their own KOL wallet list
- No KOL names / Twitter handles — not present in public table
- No full SOL trade value (only sol_change ≈ fee/net)
- Polling is ~5 s delayed vs true realtime

## 4. Possible Future Improvements

High priority:
- Fetch KOL wallet list from https://kolscan.io/leaderboard (HTML or API if exists)
  → filter displayed trades to only wallets in that list
  → add KOL name / Twitter handle to display
- Add Telegram / Discord webhook alerts for filtered KOL trades
- Configurable polling interval / batch size
- Persist seen timestamps to disk (so restart doesn't replay old trades)

Medium priority:
- Try authenticated Supabase client with service_role key (if user provides one)
  → might re-enable true WebSocket pushes
- Add sound / desktop notification on new KOL trade
- Export trades to CSV / SQLite for later analysis

Low priority:
- Reverse-engineer kolscan frontend JS to see how they map wallet → KOL name
- Add token logo rendering in terminal (via sixel/kitty protocol if supported)

## 5. Quick Start Commands

```bash
# Activate venv
source .venv/bin/activate

# Run
python3 main.py

# To stop: Ctrl+C