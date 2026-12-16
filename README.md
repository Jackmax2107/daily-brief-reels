# daily-brief-reels

The Daily Brief — a ~40 s vertical news reel (India + World) for Instagram @thedailybrief.ayush.

## Daily workflow
1. Research 6 stories (exactly 3 India + 3 World), each with a 1–2 sentence detail and an optional "stat" {value, label} key number and write `stories/YYYY-MM-DD.json` (see `stories/2026-12-16.json`).
2. `sh scripts/setup.sh` (fresh machine only).
3. `python3 scripts/build.py /tmp/build stories/YYYY-MM-DD.json` → writes `reels/YYYY-MM-DD.mp4`.
4. Commit + push. Public link for Instagram:
   `https://raw.githubusercontent.com/Jackmax2107/daily-brief-reels/main/reels/YYYY-MM-DD.mp4`
5. Owner reviews; posting happens only after approval (19:30 IST).

## Format (algorithm-tuned)
Branded intro (~3 s) → top story as hook with TOP STORY tag → 5 more stories with word-by-word captions
and a progress bar → "Send this to someone who missed the news" + Follow card → "See you tomorrow" end card.
AI voice (Kokoro, af_heart) + original generated music. 1080×1920, 30 fps.

## Caption
Keyword-rich first line, numbered story list, share/follow line, max 5 hashtags:
`#IndiaNews #WorldNews #DailyNews` + 2 tags for the day's biggest stories.
