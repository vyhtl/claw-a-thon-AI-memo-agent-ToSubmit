"""Refresh the agent's data from the datasource/ memo folders.

Discovers the months present in `datasource/Memo conso_<Month>/`, reads every
memo (.xlsx) to confirm the source is real and readable, then (re)builds
`data/cycles.json` from the structured extraction in `tools/build_data.py` and
syncs the bundled copy at `agent/data/cycles.json`.

The structured extraction (xlsx -> commitments / status / evidence quotes) is
the LLM / Cowork step and is encoded in build_data.py. This script wires that
output to the datasource folder and to both cycles.json copies, only emitting
the months that actually have a memo folder, and warns about any mismatch.

Run inside Docker (no Python needed on the host)::

    docker run --rm -v "<project>:/work" -w /work python:3.13-slim \\
        sh -c "pip install -q openpyxl && python tools/refresh.py"
"""
import glob
import importlib.util
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASOURCE = os.path.join(ROOT, "datasource")
DATA = os.path.join(ROOT, "data", "cycles.json")
AGENT_DATA = os.path.join(ROOT, "agent", "data", "cycles.json")
MONTH_RE = re.compile(r"Memo conso_(.+)$")


def discover_months():
    """folder name 'Memo conso_<Month>' -> {month: folder_path}, dir order."""
    months = {}
    for d in sorted(glob.glob(os.path.join(DATASOURCE, "Memo conso_*"))):
        if not os.path.isdir(d):
            continue
        m = MONTH_RE.search(os.path.basename(d))
        if m:
            months[m.group(1).strip()] = d
    return months


def read_memos(folder):
    """Report each .xlsx in the folder. Uses openpyxl when available so the
    datasource is genuinely read; falls back to file sizes otherwise."""
    try:
        from openpyxl import load_workbook
        have_xlsx = True
    except ImportError:
        have_xlsx = False
    files = sorted(glob.glob(os.path.join(folder, "*.xlsx")))
    out = []
    for f in files:
        name = os.path.basename(f)
        if have_xlsx:
            try:
                wb = load_workbook(f, read_only=True, data_only=True)
                chars = 0
                for ws in wb.worksheets:
                    for row in ws.iter_rows(values_only=True):
                        chars += sum(len(str(v)) for v in row if v is not None)
                wb.close()
                out.append((name, f"{chars} chars"))
            except Exception as exc:  # cloud-only / corrupt
                out.append((name, f"UNREADABLE: {exc}"))
        else:
            out.append((name, f"{os.path.getsize(f)} bytes"))
    return out, have_xlsx


def load_build_data():
    spec = importlib.util.spec_from_file_location(
        "build_data", os.path.join(ROOT, "tools", "build_data.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    months = discover_months()
    if not months:
        sys.exit("No 'Memo conso_<Month>' folders found in datasource/")
    print("Datasource months:", ", ".join(months))
    xlsx_seen = None
    for mname, folder in months.items():
        memos, xlsx_seen = read_memos(folder)
        has_lead = any("LEADERSHIP" in n.upper() for n, _ in memos)
        print(f"  {mname}: {len(memos)} memo(s), leadership memo "
              f"{'present' if has_lead else 'MISSING'}")
        for name, info in memos:
            print(f"      - {name}: {info}")
    if xlsx_seen is False:
        print("  (openpyxl not installed — reported file sizes instead of "
              "parsed text)")

    bd = load_build_data()
    encoded = list(bd.MONTHS)
    final_months = [m for m in encoded if m in months]
    missing = [m for m in months if m not in encoded]
    dropped = [m for m in encoded if m not in months]
    if missing:
        print("WARNING: in datasource but not yet extracted in build_data.py: "
              + ", ".join(missing) + " — run the extraction (LLM/Cowork) step "
              "to add these months.")
    if dropped:
        print("NOTE: encoded in build_data.py but no datasource folder: "
              + ", ".join(dropped) + " — omitted from this refresh.")
    if not final_months:
        sys.exit("No month is both present in datasource/ and extracted in "
                 "build_data.py — nothing to write.")

    status = {m: bd.STATUS[m] for m in final_months}
    tracker = []
    for t in bd.TRACKER:
        hist = {m: s for m, s in t["hist"].items() if m in final_months}
        ev = {m: e for m, e in t["ev"].items() if m in final_months}
        if not hist:
            continue  # thread starts after the last available month
        nt = dict(t)
        nt["hist"], nt["ev"] = hist, ev
        if nt["orig"] not in final_months:  # re-base to earliest kept month
            nt["orig"] = next(m for m in final_months if m in hist)
        tracker.append(nt)

    data = {"months": final_months, "buckets": bd.BUCKETS,
            "commitments": bd.COMMITMENTS, "status": status, "tracker": tracker}
    for path in (DATA, AGENT_DATA):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print("wrote", os.path.relpath(path, ROOT))
    print("Refreshed cycles.json for:", ", ".join(final_months))


if __name__ == "__main__":
    main()
