"""End-to-end entry point.

    python -m workflow.run                # 5 runs, simulated mode (default)
    python -m workflow.run --runs 5       # choose run count
    python -m workflow.run --stage monitoring --account A008   # one stage, debug

Set ANTHROPIC_API_KEY to switch to LIVE measurement automatically.
"""
from __future__ import annotations
import argparse
import glob
import json
import os
import shutil
from . import data as datamod
from .config import OUTPUT_DIR, STAGES, GATE_MIN_JUDGE_PASS_RATE
from .data import account_context
from .stages import run_pipeline
from .report import aggregate, to_markdown
from . import prompts, simulate
from .llm import complete, TOKENIZER


def _save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)


def _summary(outputs, meter):
    s = meter.stage_totals()
    esc = sum(1 for r in outputs.get("escalation", []))
    routed = {}
    for r in outputs.get("inbound", []):
        routed[r["output"]["route"]] = routed.get(r["output"]["route"], 0) + 1
    return {
        "mode": meter.mode, "tokenizer": TOKENIZER,
        "stage_totals": s,
        "issue_routing": routed,
        "escalations_raised": esc,
        "checks": {k: {"pass": v["pass"], "fail": v["fail"]}
                   for k, v in meter.checks.items()},
        "run_cost_usd": round(sum(v["cost_usd"] for v in s.values()), 6),
    }


def run_one_stage(stage, account_id):
    data = datamod.load_all()
    acct = next((a for a in data["accounts"] if a["account_id"] == account_id), None)
    if not acct:
        print(f"unknown account {account_id}")
        return
    ctx = account_context(acct, data)
    builders = {
        "monitoring": lambda: (prompts.monitoring(ctx), simulate.monitoring(ctx)),
    }
    if stage not in builders:
        print(f"single-stage debug supports: {list(builders)}")
        return
    (sys, usr), sim = builders[stage]()
    text, res = complete(stage, STAGES[stage]["model"], sys, usr, sim,
                         cacheable_prefix=prompts.PLAYBOOK)
    print(json.dumps({"output": json.loads(text), "metering": res.as_dict()}, indent=2))


def evaluate_gate(total_check_fails, judge_pass, judge_total):
    """Pure, testable regression gate. Returns (ok, messages)."""
    rate = (judge_pass / judge_total) if judge_total else 1.0
    msgs, ok = [], True
    if total_check_fails > 0:
        ok = False
        msgs.append(f"{total_check_fails} deterministic check failure(s)")
    if rate < GATE_MIN_JUDGE_PASS_RATE:
        ok = False
        msgs.append(f"judge pass-rate {rate:.0%} < baseline {GATE_MIN_JUDGE_PASS_RATE:.0%}")
    return ok, msgs


def _clear_run_dirs():
    """Remove prior run_* dirs so a run only ever leaves its own outputs."""
    for d in glob.glob(os.path.join(OUTPUT_DIR, "run_*")):
        if os.path.isdir(d):
            shutil.rmtree(d, ignore_errors=True)


def main():
    import sys
    try:  # Windows consoles may default to cp1250; force UTF-8 for the report.
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--stage")
    ap.add_argument("--account")
    ap.add_argument("--no-gate", action="store_true",
                    help="do not exit non-zero on a regression-gate failure")
    args = ap.parse_args()

    if args.stage:
        run_one_stage(args.stage, args.account or "A001")
        return

    _clear_run_dirs()
    data = datamod.load_all()
    standards = data["standards"]
    n_accounts = len(data["accounts"])
    print(f"Loaded {n_accounts} accounts, {len(data['tickets'])} tickets, "
          f"{len(data['checkins'])} check-ins, {len(data['outputs'])} outputs.")
    print(f"Tokenizer: {TOKENIZER}  |  mode: "
          f"{'live' if os.environ.get('ANTHROPIC_API_KEY') else 'simulated'}")

    meters = []
    judge_pass = judge_total = 0
    for i in range(1, args.runs + 1):
        outputs, meter = run_pipeline(data, seed=i, standards=standards)
        meters.append(meter)
        for j in outputs.get("evaluation", []):
            judge_total += 1
            judge_pass += 1 if j.get("passed") else 0
        run_dir = os.path.join(OUTPUT_DIR, f"run_{i:02d}")
        for stage, payload in outputs.items():
            _save_json(os.path.join(run_dir, f"{stage}.json"), payload)
        _save_json(os.path.join(run_dir, "run_summary.json"), _summary(outputs, meter))
        rc = _summary(outputs, meter)["run_cost_usd"]
        print(f"  run {i:02d}: cost ${rc:.4f}  "
              f"routing={_summary(outputs, meter)['issue_routing']}")

    agg = aggregate(meters, n_accounts)
    _save_json(os.path.join(OUTPUT_DIR, "token_report.json"), agg)
    with open(os.path.join(OUTPUT_DIR, "token_report.md"), "w", encoding="utf-8") as f:
        f.write(to_markdown(agg))

    print("\n" + to_markdown(agg))
    print(f"Saved outputs to {OUTPUT_DIR}")

    total_fails = sum(c["fail"] for m in meters for c in m.checks.values())
    ok, msgs = evaluate_gate(total_fails, judge_pass, judge_total)
    rate = (judge_pass / judge_total) if judge_total else 1.0
    print(f"\nRegression gate: checks_failed={total_fails}, "
          f"judge pass-rate={rate:.0%} -> {'PASS' if ok else 'FAIL'}")
    if not ok:
        print("  " + "; ".join(msgs))
        if not args.no_gate:
            sys.exit(1)


if __name__ == "__main__":
    main()
