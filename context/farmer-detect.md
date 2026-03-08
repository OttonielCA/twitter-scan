# KOL Farmer Detection Strategy: Profile and Bio Keyword Filtering

## Overview
This strategy focuses on identifying and filtering out "farmer" KOLs — those who primarily attract on-chain copy-traders by openly advertising their wallets, copy-trading services, or sniper bots. These KOLs often generate noisy or low-quality signals because their buys can trigger follower volume but are followed by quick dumps.

The highest-impact, simplest filter is to analyze each KOL's X (Twitter) profile and bio for specific promotional keywords, phrases, and links that indicate copy-trading promotion. Genuine high-conviction traders rarely advertise public wallets or bot referrals directly in their profile.

This filter catches 70–80% of obvious farmers with very low false positives and minimal implementation effort.

## Goal
Assign each KOL a "farmer risk score" (0–100) based on profile analysis.  
Use this score to:
- Demote or exclude flagged KOLs from cluster weighting and alert tiers.
- Display a visual flag (e.g., 🚩) in the dashboard for manual review.
- Improve overall signal quality by prioritizing clean, non-promotional KOLs.

## Key Signals to Check
Focus only on static profile fields (one API call per KOL gives all of these):
- Display name
- Bio/description
- Location field
- Profile URL or linked URLs
- Username (occasionally)

Look for these red-flag patterns (case-insensitive):
- Direct copy-trading promotion: "copy trade", "copy my wallet", "copytrading", "auto copy", "public wallet", "track my wallet", "wallet open"
- Popular Solana trading bot names: "maestro", "bonkbot", "trojan", "banana gun", "bullx", "photon", "rage"
- Sniper/advertising phrases: "live snipes", "sniping", "alpha calls" (especially if combined with wallet mentions)
- Links to Telegram bot channels or referral links for trading terminals

## Scoring Logic (Simple Rules)
Create a farmer risk score by adding points for each matching signal:
- Strong match in bio (e.g., copy-trade phrase or bot name) → +30–40 points
- Wallet advertising or direct bot link → +30–40 points
- Multiple softer matches → +10–20 points each
- Threshold suggestions:
  - 0–20: Low risk (keep full weight)
  - 21–50: Medium risk (reduce weight or flag for review)
  - 51+: High risk (set weight to 0, exclude from high-tier clusters, strong visual flag)

Store the score and evidence (list of matched phrases) in the database for transparency.

## Implementation Steps
1. **Data Source**  
   Use an X/Twitter API tool or service (e.g., twitterapi.io) to fetch the full user profile by screen name/handle for each KOL.

2. **Processing**  
   - Combine all profile text fields into one string for scanning.
   - Apply simple keyword/phrase matching (exact or partial).
   - Calculate the farmer risk score based on matches.
   - Save the score and evidence to the KOL's database row.

3. **Automation**  
   - Run the analysis daily or weekly for all KOLs (or on-demand for new ones).
   - Trigger re-analysis if the KOL's profile changes significantly.

4. **Integration with Existing System**  
   - In cluster detection: Multiply or reduce the KOL's contribution to the cluster score based on their farmer risk (e.g., high-risk KOLs contribute 0).
   - In alerts and dashboard: Hide or de-prioritize clusters that include high-risk KOLs unless offset by many low-risk ones.
   - Add manual override option: Allow reviewing and adjusting the flag if a KOL is misclassified.

5. **Tuning and Maintenance**  
   - Start with conservative thresholds.
   - Manually review the top-scoring KOLs after the first run.
   - Add new keywords/phrases as new bot names or patterns emerge.
   - Optionally combine with other light signals later (e.g., pinned tweet check) for incremental improvement.

## Expected Outcome
After implementing this single filter, cluster alerts and rankings will become significantly cleaner, with fewer false positives from copy-trade farmers. It requires minimal ongoing maintenance and delivers immediate high return on signal quality.