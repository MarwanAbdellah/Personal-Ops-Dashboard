"""Personal ops dashboard: GitHub-style activity dots, deadlines and agent status.

Run:  .venv/bin/uvicorn app:app --host 0.0.0.0 --port 8787
Every request needs ?k=<token> (from $DASH_TOKEN or ./token).
Set DASH_DEMO=1 to serve generated sample data (used for the README screenshots).
"""
import csv, datetime as dt, glob, json, os, pathlib, random, re, subprocess, time
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse

HOME = pathlib.Path.home()
ROOT = pathlib.Path(__file__).resolve().parent
DATA = pathlib.Path(os.environ.get("DASH_DATA_DIR", HOME / "work"))
AGENT_HOME = pathlib.Path(os.environ.get("HERMES_HOME", HOME / ".hermes"))
# Every source file is relative to DASH_DATA_DIR and can be overridden.
APPS_CSV = DATA / os.environ.get("DASH_APPLICATIONS", "job-tracker/tracker.csv")
HABITS = DATA / os.environ.get("DASH_HABITS", "habits.jsonl")
DEADLINES_CSV = DATA / os.environ.get("DASH_DEADLINES", "deadlines.csv")
OPPS_MD = DATA / os.environ.get("DASH_OPPORTUNITIES", "opportunities/seen.md")
TITLE = os.environ.get("DASH_TITLE", "Ops HQ")
DEMO = os.environ.get("DASH_DEMO") == "1"
ALLOW = {ip.strip() for ip in os.environ.get("DASH_ALLOW_IPS", "").split(",") if ip.strip()}
TOKEN = os.environ.get("DASH_TOKEN") or ((ROOT / "token").read_text().strip() if (ROOT / "token").exists() else "")
app = FastAPI()
_cache = {}


def cached(key, ttl, fn):
    v = _cache.get(key)
    if v and time.time() - v[0] < ttl:
        return v[1]
    r = fn(); _cache[key] = (time.time(), r); return r


def check(req: Request):
    """With DASH_ALLOW_IPS set, only those devices get in (no key in any URL). Otherwise a ?k= key is required."""
    if ALLOW:
        if (req.client.host if req.client else "") not in ALLOW:
            raise HTTPException(403)
    elif not TOKEN or req.query_params.get("k") != TOKEN:
        raise HTTPException(403)


def parse_date(s):
    s = (s or "").strip()
    for f in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(s[:10], f).date()
        except ValueError:
            pass
    m = re.search(r"\d{4}-\d{2}-\d{2}", s)
    return dt.date.fromisoformat(m[0]) if m else None


def read_csv(p):
    try:
        with open(p, encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []


def applications():
    days, total = {}, 0
    for r in read_csv(APPS_CSV):
        st = r.get("status", "")
        if st.lower().startswith("applied"):
            d = parse_date(st) or parse_date(r.get("date"))
            if d:
                days[d.isoformat()] = days.get(d.isoformat(), 0) + 1; total += 1
    return days, total


def github():
    q = '{viewer{contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}'
    try:
        out = subprocess.run(["gh", "api", "graphql", "-f", f"query={q}"], capture_output=True, text=True, timeout=30).stdout
        weeks = json.loads(out)["data"]["viewer"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        return {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"] if d["contributionCount"]}
    except Exception:
        return {}


def habits():
    days = {}
    if HABITS.exists():
        for line in HABITS.read_text().splitlines():
            try:
                j = json.loads(line)
                if str(j.get("problem", "")).lower() in ("yes", "true", "1"):
                    days[j["date"]] = 1
            except Exception:
                pass
    return days


def deadlines():
    """deadlines.csv needs `deadline` and a title column (`title`, or `university` + `program`)."""
    today = dt.date.today(); out = []
    for r in read_csv(DEADLINES_CSV):
        d = parse_date(r.get("deadline"))
        if d and d >= today and "closed" not in (r.get("deadline_status") or "").lower():
            what = r.get("title") or f"{r.get('university', '')[:40]}: {r.get('program', '')[:50]}"
            out.append({"date": d.isoformat(), "what": what, "kind": r.get("kind") or "application"})
    if OPPS_MD.exists():
        for line in OPPS_MD.read_text().splitlines():
            parts = [x.strip() for x in line.strip("` ").split("|")]
            if len(parts) >= 5 and parts[4].lower() == "open":
                d = parse_date(parts[2])
                if d and d >= today:
                    out.append({"date": d.isoformat(), "what": parts[1], "kind": "opportunity"})
    seen, res = set(), []
    for x in sorted(out, key=lambda x: x["date"]):
        if (x["date"], x["what"]) not in seen:
            seen.add((x["date"], x["what"])); x["days"] = (parse_date(x["date"]) - today).days; res.append(x)
    return res[:12]


def usage():
    """Claude plan usage via usage_probe.py, run with Hermes Agent's Python (set DASH_USAGE_PYTHON to override)."""
    cands = [os.environ.get("DASH_USAGE_PYTHON", "")] + sorted(glob.glob(str(AGENT_HOME / "installs/*/environments/*/venv/bin/python")),
                                                             key=os.path.getmtime, reverse=True)
    for py in filter(None, cands):
        try:
            out = subprocess.run([py, str(ROOT / "usage_probe.py")], capture_output=True, text=True, timeout=40).stdout
            d = json.loads(out.strip().splitlines()[-1])
            if "error" not in d:
                return d
        except Exception:
            continue
    return {}


def agents():
    up = subprocess.run(["pgrep", "-f", "gateway run"], capture_output=True).returncode == 0
    jobs = []
    for f in [AGENT_HOME / "cron/jobs.json"] + [pathlib.Path(p) for p in glob.glob(str(AGENT_HOME / "profiles/*/cron/jobs.json"))]:
        try:
            d = json.loads(f.read_text()); prof = f.parent.parent.name if "profiles" in str(f) else "main"
            for j in d.get("jobs", d) if isinstance(d, dict) else d:
                if j.get("enabled", True):
                    jobs.append({"bot": prof, "name": j.get("name"), "next": (j.get("next_run_at") or "")[:16].replace("T", " "),
                                 "last": j.get("last_status") or ""})
        except Exception:
            pass
    return {"gateway": "running" if up else "DOWN", "jobs": sorted(jobs, key=lambda j: j["next"] or "z")}


def demo():
    """Deterministic sample data for screenshots and trying the UI without any trackers."""
    rnd, today = random.Random(7), dt.date.today()
    def series(p, hi, n=365):
        return {(today - dt.timedelta(days=i)).isoformat(): rnd.randint(1, hi) for i in range(n) if rnd.random() < p}
    apps, gh, prob = series(.35, 4, 120), series(.55, 9), series(.6, 1, 90)
    for i in range(6):
        prob[(today - dt.timedelta(days=i)).isoformat()] = 1
    dl = [("Data Science MSc (Example University)", 4, "application"), ("AI Engineer, Acme Robotics", 6, "application"),
          ("National AI Hackathon: proposal", 9, "opportunity"), ("Open-source mentorship program", 17, "opportunity"),
          ("ML Fellowship, Example Institute", 26, "application"), ("Kaggle: document OCR challenge", 41, "opportunity")]
    nxt = lambda h: (dt.datetime.now() + dt.timedelta(hours=h)).strftime("%Y-%m-%d %H:%M")
    jobs = [("Daily job scan", "jobs", 2, "ok"), ("Opportunities scan", "opportunities", 20, "ok"),
            ("Deadline reminder (no LLM)", "opportunities", 15, "ok"), ("Weekly scholarship scan", "scholarships", 60, "ok"),
            ("Drive sync (no LLM)", "main", 1, "ok"), ("Evening check-in", "main", 7, "ok")]
    soon = lambda h: (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=h)).isoformat()
    return {"applications": apps, "applied_total": sum(apps.values()), "github": gh, "problems": prob,
            "usage": {"session": {"used": 34.0, "resets_at": soon(2.3)}, "week": {"used": 58.0, "resets_at": soon(61)}},
            "deadlines": [{"date": (today + dt.timedelta(days=d)).isoformat(), "what": w, "kind": k, "days": d} for w, d, k in dl],
            "agents": {"gateway": "running", "jobs": sorted([{"bot": b, "name": n, "next": nxt(h), "last": s} for n, b, h, s in jobs], key=lambda j: j["next"])},
            "updated": dt.datetime.now().strftime("%d %b %H:%M")}


def data():
    if DEMO:
        return demo()
    apps, total = applications()
    return {"applications": apps, "applied_total": total, "github": cached("gh", 1800, github), "problems": habits(),
            "usage": cached("usage", 300, usage),
            "deadlines": deadlines(), "agents": agents(), "updated": dt.datetime.now().strftime("%d %b %H:%M")}


@app.get("/api/data")
def api(req: Request):
    check(req); return JSONResponse(data())


@app.get("/widget.js")
def widget(req: Request):
    check(req)
    base = f"http://{req.url.hostname}:{req.url.port}"
    return PlainTextResponse((ROOT / "widget.js").read_text().replace("__URL__", f"{base}/api/data" + ("" if ALLOW else f"?k={TOKEN}")).replace("__TITLE__", TITLE))


@app.get("/", response_class=HTMLResponse)
def page(req: Request):
    check(req)
    return (ROOT / "index.html").read_text().replace("__K__", "" if ALLOW else TOKEN).replace("__TITLE__", TITLE)
