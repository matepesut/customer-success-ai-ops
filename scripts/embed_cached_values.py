"""Embed computed (cached) values into the COMPLETED Token Math Sheet.

openpyxl saves formulas without cached results, so a non-recalculating viewer
shows blanks. This injects the correct <v> result next to each <f> formula
(keeping the formula text untouched) so the sheet displays the right numbers in
ANY tool, while Google Sheets/Excel still recompute on open. Idempotent.
"""
from __future__ import annotations
import os
import re
import shutil
import zipfile
import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XLSX = os.path.join(ROOT, "AI_System_Design_Assessment_Token_Math_COMPLETED.xlsx")


def xesc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def compute_values():
    """Return {sheet_name: {cellref: (value, is_string)}}."""
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["Token Math Template"]
    pr = wb["Pricing Reference"]
    pricing = {pr.cell(r, 2).value: (pr.cell(r, 4).value, pr.cell(r, 5).value)
               for r in range(5, 13) if pr.cell(r, 2).value}
    cr = wb["Cadence Reference"]
    cad = {cr.cell(r, 1).value: cr.cell(r, 2).value
           for r in range(5, 13) if cr.cell(r, 1).value}
    budget = ws["B3"].value

    tmt = {}
    total_Q = 0.0
    areas = []
    for row in range(13, 63):
        if ws.cell(row, 1).value in (None, ""):
            continue
        B = ws.cell(row, 2).value; D = ws.cell(row, 4).value
        E = ws.cell(row, 5).value; G = ws.cell(row, 7).value
        H = ws.cell(row, 8).value; I = ws.cell(row, 9).value
        L = ws.cell(row, 12).value; M = ws.cell(row, 13).value
        R = ws.cell(row, 18).value
        areas.append(B)
        J, K = pricing[I]; F = cad[E]
        N = ((G * J) + (H * K)) / 1_000_000
        O = N * (1 + L) * M
        P = D * O
        Q = P * F
        S = (R / O - 1) if O else 0
        total_Q += Q
        for col, val in [("F", F), ("J", J), ("K", K), ("N", round(N, 10)),
                         ("O", round(O, 10)), ("P", round(P, 10)),
                         ("Q", round(Q, 10)), ("S", round(S, 10))]:
            tmt[f"{col}{row}"] = (val, False)
        tmt[f"V{row}"] = ("", True)   # no review flags

    B5 = total_Q / budget
    interp = ("Low utilization: explain why efficient or under-scoped" if B5 < 0.25
              else "Conservative: explain tradeoffs" if B5 < 0.6
              else "Substantial production usage: justify assumptions" if B5 < 0.9
              else "Near budget: explain risk controls" if B5 < 1.1
              else "Over budget: optimize or justify")
    tmt["B4"] = (round(total_Q, 10), False)
    tmt["B5"] = (round(B5, 10), False)
    tmt["B6"] = (round(budget - total_Q, 10), False)
    tmt["B7"] = (interp, True)
    tmt["B8"] = (len([a for a in areas]), False)
    tmt["B9"] = (0, False)
    for r in range(5, 12):
        area = ws.cell(r, 4).value
        tmt[f"E{r}"] = ("Covered" if area in areas else "Missing", True)

    # Scenario Analysis
    sa = wb["Scenario Analysis"]
    sc = {}
    for r in range(5, 9):
        b, c, d, e = (sa.cell(r, 2).value, sa.cell(r, 3).value,
                      sa.cell(r, 4).value, sa.cell(r, 5).value)
        if None in (b, c, d, e):
            continue
        F = total_Q * b * c * d * e
        sc[f"F{r}"] = (round(F, 10), False)
        sc[f"G{r}"] = (round(F / budget, 10), False)
    return {"Token Math Template": tmt, "Scenario Analysis": sc}, total_Q


def sheet_xml_map():
    """Map sheet display name -> xl/worksheets/sheetN.xml path."""
    import xml.etree.ElementTree as ET
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
          "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    with zipfile.ZipFile(XLSX) as z:
        wbxml = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rid_to_target = {rel.get("Id"): rel.get("Target")
                     for rel in rels}
    out = {}
    for sh in wbxml.find("m:sheets", ns):
        name = sh.get("name")
        rid = sh.get("{%s}id" % ns["r"])
        target = rid_to_target[rid]
        # targets may be absolute ("/xl/worksheets/sheetN.xml") or relative to xl/
        out[name] = target.lstrip("/") if target.startswith("/") else "xl/" + target
    return out


def inject(xml, cells):
    for ref, (val, is_str) in cells.items():
        m = re.search(r'<c r="%s"([^>]*)>(.*?)</c>' % re.escape(ref), xml, re.DOTALL)
        if not m:
            continue
        attrs, inner = m.group(1), m.group(2)
        fmatch = re.search(r'<f.*?</f>|<f[^>]*/>', inner, re.DOTALL)
        f_part = fmatch.group(0) if fmatch else ""
        # normalize type attribute
        attrs = re.sub(r'\s+t="[^"]*"', '', attrs)
        if is_str:
            attrs += ' t="str"'
            v_part = f"<v>{xesc(val)}</v>"
        else:
            v_part = f"<v>{val}</v>"
        new_cell = f'<c r="{ref}"{attrs}>{f_part}{v_part}</c>'
        xml = xml[:m.start()] + new_cell + xml[m.end():]
    return xml


def main():
    values, total_Q = compute_values()
    smap = sheet_xml_map()
    tmp = XLSX + ".tmp"
    with zipfile.ZipFile(XLSX) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.namelist():
            data = zin.read(item)
            for sheet_name, cells in values.items():
                if item == smap.get(sheet_name):
                    data = inject(data.decode("utf-8"), cells).encode("utf-8")
                    break
            zout.writestr(item, data)
    shutil.move(tmp, XLSX)
    print(f"Embedded cached values. Sheet B4 should read ${total_Q:,.2f}")


if __name__ == "__main__":
    main()
