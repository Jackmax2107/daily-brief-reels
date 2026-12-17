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

## Editorial focus (from 17 Dec 2026)
Stories are chosen for civil-services-exam relevance (polity & governance, economy, international
relations, environment, science & tech, schemes, reports & indices, important judgments), each with
one line of background context. The exam is never named in the reel, caption text or comments —
only in hashtags.

## Animated icons
Each story shows an animated topic icon (scripts/icons.py). Set "icon" per story to one of:
trade, economy, polity, court, defence, environment, science, space, health, disaster, diplomacy,
security, election, energy, infrastructure — otherwise it is picked from the tag.

## Animated map (replaces the icons, 17 Dec 2026)
Each story shows a glowing dot-matrix map panel (scripts/mapviz.py): the camera zooms from the whole world
to the story's location, highlighted countries glow, neon arcs fly between places and pins pulse with labels.
Per story add a "map" object, e.g.
  {"highlight": ["India", "EU"], "pins": [[77.21, 28.61, "New Delhi"], [4.35, 50.85, "Brussels"]],
   "arcs": [[[77.21, 28.61], [4.35, 50.85]]], "zoom": "region"}
highlight = Natural Earth country names ("EU" = 27 members; USA/UK aliases work); pins = [lon, lat, label];
arcs = [[lon, lat], [lon, lat]]; zoom = world | region | country | city; optional focus = [lon, lat].

## Explainer format ("X क्या है?") — current daily format
`python3 scripts/explainer.py /tmp/ex explainers/YYYY-MM-DD.json` (add `stills` as 3rd arg to only render check frames).
Config example: `explainers/example-india-eu-fta.json`. Fields: hook{word, full, spoken}, title, title_spoken,
steps[{head, sub, color blue|green|orange|pink, spoken}] (3–6 steps; keep `sub` to one line, ~55 chars),
why{title, points[3], spoken}, quiz{q, options[4], answer (index), spoken}, outro{line, spoken}, series, date_label, output.
Voice: Piper "pratham" Hindi male, happy & enthusiastic, pause after every sentence. Write `spoken` in Devanagari Hinglish,
English terms spelled out phonetically (एफ़ टी ए), short excited sentences ending in । ! or ?.
Weekly recap (Sundays): same builder, series "WEEKLY RECAP | DD–DD MON", one step per top story of the week.

### Previous-answer card + voice
- Optional `prev_answer` {q, answer (e.g. "B)  G20, Miami"), note (one short line, optional), spoken} → a "पिछले सवाल का जवाब" card right after the hook.
  It answers the quiz of the reel posted just before this one (news reel → previous evening's explainer; explainer → same day's news reel).
- Voice: Gemini TTS "Puck", native Hindi accent, ONE request per reel (free tier = 10 requests/day/model), automatic fallback to other
  Gemini TTS models, then to Piper "pratham". Key from $GEMINI_API_KEY or ~/.gemini_key (never commit it). Force Piper with "voice": "pratham".
