# Daily Tech · Science · AI News Report

Automated daily briefing: ~20 ranked items across AI, Robotics, Basic Science,
Physics, Biology, Chemistry, Medicine, Aerospace, Psychology, Sociology and
Information Engineering. Each day the workflow:

1. Pulls ~28 RSS feeds (Nature, Science, Quanta, IEEE Spectrum, MIT Tech Review, NASA, STAT, arXiv, …)
2. Scores every item: **source quality prior × keyword importance × freshness decay** (half-weight at 18h)
3. Deduplicates, caps any category at 6 items, keeps the top 20
4. Commits `reports/YYYY-MM-DD.md` to this repo
5. Emails an HTML version to you at ~7:00 AM SGT

## Setup (one-time, ~5 minutes)

1. **Create the repo** — push these files to a new GitHub repository (private is fine).

2. **Create a Gmail App Password** (do this yourself; never paste it into a chat):
   - Google Account → Security → 2-Step Verification (must be ON)
   - Security → App passwords → create one named `news-bot`
   - Copy the 16-character password

3. **Add repository secrets** — Repo → Settings → Secrets and variables → Actions:
   - `MAIL_USERNAME` = your Gmail address (the sending account)
   - `MAIL_APP_PASSWORD` = the app password from step 2

4. **Test it** — Actions tab → "Daily News Report" → **Run workflow**.
   You should get the email within ~2 minutes and see a new file in `reports/`.

That's it. It then runs unattended every day, free, on GitHub's runners.

## Customizing

- **Item count**: `N_ITEMS` in `daily_news.py`
- **Feeds**: edit the `FEEDS` list (url, category, source name, weight)
- **Importance logic**: `IMPORTANCE_KEYWORDS` dict — regex → score bonus
- **Delivery time**: cron line in `.github/workflows/daily-report.yml`
  (remember it's UTC; SGT = UTC+8)
- **Category cap**: the `>= 6` in `collect()`

## Notes

- GitHub cron is best-effort and can drift 5–20 minutes; the schedule is set
  ~20 min early to compensate.
- GitHub disables schedules on repos with no activity for 60 days — the daily
  commit itself keeps it alive.
- If a feed goes dead the script logs a warning and continues; the report
  simply draws from the remaining feeds.
