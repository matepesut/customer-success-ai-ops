"""Measured eval harness: score the workflow against a golden labeled set.

Compares the inbound-routing and quality-verdict stages to human ground-truth
labels (evals/golden_labels.csv), reports accuracy + macro precision/recall, and
surfaces the specific disagreements (where the heuristic and a human label
differ). Acts as an offline quality gate (non-zero exit below threshold).

    python scripts/run_evals.py
"""
from __future__ import annotations
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from workflow import data as datamod, simulate
from workflow.data import account_context

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LABELS = os.path.join(ROOT, "evals", "golden_labels.csv")
THRESHOLD = 0.80


def _macro_prf(pairs):
    """pairs: list of (expected, predicted). Returns (accuracy, macro_p, macro_r)."""
    labels = sorted({e for e, _ in pairs} | {p for _, p in pairs})
    acc = sum(1 for e, p in pairs if e == p) / len(pairs)
    ps, rs = [], []
    for lab in labels:
        tp = sum(1 for e, p in pairs if p == lab and e == lab)
        fp = sum(1 for e, p in pairs if p == lab and e != lab)
        fn = sum(1 for e, p in pairs if e == lab and p != lab)
        ps.append(tp / (tp + fp) if (tp + fp) else 1.0)
        rs.append(tp / (tp + fn) if (tp + fn) else 1.0)
    return acc, sum(ps) / len(ps), sum(rs) / len(rs)


def run_evalset():
    data = datamod.load_all()
    ctxs = {a["account_id"]: account_context(a, data) for a in data["accounts"]}
    tickets = {t["ticket_id"]: t for t in data["tickets"]}
    outputs = {o["output_id"]: o for o in data["outputs"]}
    rows = list(csv.DictReader(open(LABELS, encoding="utf-8")))

    route_pairs, verdict_pairs, disagreements = [], [], []
    for r in rows:
        if r["type"] == "route":
            t = tickets[r["id"]]
            pred = simulate.inbound(t, ctxs[t["account_id"]])["route"]
            route_pairs.append((r["expected"], pred))
            if pred != r["expected"]:
                disagreements.append((r["id"], "route", r["expected"], pred))
        elif r["type"] == "verdict":
            o = outputs[r["id"]]
            pred = simulate.quality(o, data["standards"], ctxs[o["account_id"]])["verdict"]
            verdict_pairs.append((r["expected"], pred))
            if pred != r["expected"]:
                disagreements.append((r["id"], "verdict", r["expected"], pred))

    r_acc, r_p, r_r = _macro_prf(route_pairs)
    v_acc, v_p, v_r = _macro_prf(verdict_pairs)
    return {
        "routing": {"n": len(route_pairs), "accuracy": r_acc,
                    "macro_precision": r_p, "macro_recall": r_r},
        "verdicts": {"n": len(verdict_pairs), "accuracy": v_acc,
                     "macro_precision": v_p, "macro_recall": v_r},
        "agreement": round((r_acc * len(route_pairs) + v_acc * len(verdict_pairs))
                           / (len(route_pairs) + len(verdict_pairs)), 4),
        "disagreements": disagreements,
        "min_accuracy": min(r_acc, v_acc),
    }


def main():
    m = run_evalset()
    print("=== Eval vs golden labels ===")
    for k in ("routing", "verdicts"):
        s = m[k]
        print(f"  {k:9} n={s['n']:2}  acc={s['accuracy']:.0%}  "
              f"P={s['macro_precision']:.2f}  R={s['macro_recall']:.2f}")
    print(f"  overall judge-vs-label agreement: {m['agreement']:.0%}")
    print(f"  disagreements surfaced: {len(m['disagreements'])}")
    for did, kind, exp, pred in m["disagreements"]:
        print(f"    - {did} ({kind}): human='{exp}' vs system='{pred}'")
    ok = m["min_accuracy"] >= THRESHOLD
    print(f"\nEval gate: min accuracy {m['min_accuracy']:.0%} "
          f">= {THRESHOLD:.0%} -> {'PASS' if ok else 'FAIL'}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
