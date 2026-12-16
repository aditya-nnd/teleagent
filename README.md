# Teleagent — integrated release

Telegram course agent using Telethon, external AI APIs, PostgreSQL on Render, and SQLite plus an isolated tool runner locally.

## Upgrade existing Render deployment

Copy all source files in this archive into your existing repository (retain your `.git`, local `.env` and `data/`). Do not commit credentials or Telegram sessions. Check `git status` before committing and pushing. Existing Render environment variables and Supabase records can be retained; the navigation table is created at startup. Use Dockerfile path `./Dockerfile.render`, build context `.`, health path `/health`.

Set these Render environment variables:

```
AUTO_REPLY=true
CHECK_GAMES=true
GAMES_INTERVAL_SECONDS=300
OPEN_GAME_BUTTONS=true
GAME_OPEN_COOLDOWN_SECONDS=900
MAX_ATTEMPTS=2
GROUP_AUTO_REPLY=false
```

Keep your existing `TG_API_ID`, `TG_API_HASH`, `TG_SESSION`, `DATABASE_URL`, `AI_API_KEY`, `AI_BASE_URL` and `AI_MODEL`. Never publish their values. Optional fallback provider settings are in `.env.example`. Only one running agent should use the Telegram session. The example configuration defaults to dry run (`AUTO_REPLY=false`); enable automatic submissions only after testing.

## Behaviour

- Direct command-bearing tasks from the approved course bot are processed without waiting for polling.
- Every five minutes in automatic mode the agent requests `/games`. A matching inline callback for an eligible, unattempted game can be opened automatically. Already attempted, completed, graded and closed games are skipped. Only one callback is opened per listing; the default per-game cooldown is 15 minutes.
- Incoming new and edited messages are handled. Ordinary messages and group chat are not answered. Recognized `/answer` and `/test_agent` submissions are formatted automatically.
- Task state and navigation timestamps persist in Supabase (or local SQLite). Recovery scans the latest 50 messages and only retries recoverable tasks with recognized deadlines. Ambiguous sends are not automatically repeated. Feedback retries require correlated replies and a recognized deadline.
- Both GET and HEAD on `/health` report readiness (200 or 503). Free hosting and external monitoring do not guarantee uninterrupted uptime.

## Local use

Copy `.env.example` to `.env`, fill in credentials, and run `docker compose build`. Authenticate with `docker compose run --rm agent python main.py login`, then start with `docker compose up -d`. Export a session for Render using `docker compose run --rm agent python main.py export-session`; treat the output as an account credential. Stop local containers before using the session on Render.

## Verification

Run `python -m unittest discover` and `python -m compileall -q .`. The integrated release passed all 17 existing tests in the build environment. These tests cover protocol parsing, game eligibility, mocked AI calls and local runner basics; live Telegram callbacks, PostgreSQL, Docker deployment and AI API calls were not exercised.

After deployment, check `/health` with GET and HEAD, confirm `/games` polling, and send `/test_agent` to verify actual submissions. Check logs for `Games summary received`, `Opening game:` and task status. Monitor only your own deployment URL.

## Limitations

Cloud mode does not execute arbitrary generated Python or analyze attachments through the isolated runner; local Docker mode retains the runner. The cloud agent supports deterministic Git operations, public HTTPS fetch and AI reasoning. New command formats, non-callback buttons and unusual listing formats may require updates. The solver cannot guarantee correct answers. The group is read-only by design. Do not rely on free hosting for guaranteed availability or on this software for guaranteed marks.
