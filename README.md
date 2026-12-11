# 🛰️ Personal Ops Dashboard

[![Python](https://img.shields.io/badge/Python-3.14-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-API-009688.svg)](https://fastapi.tiangolo.com/)
[![Uvicorn](https://img.shields.io/badge/Uvicorn-ASGI-499848.svg)](https://www.uvicorn.org/)
[![systemd](https://img.shields.io/badge/systemd-user%20service-30D475.svg)](https://systemd.io/)
[![Tailscale](https://img.shields.io/badge/Tailscale-private%20network-242424.svg)](https://tailscale.com/)
[![Scriptable](https://img.shields.io/badge/Scriptable-iOS%20widget-2B5797.svg)](https://scriptable.app/)
[![GitHub GraphQL](https://img.shields.io/badge/GitHub-GraphQL%20API-181717.svg)](https://docs.github.com/en/graphql)
[![Vanilla JS](https://img.shields.io/badge/JS-no%20framework-F7DF1E.svg)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)

**Personal Ops Dashboard** is a small self-hosted dashboard for a set of AI agents that run a job and application search. It runs 24/7 on an old laptop turned Ubuntu server, next to several [Hermes Agent](https://hermes-agent.nousresearch.com) Telegram bots (jobs, scholarships, opportunities and a main assistant). The bots write CSV trackers and schedule files; this app reads them and shows, on one page, how many applications went out, GitHub commits, a daily problem-solving streak, upcoming deadlines, how much of the Claude plan is left this session and this week, and whether every agent and cron job is healthy. An iOS home-screen widget shows the same data as GitHub-style contribution dots.

- **Backend:** FastAPI reads the trackers on every request (no database) and caches the GitHub GraphQL call for 30 minutes
- **Web app:** one HTML file, no build step, added to the iPhone home screen as a web app
- **Widget:** a [Scriptable](https://scriptable.app/) script that draws a GitHub-style contribution grid

<p align="center">
  <img src="docs/desktop.png" alt="Desktop view with sample data: stat cards for applications, GitHub commits, streak and next deadline; a glowing activity line chart; a deadline list with colour-coded badges; a contribution grid of glowing dots with Applications, GitHub and Problems tabs; and a list of the bots' scheduled jobs" width="720">
</p>

---

## Tools and where each one fits

| Tool | Job here | Why this tool |
|---|---|---|
| FastAPI + Uvicorn | `/api/data` JSON, the page and the widget script | Small, typed and quick to serve one JSON route |
| CSV trackers | Source of truth for applications, outreach and scholarships | The bots already write them; nothing to sync or migrate |
| GitHub GraphQL (`gh api graphql`) | Daily contribution counts | One call returns the whole year's calendar |
| systemd user service | Keeps the app up and restarts it after a crash or reboot | No root needed, starts with the user session (linger on) |
| Tailscale | Reach it from a phone anywhere | Private network instead of exposing the server to the internet |
| Scriptable | iOS home-screen widget | Free, runs JavaScript, can draw custom images |

## What it shows

| Panel | Data source |
|---|---|
| Applications sent (count, weekly change, dots) | `job-tracker/tracker.csv`, rows whose `status` starts with `applied` |
| GitHub commits | GitHub contribution calendar for the logged-in `gh` user |
| Problems solved | `habits.jsonl` (`{"date", "problem"}` lines), written by a no-LLM evening check-in bot |
| Deadlines | `deadlines.csv` (`deadline`, `title`, `kind`) + `opportunities/seen.md` (only open, future ones) |
| Claude usage (session + week rings) | `usage_probe.py`, run with Hermes Agent's Python; reads the plan limits through the agent's own OAuth credential |
| Agents & schedules | Hermes cron `jobs.json` files for every profile + gateway process status |

## Repository map

```text
Personal-Ops-Dashboard/
├── app.py                  FastAPI app: reads trackers, builds /api/data, serves the page and widget
├── index.html              the dashboard (glass cards, SVG chart, contribution grid)
├── usage_probe.py          prints Claude plan usage as JSON (runs inside Hermes Agent's environment)
├── widget.js               Scriptable widget template (__URL__ is filled in by /widget.js)
├── deploy/
│   └── ops-dashboard.service systemd user unit
├── docs/                   screenshots used in this README
├── requirements.txt
└── .gitignore
```

## Requirements

- Linux with Python 3.11+ and `gh` logged in (for the GitHub panel)
- The tracker files described above (missing ones just show as empty)
- Optional: Tailscale on the server and the phone, and Scriptable on iOS

## Run it

### 1. Install

```bash
git clone https://github.com/<you>/Personal-Ops-Dashboard ~/dash
cd ~/dash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
python3 -c "import secrets; print(secrets.token_urlsafe(12))" > token && chmod 600 token
```

Data paths default to `~/work` and `~/.hermes`. Override them with `DASH_DATA_DIR` and `HERMES_HOME`, and each file with `DASH_APPLICATIONS`, `DASH_HABITS`, `DASH_DEADLINES` or `DASH_OPPORTUNITIES`. `DASH_TITLE` sets the name in the header. `DASH_ALLOW_IPS` (comma-separated) limits access to specific devices, such as your phone's Tailscale address, so no key is needed in any URL; without it, every request needs `?k=<token>`.

**Try it without any data:** `DASH_DEMO=1 DASH_TOKEN=demo .venv/bin/uvicorn app:app --port 8787`, then open `http://localhost:8787/?k=demo`. The screenshots in this README come from this demo mode.

### 2. Run as a service

```bash
mkdir -p ~/.config/systemd/user
cp deploy/ops-dashboard.service ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now ops-dashboard
```

Open `http://<server>:8787/?k=<token>`.

### 3. Phone

- **Web app:** open the link in Safari → Share → **Add to Home Screen**
- **Widget:** open `http://<server>:8787/widget.js?k=<token>`, save it into Scriptable, then add a Scriptable widget and pick the script. The widget **Parameter** picks the view: `apps`, `github`, `problems`, `deadlines`, `tokens`, or empty for everything combined. Stack several medium widgets and swipe between them.

<p align="center">
  <img src="docs/mobile.png" alt="Phone view of the dashboard with sample data" width="300">
</p>

## Design notes

- **No database.** The agents already keep CSV and JSON files, so the API reads them on each request. There is nothing to migrate and nothing that can drift out of sync.
- **One HTML file.** The page is plain HTML, CSS and JavaScript with an inline SVG chart, so there is no build step and no front-end dependencies.
- **Widget drawn as an image.** iOS widgets can't use CSS, so the Scriptable widget draws the contribution grid with `DrawContext` and sizes it to fill the small, medium or large widget.
- **Rings show what's left.** The Claude usage rings fill with the remaining share of the session and weekly limits, so a full ring means plenty left; the colour turns amber under 50% and red under 20%.
- **Streaks forgive today.** A streak only breaks once a whole day passes with nothing, so the morning view doesn't show 0.
- **Light on resources.** The GitHub call is cached for 30 minutes and the page refreshes every 5, so it runs comfortably on low-end hardware.
