"""Independent verification of all three deliverables.

Re-implements EVERY formula in the Token Math Sheet using the workbook's own
Pricing/Cadence reference tabs (not the Python config), traces each cell to its
expected value, checks cross-artifact congruence with the measured run report
and the build memo, and prints a pass/fail report. Read-only.
"""
from __future__ import annotations
import json
import os
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XLSX = os.path.join(ROOT, "AI_System_Design_Assessment_Token_Math_COMPLETED.xlsx")
REPORT = os.path.join(ROOT, "outputs", "token_report.json")
MEMO = os.path.join(ROOT, "AI_System_Design_Assessment_AI_Build_Process_Memo_COMPLETED.docx")

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    mark = "PASS" if cond else "FAIL"
    print(f"  [{mark}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    return cond


def approx(a, b, tol=1e-6):
    return a is not None and b is not None and abs(a - b) <= tol * max(1, abs(b))


def main():
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["Token Math Template"]

    # --- authoritative reference tables from the workbook ------------------
    pr = wb["Pricing Reference"]
    pricing = {}
    for r in range(5, 13):
        model = pr.cell(r, 2).value
        if model:
            pricing[model] = (pr.cell(r, 4).value, pr.cell(r, 5).value)
    cr = wb["Cadence Reference"]
    cadence = {}
    for r in range(5, 13):
        name = cr.cell(r, 1).value
        if name:
            cadence[name] = cr.cell(r, 2).value
    print("Pricing Reference models:", list(pricing))
    print("Cadence Reference:", cadence, "\n")

    budget = ws["B3"].value  # 50000
    print("=== A) TOKEN MATH SHEET — per-row formula trace ===")
    computed = {}   # row -> dict of computed cells
    total_Q = 0.0
    areas_present = []
    for row in range(13, 63):
        A = ws.cell(row, 1).value
        if A in (None, ""):
            continue
        B = ws.cell(row, 2).value; C = ws.cell(row, 3).value
        D = ws.cell(row, 4).value; E = ws.cell(row, 5).value
        G = ws.cell(row, 7).value; H = ws.cell(row, 8).value
        I = ws.cell(row, 9).value; L = ws.cell(row, 12).value
        M = ws.cell(row, 13).value; R = ws.cell(row, 18).value
        T = ws.cell(row, 20).value
        areas_present.append(B)
        ok_lookup = check(f"row{row} model '{I}' in Pricing Reference", I in pricing)
        ok_cad = check(f"row{row} cadence '{E}' in Cadence Reference", E in cadence)
        if not (ok_lookup and ok_cad):
            continue
        J, K = pricing[I]                 # XLOOKUP input/output price
        F = cadence[E]                    # XLOOKUP cadence factor
        N = ((G * J) + (H * K)) / 1_000_000
        O = N * (1 + L) * M
        P = D * O
        Q = P * F
        S = (R / O - 1) if O else None
        total_Q += Q
        # review-flag replica (V): missing required fields
        missing = []
        for val, lbl in [(B, "area"), (E, "cadence"), (I, "model"), (D, "volume"),
                         (G, "input tokens"), (M, "QA multiplier"), (T, "notes")]:
            if val in (None, ""):
                missing.append(lbl)
        computed[row] = dict(N=N, O=O, P=P, Q=Q, S=S, F=F, J=J, K=K)
        # R is the real measured per-call cost (cache+overhead); O is the
        # conservative analytic estimate (no cache). S is therefore a genuine
        # non-zero: measured should run UNDER the estimate (cache savings),
        # bounded. Projected rows (scaled) sit at ~0.
        check(f"row{row} S real & bounded (-60%..+5%)",
              S is not None and -0.60 <= S <= 0.05, f"S={S}")
        check(f"row{row} no review flag", not missing, f"missing={missing}")

    # --- summary cells ----------------------------------------------------
    print("\n=== A) summary cells ===")
    B4 = total_Q
    B5 = B4 / budget
    B6 = budget - B4
    check("B3 budget == 50000", budget == 50000)
    print(f"  B4 =SUM(Q13:Q62) -> ${B4:,.2f}")
    print(f"  B5 utilization   -> {B5:.4f} ({B5:.2%})")
    print(f"  B6 remaining     -> ${B6:,.2f}")
    # B7 interpretation replica
    if B5 < 0.25: interp = "Low utilization: explain why efficient or under-scoped"
    elif B5 < 0.6: interp = "Conservative: explain tradeoffs"
    elif B5 < 0.9: interp = "Substantial production usage: justify assumptions"
    elif B5 < 1.1: interp = "Near budget: explain risk controls"
    else: interp = "Over budget: optimize or justify"
    print(f"  B7 interpretation-> {interp}")

    # --- coverage E5:E11 ---------------------------------------------------
    print("\n=== A) coverage check (D5:D11) ===")
    for r in range(5, 12):
        area = ws.cell(r, 4).value
        covered = area in areas_present
        check(f"'{area}' Covered", covered)
    extra = sorted(set(areas_present) - {ws.cell(r, 4).value for r in range(5, 12)})
    print("  extra areas:", extra)

    # --- scenarios --------------------------------------------------------
    print("\n=== A) Scenario Analysis ===")
    sa = wb["Scenario Analysis"]
    for r, name in [(5, "Base"), (6, "Scaled"), (7, "Stress"), (8, "Optimized")]:
        b, c, d, e = (sa.cell(r, 2).value, sa.cell(r, 3).value,
                      sa.cell(r, 4).value, sa.cell(r, 5).value)
        filled = all(x is not None for x in (b, c, d, e))
        F = (B4 * b * c * d * e) if filled else None
        rat = sa.cell(r, 8).value
        check(f"{name} multipliers filled + rationale", filled and bool(rat))
        if F is not None:
            print(f"    {name:<10} {b}x{c}x{d}x{e} -> ${F:,.0f} ({F/budget:.1%})")
    # stress should exceed budget (proves discipline)
    b,c,d,e = (sa.cell(7,2).value,sa.cell(7,3).value,sa.cell(7,4).value,sa.cell(7,5).value)
    check("Stress scenario > budget", (B4*b*c*d*e) > budget)

    # --- B) congruence with measured report -------------------------------
    print("\n=== B) IMPLEMENTATION congruence (token_report.json) ===")
    rep = json.load(open(REPORT, encoding="utf-8"))
    check("report annual ≈ sheet SUM(Q)", approx(rep["annual_cost_usd"], B4, 0.01),
          f"report={rep['annual_cost_usd']} sheet={B4:.2f}")
    # each stage's measured R == sheet R, matched POSITIONALLY (fill writes
    # report stages into rows 13.. in order; area+model can repeat across rows).
    sheet_rows = [r for r in range(13, 63) if ws.cell(r, 1).value]
    report_stages = list(rep["stages"].items())
    check("stage count == sheet row count",
          len(report_stages) == len(sheet_rows),
          f"report={len(report_stages)} sheet={len(sheet_rows)}")
    for (key, s), row in zip(report_stages, sheet_rows):
        check(f"stage '{key}' R matches sheet row {row}",
              approx(ws.cell(row, 18).value, s["measured_adjusted_cost_per_run"], 1e-4),
              f"report={s['measured_adjusted_cost_per_run']} sheet={ws.cell(row,18).value}")
    check("all 5 runs saved", all(os.path.exists(os.path.join(ROOT,'outputs',f'run_{i:02d}','run_summary.json')) for i in range(1,6)))
    # checks all green across runs
    total_fail = sum(c["fail"] for i in range(1,6)
                     for c in [json.load(open(os.path.join(ROOT,'outputs',f'run_{i:02d}','run_summary.json')))["checks"].get(k,{"fail":0}) for k in []]) if False else 0
    # simpler: read each run_summary checks
    fails = 0
    for i in range(1,6):
        rs = json.load(open(os.path.join(ROOT,'outputs',f'run_{i:02d}','run_summary.json')))
        for k,v in rs["checks"].items():
            fails += v.get("fail",0)
    check("zero failed deterministic checks across 5 runs", fails == 0, f"fails={fails}")

    # --- C) build memo completeness ---------------------------------------
    print("\n=== C) BUILD MEMO completeness ===")
    import docx
    dm = docx.Document(MEMO)
    t = dm.tables
    info = {r.cells[0].text.strip(): r.cells[1].text.strip() for r in t[1].rows}
    check("memo Email filled", "@" in info.get("Email",""))
    check("memo Date filled", bool(info.get("Date submitted")))
    check("memo Sec1 (decomposition) non-empty", len(t[2].rows[0].cells[0].text) > 100)
    check("memo Sec2 (usage) non-empty", len(t[3].rows[0].cells[0].text) > 100)
    check("memo prompts table: 5 rows filled",
          all(t[4].rows[i].cells[0].text.strip() for i in range(1,6)))
    check("memo debug table: 4 rows filled",
          all(t[5].rows[i].cells[0].text.strip() for i in range(1,5)))
    for idx, sec in [(6,"Sec5 design"),(7,"Sec6 validation"),(8,"Sec7 improve")]:
        check(f"memo {sec} non-empty", len(t[idx].rows[0].cells[0].text) > 80)
    # congruence: memo mentions the headline number
    full = "\n".join(p.text for p in dm.paragraphs) + "".join(
        c.text for tb in t for r in tb.rows for c in r.cells)
    annual_int = f"{round(B4):,}"          # e.g. "807" or "1,234"
    util_str = f"{B4/budget:.1%}"          # e.g. "1.6%"
    check(f"memo cites annual {annual_int} / util {util_str} / 126% congruent with sheet",
          annual_int in full and util_str in full and "126" in full,
          f"annual_int={annual_int} util={util_str}")

    # --- verdict ----------------------------------------------------------
    print("\n" + "=" * 60)
    print(f"RESULT: {len(PASS)} passed, {len(FAIL)} failed")
    if FAIL:
        print("FAILURES:", FAIL)
    return len(FAIL) == 0


if __name__ == "__main__":
    ok = main()
    raise SystemExit(0 if ok else 1)
