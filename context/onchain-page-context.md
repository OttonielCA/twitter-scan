# Hot On-Chain Page Specification (Updated)

## Page Purpose
This is the main "alpha" page of the tool: a **fully real-time** view of **currently hot tokens** on Solana based on smart money cluster activity.

The page shows **only high-conviction signals**: tokens where multiple proven KOLs are quietly accumulating in a short time window. This filters out 90%+ of the noise (isolated buys, potential farms) and surfaces the cleanest early alpha.

Page route: `/hot` (or make it the default landing page `/` if preferred).

**Critical Requirement: Fully Automatic Real-Time Updates**
- The page must update **automatically in real time** with **no manual intervention** from the user.
- No polling, no refresh button needed for core updates.
- Use **Supabase Realtime** to subscribe to inserts on the `trades` table.
- Whenever a new buy is inserted:
  - Instantly re-run the hot-token query logic.
  - Update the list of hot tokens live (add new clusters, increment existing cluster sizes, remove tokens that fall out of the time window).
- The UI should feel alive: new hot tokens appear at the top, cluster counts increase in real time, old tokens automatically disappear when they no longer qualify.
- Filters can still have a manual "Apply" button if needed, but the core data flow must be push-based via Realtime.

## Core Strategy (Simple & High-Confidence)
A token is considered **"hot"** (a potential winner) if:
- **≥2 top-ranked KOLs** buy the same token
- Within a **short time window** (default: last 15–30 minutes, tunable via filter)
- Top-ranked = from the **latest weekly or monthly leaderboard** (use `leaderboard_weekly` or `leaderboard_monthly` for stability)

Only tokens that **currently meet the active filters** are displayed. Anything below the thresholds is hidden — we only show true potential winners.

## Ranking / Sorting of Hot Tokens
Tokens are strictly ranked from **most hot → least hot** (while still qualifying):
1. Primary: Cluster size descending (e.g., 5 KOLs > 3 KOLs > 2 KOLs)
2. Secondary: Recency of the latest buy in the cluster (newer = higher)
3. Tertiary: Combined strength of buyers (e.g., average rank or total PNL of the cluster)
4. Tokens that drop below the min cluster size or fall outside the time window are **automatically removed** from the list in real time.

## Data Flow & Query Logic
All data comes from Supabase.

### Real-Time Subscription (Client-Side)
```ts
useEffect(() => {
  const channel = supabase
    .channel('trades-changes')
    .on('postgres_changes', { event: 'INSERT', schema: 'public', table: 'trades', filter: 'is_buy=eq.true' }, 
      (payload) => {
        // On new buy → trigger full re-query and state update
        fetchHotTokens();  
      }
    )
    .subscribe();

  return () => supabase.removeChannel(channel);
}, [filters]);  // Re-subscribe if filters change
```

### Core Query Function (fetchHotTokens — called on mount and on every relevant insert)
1. Get latest leaderboard snapshot (weekly or monthly based on filter).
2. Get top KOL wallets (based on rank threshold filter).
3. Get **all recent buys** in the current time window from top wallets.
4. Group by `token_address` in JavaScript:
   - Count unique wallets → cluster_size
   - Only include if cluster_size ≥ minClusterSize
   - Collect KOL details, timestamps, txs, etc.
5. Sort by the ranking rules above.
6. Set state → UI re-renders instantly.

### Handling Time Window Expiration
- On every update (initial load + new inserts), the query naturally excludes buys older than the window.
- Tokens whose last buy ages out will automatically drop cluster count or disappear on the next update.

## UI Layout (Minimal & Clean — Use shadcn/ui)
- Top bar: Filters (with "Apply" button if changing them requires re-query)
  - Time window dropdown: 15 min, 30 min, 1 hour
  - Min cluster size: 2, 3, 4+
  - Rank threshold: Top 20, Top 50, Top 100
  - Leaderboard source: Weekly / Monthly toggle

- Main content (live-updating):
  - Empty state: "No active clusters right now — monitoring live 🚀"
  - Live indicator: Small "● Live" badge that pulses or changes when updating.
  - Grid of **cards** (responsive, sorted strictly by hotness):
    - Token symbol (big) / shortened address
    - **Cluster badge**: "🔥 4 top-50 KOLs" (green ≥3, orange =2) — updates live if count increases
    - Time: "Active since X min ago • Latest buy Y sec ago"
    - KOL list: Names/ranks (updates live as new KOLs join)
    - Stats: Avg rank, total PNL
    - Links: DexScreener, Solscan
  - Cards animate in/out smoothly when added/removed.

- No secondary/low-priority section — keep it clean: only potential winners.

## Technical Notes for Implementation
- Use React Server Component for initial load (fetchHotTokens server-side).
- Client-side state for real-time updates via Realtime subscription.
- Re-run fetchHotTokens on every relevant trade insert AND on filter changes.
- Optimize: Cache the topWallets list until a new leaderboard scrape appears (rare).
- Ensure smooth UI: Use keys on token_address for list stability.

This page will feel truly live — clusters form and grow in front of your eyes, with only the strongest potential winners shown and ranked perfectly.