# taksal47-autopost
Posts due Reels from `schedule.json` to Instagram (@taksal47official) via the official Graph API. Runs on GitHub Actions every 10 minutes.
Add a video: put the file in `videos/`, add an entry to `schedule.json` (`when` in IST, e.g. `2026-12-09T18:30:00+05:30`).
Secrets needed (Settings > Secrets and variables > Actions): `IG_USER_ID`, `IG_ACCESS_TOKEN` (never commit these).
