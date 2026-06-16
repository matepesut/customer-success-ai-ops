"""Aggregate measured tokens across runs and annualize to the full portfolio.

Produces the numbers that feed the Token Math Sheet:
  - sheet_input / sheet_output  -> columns G / H (avg tokens/run)
  - measured_adjusted_cost_run  -> column R (measured avg cost/run)
  - annual_cost                 -> sanity-checks column Q
Prioritization input is scaled from the 18-account sample to the 750-account
portfolio because its roll-up consumes one summary per account.
"""
from __future__ import annotations
from statistics import mean
from .config import (STAGES, CADENCE_FACTOR, PRICING, PORTFOLIO_SIZE,
                     ANNUAL_BUDGET_USD, BATCH_DISCOUNT, BATCH_ELIGIBLE)
from .llm import price, CACHE_READ_FACTOR


def aggregate(run_meters, n_accounts):
    per_stage = {}
    for key, cfg in STAGES.items():
        # collect this stage's calls across every run
        ins, outs, costs, calls = [], [], [], 0
        for m in run_meters:
            for r in m.calls.get(key, []):
                ins.append(r.input_tokens)
                outs.append(r.output_tokens)
                costs.append(r.cost_usd)        # REAL per-call cost (cache + overhead)
                calls += 1
        if not ins:
            continue
        avg_in, avg_out = mean(ins), mean(outs)

        scale = (PORTFOLIO_SIZE / n_accounts) if cfg["scale_input_to_portfolio"] else 1.0
        sheet_in = round(avg_in * scale)
        sheet_out = round(avg_out)

        in_p, out_p = PRICING[cfg["model"]]
        # O / annual: CONSERVATIVE analytic estimate from sheet tokens (no cache).
        analytic_base = price(cfg["model"], sheet_in, sheet_out)
        # R: genuinely independent MEASUREMENT = mean real per-call cost, which
        # includes the per-message overhead and the prompt-cache discount the run
        # actually applied. Scaled stages can't be measured at 750, so they fall
        # back to the analytic value (S~0, flagged 'projected').
        measured_base = (analytic_base if cfg["scale_input_to_portfolio"]
                         else mean(costs))
        adjusted = round(measured_base * (1 + cfg["retry"]) * cfg["qa_mult"], 8)   # -> R
        analytic_adjusted = round(analytic_base * (1 + cfg["retry"]) * cfg["qa_mult"], 8)

        annual_runs = cfg["runs_per_cadence"] * CADENCE_FACTOR[cfg["cadence"]]
        annual_cost = round(analytic_adjusted * annual_runs, 2)   # conservative
        variance_pct = round((adjusted / analytic_adjusted - 1) * 100, 1) if analytic_adjusted else 0.0

        # checks rollup
        chk = {"pass": 0, "fail": 0}
        for m in run_meters:
            c = m.checks.get(key)
            if c:
                chk["pass"] += c["pass"]
                chk["fail"] += c["fail"]

        per_stage[key] = {
            "operating_area": cfg["operating_area"],
            "model": cfg["model"],
            "trigger": cfg["trigger"],
            "cadence": cfg["cadence"],
            "cadence_factor": CADENCE_FACTOR[cfg["cadence"]],
            "runs_per_cadence": cfg["runs_per_cadence"],
            "annual_runs": annual_runs,
            "measured_avg_input_sample": round(avg_in, 1),
            "measured_avg_output_sample": round(avg_out, 1),
            "input_scaled_to_portfolio": cfg["scale_input_to_portfolio"],
            "sheet_input_tokens": sheet_in,
            "sheet_output_tokens": sheet_out,
            "input_price_per_m": in_p,
            "output_price_per_m": out_p,
            "retry_rate": cfg["retry"],
            "qa_multiplier": cfg["qa_mult"],
            "base_cost_per_run": round(analytic_base, 8),
            "analytic_adjusted_cost_per_run": analytic_adjusted,
            "measured_adjusted_cost_per_run": adjusted,
            "variance_vs_estimate_pct": variance_pct,
            "measured_is_projected": cfg["scale_input_to_portfolio"],
            "annual_cost_usd": annual_cost,
            "batch_eligible": key in BATCH_ELIGIBLE,
            "batch_annual_cost_usd": round(
                annual_cost * (BATCH_DISCOUNT if key in BATCH_ELIGIBLE else 1.0), 2),
            "calls_measured": calls,
            "checks_passed": chk["pass"],
            "checks_failed": chk["fail"],
        }

    total_annual = round(sum(s["annual_cost_usd"] for s in per_stage.values()), 2)
    batch_annual = round(sum(s["batch_annual_cost_usd"] for s in per_stage.values()), 2)
    # measured cost of ONE end-to-end pipeline run (the sample, all stages)
    per_run_costs = [round(sum(r.cost_usd for rs in m.calls.values() for r in rs), 6)
                     for m in run_meters]
    return {
        "tokenizer_mode": run_meters[0].mode if run_meters else "n/a",
        "n_accounts_sample": n_accounts,
        "portfolio_size": PORTFOLIO_SIZE,
        "runs": len(run_meters),
        "per_end_to_end_run_cost_usd_sample": [round(c, 6) for c in per_run_costs],
        "avg_end_to_end_run_cost_usd_sample": round(mean(per_run_costs), 6) if per_run_costs else 0,
        "stages": per_stage,
        "annual_cost_usd": total_annual,
        "annual_budget_usd": ANNUAL_BUDGET_USD,
        "budget_utilization": round(total_annual / ANNUAL_BUDGET_USD, 4),
        "batch_annual_cost_usd": batch_annual,
        "batch_utilization": round(batch_annual / ANNUAL_BUDGET_USD, 4),
        "batch_savings_usd": round(total_annual - batch_annual, 2),
        "cache_read_factor_note": f"Claude cached input billed at {CACHE_READ_FACTOR:.0%} of base (not applied by default).",
    }


def to_markdown(agg):
    lines = []
    lines.append("# Token & Cost Report (measured)\n")
    lines.append(f"- Tokenizer / mode: **{agg['tokenizer_mode']}**")
    lines.append(f"- Representative end-to-end runs: **{agg['runs']}**")
    lines.append(f"- Sample accounts: **{agg['n_accounts_sample']}** → annualized to portfolio of **{agg['portfolio_size']}**")
    lines.append(f"- Avg cost per end-to-end run (sample, all stages): **${agg['avg_end_to_end_run_cost_usd_sample']:.4f}**")
    lines.append(f"- **Projected annual cost: ${agg['annual_cost_usd']:,.2f}** "
                 f"of ${agg['annual_budget_usd']:,} budget "
                 f"(**{agg['budget_utilization']:.1%}** utilization)\n")
    lines.append("| Stage (operating area) | Model | Cadence × runs | Annual runs | Avg in/out tok | Cost/run (R) | Annual $ | Checks P/F |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|")
    for key, s in agg["stages"].items():
        lines.append(
            f"| {s['operating_area']} | {s['model']} | "
            f"{s['cadence']} × {s['runs_per_cadence']} | {s['annual_runs']:,} | "
            f"{s['sheet_input_tokens']}/{s['sheet_output_tokens']} | "
            f"${s['measured_adjusted_cost_per_run']:.5f} | "
            f"${s['annual_cost_usd']:,.0f} | "
            f"{s['checks_passed']}/{s['checks_failed']} |")
    lines.append(f"\n**Total annual: ${agg['annual_cost_usd']:,.2f} "
                 f"({agg['budget_utilization']:.1%} of budget)** "
                 f"(conservative, no-cache estimate)")
    lines.append(f"\n**Batch-API option** (eligible offline stages at "
                 f"-50%): **${agg['batch_annual_cost_usd']:,.2f} "
                 f"({agg['batch_utilization']:.1%})** — saves "
                 f"${agg['batch_savings_usd']:,.0f}/yr. Excludes timely stages "
                 f"(inbound triage, 24/7 escalation).")
    return "\n".join(lines) + "\n"
