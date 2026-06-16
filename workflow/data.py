"""Load the synthetic dataset into plain dicts and assemble per-account context.

Read-only. Missing files/rows are tolerated (logged by callers), never fatal.
"""
from __future__ import annotations
import csv
import os
from datetime import date
from .config import DATA_DIR


def _read(name):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_all():
    """Return the full dataset keyed by file stem."""
    return {
        "accounts": _read("accounts.csv"),
        "usage": _read("usage_events.csv"),
        "tickets": _read("support_tickets.csv"),
        "calls": _read("call_notes.csv"),
        "checkins": _read("scheduled_checkins.csv"),
        "outputs": _read("junior_outputs.csv"),
        "standards": _read("quality_standards.csv"),
    }


def index_by(rows, key):
    out = {}
    for r in rows:
        out.setdefault(r[key], []).append(r)
    return out


def days_until(date_str, as_of="2026-05-04"):
    """Whole days from as_of to date_str (negative if past). Tolerant of junk."""
    try:
        a = date.fromisoformat(as_of)
        b = date.fromisoformat(date_str)
        return (b - a).days
    except Exception:
        return None


def extend_usage_history(series, weeks=26):
    """Production-representative 90-day weekly history.

    The synthetic dataset ships 3 weekly snapshots (it is intentionally small).
    Production context for one account carries ~a quarter of weekly usage. We
    deterministically extrapolate the observed trend backwards so token sizing
    reflects a real account-360 prompt. Clearly synthetic; logic still runs on
    the real rows.
    """
    if len(series) < 2:
        return series
    first, last = series[0], series[-1]
    a0, a1 = int(first["active_users"]), int(last["active_users"])
    k0, k1 = int(first["key_feature_users"]), int(last["key_feature_users"])
    step_a = (a1 - a0) / max(1, len(series) - 1)
    step_k = (k1 - k0) / max(1, len(series) - 1)
    out = []
    for w in range(weeks):
        out.append({
            "event_date": f"week_-{weeks - w}",
            "active_users": str(round(a0 + step_a * (w - (weeks - len(series))))),
            "key_feature_users": str(round(k0 + step_k * (w - (weeks - len(series))))),
            "login_frequency": last["login_frequency"],
            "usage_trend": last["usage_trend"],
            "notable_change": last["notable_change"],
        })
    return out


def account_context(account, data, as_of="2026-05-04", production=True):
    """Assemble the memory/retrieval context block for one account.

    This is the 'Memory / context retrieval' stage's product: everything the
    reasoning stages need about an account, in one compact structure. With
    production=True the usage history is extended to ~90 days for realistic
    token sizing (see extend_usage_history).
    """
    aid = account["account_id"]
    usage = [u for u in data["usage"] if u["account_id"] == aid]
    usage.sort(key=lambda u: u["event_date"])
    tickets = [t for t in data["tickets"] if t["account_id"] == aid]
    calls = [c for c in data["calls"] if c["account_id"] == aid]
    checkins = [c for c in data["checkins"] if c["account_id"] == aid]
    usage_for_prompt = extend_usage_history(usage) if production else usage

    health = int(account["current_health_score"])
    prev = int(account["previous_health_score"])
    return {
        "usage_for_prompt": usage_for_prompt,
        "account_id": aid,
        "account_name": account["account_name"],
        "segment": account["segment"],
        "contract_value": int(account["contract_value"]),
        "csm_owner": account["csm_owner"],
        "renewal_date": account["renewal_date"],
        "days_to_renewal": days_until(account["renewal_date"], as_of),
        "health_score": health,
        "previous_health_score": prev,
        "health_delta": health - prev,
        "usage_trend": account["product_usage_trend"],
        "nps_score": int(account["nps_score"]),
        "expansion_signal": account["expansion_signal"],
        "ticket_count_30d": int(account["support_ticket_count_30d"]),
        "notes": account["notes"],
        "usage_series": usage,
        "open_tickets": tickets,
        "recent_calls": calls,
        "scheduled_checkins": checkins,
    }


def usage_drop_pct(ctx):
    """Active-user change across the usage series, as a signed percent."""
    s = ctx.get("usage_series") or []
    if len(s) < 2:
        return 0.0
    first = int(s[0]["active_users"])
    last = int(s[-1]["active_users"])
    if first == 0:
        return 0.0
    return round((last - first) / first * 100, 1)
