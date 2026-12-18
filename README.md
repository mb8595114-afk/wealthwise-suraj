# `@WealthWise_Suraj` (`Wealth Wise`) Automation

Behavioral Finance & Money Psychology Shorts + Long-Form Documentary automation for **`@WealthWise_Suraj`** (`UCj-N9ruZT-znTWPp1c_q6SQ`).

## Strategy Designed for `@WealthWise_Suraj`
* **Why Behavioral Finance & Money Psychology:** Bridges your existing Psychology & Mindset Shorts audience (`Making sense of a world that doesn't add up`) with the `Wealth Wise` brand—without duplicating `@TheWealthLab-Suraj` (pure US personal finance math).
* **Fixes Previous 0-View Issues:** Clean non-truncated titles, accurate hashtags (`#wealthwise #moneypsychology #mindset #shorts`), custom `1280x720` thumbnails, and a Tue/Thu/Sat 1080p Long-form documentary track.
* **Audience Timing Optimizer (`audience_timing_optimizer.py`):** Starts on `global_mindset` (`14:00 UTC` & `18:00 UTC` Shorts; `16:30 UTC` Tue/Thu/Sat Longs) and automatically shifts to the highest-performing hour window once `>= 5` videos and `>= 25` views are observed.

## Connect GitHub & YouTube OAuth
> **GitHub ToS Note:** GitHub allows one free personal account per person—push this to a dedicated repository under your existing account (`slnsurajkrsuman-maker/wealthwise-suraj`) rather than creating another free personal GitHub account.

1. Push to a dedicated repository (e.g. `slnsurajkrsuman-maker/wealthwise-suraj`).
2. Run once locally with your Google Cloud `client_secret.json` (selecting **`Wealth Wise` / `@WealthWise_Suraj`** on the consent screen):
   ```powershell
   python upload_youtube.py --auth-only --reauth --client-secrets client_secret.json --sync-gh-repo slnsurajkrsuman-maker/wealthwise-suraj
   ```
3. Optional once OAuth is approved for public uploads:
   ```powershell
   gh variable set YT_PRIVACY --body "public" -R slnsurajkrsuman-maker/wealthwise-suraj
   ```
