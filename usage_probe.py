"""Print Claude subscription usage as JSON for the dashboard: {"session": {...}, "week": {...}}.

Uses Hermes Agent's own credential pool and usage client, so run it with Hermes's Python.
Picks the OAuth credential explicitly (an API-key credential can't read plan limits).
"""
import json, os, sys

sys.path.insert(0, os.path.expanduser(os.environ.get("HERMES_AGENT_DIR", "~/.hermes/hermes-agent")))
from agent.credential_pool import load_pool  # noqa: E402
from agent.account_usage import _fetch_anthropic_account_usage  # noqa: E402

out = {}
try:
    oauth = [e for e in load_pool("anthropic").entries() if getattr(e, "auth_type", "") == "oauth"]
    tok = getattr(oauth[0], "access_token", None) or getattr(oauth[0], "api_key", None)
    snap = _fetch_anthropic_account_usage(api_key=tok)
    for w in snap.windows if snap else []:
        key = "session" if "session" in w.label.lower() else "week" if "week" in w.label.lower() else None
        if key:
            out[key] = {"used": w.used_percent, "resets_at": w.reset_at.isoformat() if w.reset_at else None}
except Exception as e:  # dashboard shows "unavailable"
    out = {"error": type(e).__name__}
print(json.dumps(out))
