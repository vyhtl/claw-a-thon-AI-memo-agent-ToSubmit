"""Dump the text of every memo (.xlsx) in a month folder, so the month can be
structured into cycles.json.

Usage:
    python3 tools/read_memos.py "<path to Memo conso_<Month> folder>"

In the Cowork demo flow, you run this (or just say "run <month>") and the
assistant reads the output, extracts commitments + execution status + evidence,
appends the month to data/cycles.json (extending each tracker thread's
append-only history), then runs tools/build_site.py.

In a fully autonomous AgentBase deployment this extraction step is performed by
an LLM call instead.
"""
import glob
import os
import sys

try:
    from openpyxl import load_workbook
except ImportError:
    sys.exit("openpyxl is required: pip install openpyxl")


def dump(path):
    print("\n" + "#" * 70 + f"\n# {os.path.basename(path)}\n" + "#" * 70)
    wb = load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets:
        print(f"--- SHEET {ws.title} ---")
        for row in ws.iter_rows(values_only=True):
            cells = ["" if v is None else str(v).strip() for v in row]
            if any(cells):
                print(" | ".join(c for c in cells if c))
    wb.close()


def main():
    if len(sys.argv) < 2:
        sys.exit('Usage: python3 tools/read_memos.py "<month folder>"')
    folder = sys.argv[1]
    files = sorted(glob.glob(os.path.join(folder, "*.xlsx")))
    if not files:
        sys.exit(f"No .xlsx found in {folder}")
    # leadership memo first, then execution memos
    files.sort(key=lambda f: (0 if "LEADERSHIP" in os.path.basename(f).upper() else 1, f))
    for f in files:
        dump(f)


if __name__ == "__main__":
    main()
