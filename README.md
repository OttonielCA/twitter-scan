# 🕵️ Twitter Scan — KOL Tracker & Trade Monitor

A full-stack toolkit for tracking **Key Opinion Leaders (KOLs)** on Solana, scraping leaderboard data from [kolscan.io](https://kolscan.io), monitoring real-time trades, detecting farmer/bot accounts via Twitter analysis, and managing everything through a sleek Next.js dashboard.

---

## 📁 Project Structure

```
twitter-scan/
├── DASHBOARD/            # Next.js admin dashboard (CRUD, realtime trades, leaderboards)
├── SCRIPTS/              # Core scraping & monitoring scripts
│   ├── leaderboard_scraper.py    # Scrapes kolscan.io leaderboard (daily/weekly/monthly)
│   └── monitor_trades.py         # Polls real-time trades & saves KOL trades to your DB
├── python-scripts/       # Analysis & utility scripts
│   ├── farmer_scanner.py         # Detects farmer/bot KOLs via Twitter bio keyword analysis
│   └── terminal_trades_output.py # Pretty-prints live trades in terminal (read-only viewer)
├── link twitter/         # Twitter profile linking
│   └── link_twitter_profiles_fuzzy.py  # Fuzzy-matches KOL display names to Twitter handles
├── context/              # Reference docs & keyword dictionaries
├── .env                  # Environment variables (not committed)
└── .gitignore
```

---

## 🚀 Features

### 📊 Leaderboard Scraper (`SCRIPTS/leaderboard_scraper.py`)
- Scrapes **daily, weekly, and monthly** leaderboards from kolscan.io using Playwright
- Anti-detection measures (randomized user agents, viewports, delays)
- Upserts KOL profiles and inserts ranked entries into Supabase
- Runs headless — designed for manual or cron-based daily runs

### 🔴 Trade Monitor (`SCRIPTS/monitor_trades.py`)
- Polls a **public Supabase source** for real-time Solana transactions
- Filters trades to only **monitored KOL wallets** (from your `kol_profiles` table)
- Saves matched trades to your private Supabase `trades` table
- Rich terminal output with color-coded buy/sell indicators

### 🌾 Farmer Scanner (`python-scripts/farmer_scanner.py`)
- Fetches Twitter profile data for each KOL using the configured profile API
- Scores profiles against a **3-tier keyword dictionary** (strong, bot, soft)
- Flags suspicious accounts (copy-trade promoters, signal sellers, bot operators)
- Updates `farmer_risk_score` and `farmer_evidence` in the database

### 🔗 Twitter Profile Linker (`link twitter/link_twitter_profiles_fuzzy.py`)
- Reads a list of Twitter/X profile URLs
- Uses **fuzzy string matching** (SequenceMatcher) to link Twitter handles to KOL wallet profiles
- Updates `twitter_handle`, `twitter_link`, and `twitter_id` in Supabase

### 🖥️ Dashboard (`DASHBOARD/`)
- **Next.js 16** app with Supabase Auth (login-protected)
- Full CRUD for all tables: `kol_profiles`, `leaderboard_daily/weekly/monthly`, `trades`
- **Real-time trade updates** via Supabase Realtime subscriptions
- Built with shadcn/ui, TanStack Table, React Hook Form, and Zod validation

### 📺 Terminal Trade Viewer (`python-scripts/terminal_trades_output.py`)
- Read-only terminal viewer that pretty-prints live trades from the public source
- Uses Rich for formatted panels with buy/sell indicators and Solscan TX links

---

## ⚙️ Prerequisites

- **Python 3.10+**
- **Node.js 18+** (for the Dashboard)
- **Supabase** project with the required tables (see [Database Setup](#database-setup))
- For farmer scanning and fuzzy profile linking, set `SCAN_BLIPBIRD_KEY` in the project `.env` to opt into paid profile reads. It works without a legacy key. Remove it to select the original TwitterAPI.io client, whose service has shut down.

---

## 🛠️ Setup

### 1. Clone the Repository

```bash
git clone https://github.com/OttonielCA/twitter-scan.git
cd twitter-scan
```

### 2. Environment Variables

Copy the example env files and fill in your credentials:

```bash
# Root-level env (used by all Python scripts)
cp .env.example .env

# Dashboard env
cp DASHBOARD/.env.local.example DASHBOARD/.env.local
```

### 3. Python Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install playwright supabase requests rich python-dotenv
playwright install chromium
```

### 4. Dashboard Setup

```bash
cd DASHBOARD
npm install
npm run dev
```

The dashboard will be available at `http://localhost:3000`.

---

## 🗄️ Database Setup

Run the following SQL in your **Supabase SQL Editor** to create the required tables:

```sql
-- KOL Profiles
CREATE TABLE IF NOT EXISTS kol_profiles (
    wallet TEXT PRIMARY KEY,
    display_name TEXT,
    twitter_handle TEXT,
    twitter_link TEXT,
    twitter_id TEXT,
    farmer_risk_score INTEGER,
    farmer_evidence JSONB,
    farmer_scanned_at TIMESTAMPTZ,
    extra_metadata JSONB
);

-- Daily Leaderboard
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

-- Weekly Leaderboard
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

-- Monthly Leaderboard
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

-- Trades
CREATE TABLE IF NOT EXISTS trades (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMPTZ,
    wallet_address TEXT,
    spl_direction TEXT,
    dex TEXT,
    sol_change FLOAT,
    signature TEXT UNIQUE,
    out_token_symbol TEXT,
    out_token_address TEXT,
    out_amount FLOAT,
    out_token_image TEXT,
    in_token_symbol TEXT,
    in_token_address TEXT,
    in_amount FLOAT,
    in_token_image TEXT
);
CREATE INDEX idx_trades_wallet ON trades(wallet_address);
CREATE INDEX idx_trades_timestamp ON trades(timestamp);
```

---

## 🏃 Usage

### Scrape Leaderboard (daily/weekly/monthly)
```bash
source .venv/bin/activate
python SCRIPTS/leaderboard_scraper.py
```

### Monitor KOL Trades (continuous)
```bash
source .venv/bin/activate
python SCRIPTS/monitor_trades.py
```

### Scan KOLs for Farmer Risk
```bash
source .venv/bin/activate
python python-scripts/farmer_scanner.py
```

### Link Twitter Profiles
```bash
source .venv/bin/activate
python "link twitter/link_twitter_profiles_fuzzy.py"
```

### View Live Trades (terminal, read-only)
```bash
source .venv/bin/activate
python python-scripts/terminal_trades_output.py
```

### Run Dashboard
```bash
cd DASHBOARD
npm run dev
```

---

## 📝 Environment Variables Reference

### Root `.env`

| Variable | Description |
|---|---|
| `SUPABASE_URL` | Your Supabase project URL (destination DB) |
| `SUPABASE_SERVICE_KEY` | Supabase service role key (full write access) |
| `SOURCE_SUPABASE_URL` | Public source Supabase URL (read-only trade data) |
| `SOURCE_SUPABASE_ANON_KEY` | Public anon key for the source Supabase |
| `SCAN_BLIPBIRD_KEY` | Optional Blipbird key for both profile lookups. Takes precedence over the legacy `TWITTER_API_KEY`. |

### `DASHBOARD/.env.local`

| Variable | Description |
|---|---|
| `NEXT_PUBLIC_SUPABASE_URL` | Same as `SUPABASE_URL` above |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Supabase anon/publishable key (client-side) |
| `SUPABASE_SECRET_KEY` | Same as `SUPABASE_SERVICE_KEY` (server-side) |

---

## 📄 License

This project is private and proprietary.
