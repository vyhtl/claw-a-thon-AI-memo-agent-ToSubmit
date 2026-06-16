"""One-off: convert the datasource memo .docx files to .xlsx.

The upload flow now ingests Excel (.xlsx) memos instead of Word (.docx). This
script reads every `datasource/Memo conso_<Month>/*.docx` with python-docx and
writes a sibling `.xlsx` (one sheet "Memo"): each paragraph becomes a row in
column A; each table is emitted as a `[table N]` marker followed by its rows
spread across columns. The original .docx is left in place.

Run inside Docker (needs both python-docx to read and openpyxl to write)::

    docker run --rm -v "<project>:/work" -w /work python:3.13-slim \\
        sh -c "pip install -q python-docx openpyxl && python tools/convert_to_xlsx.py"
"""
import glob
import os

from docx import Document
from openpyxl import Workbook

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASOURCE = os.path.join(ROOT, "datasource")


def convert(docx_path):
    doc = Document(docx_path)
    wb = Workbook()
    ws = wb.active
    ws.title = "Memo"
    for p in doc.paragraphs:
        if p.text.strip():
            ws.append([p.text.strip()])
    for ti, tb in enumerate(doc.tables):
        ws.append([f"[table {ti}]"])
        for row in tb.rows:
            ws.append([c.text.strip() for c in row.cells])
    xlsx_path = os.path.splitext(docx_path)[0] + ".xlsx"
    wb.save(xlsx_path)
    return xlsx_path


def main():
    files = sorted(glob.glob(os.path.join(DATASOURCE, "Memo conso_*", "*.docx")))
    if not files:
        raise SystemExit("No .docx found under datasource/")
    for f in files:
        out = convert(f)
        print("wrote", os.path.relpath(out, ROOT))
    print(f"Converted {len(files)} memo(s) to .xlsx")


if __name__ == "__main__":
    main()
