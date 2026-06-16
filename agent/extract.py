"""LLM extraction: a month's memo .xlsx files -> a new cycle appended to
data/cycles.json.

Given the leadership + execution memos for a month, an LLM maps them onto the
fixed commitment framework (C1..C8) and the existing carry-forward tracker, then
this module merges the result into cycles.json: it appends the month to
`months`/`status` and extends each tracker thread's append-only `hist`. Evidence
quotes are lifted from the memos; PIC values are taken as written, never
defaulted. This is the "fully autonomous" path the RUN_GUIDE describes — the
manual encoding in tools/build_data.py is the offline equivalent.
"""
import calendar
import io
import json
import os
import re
from datetime import datetime

from openpyxl import load_workbook
from openai import OpenAI

VALID_STATUS = {"Done", "Partial", "Atrisk", "Pending",
                "Missing", "Rescoped", "Uncovered"}
STATUS_HELP = (
    "Done = fully delivered; Partial = in progress with real movement; "
    "Atrisk = slipping / blocked / negative signal; Pending = acknowledged "
    "but not started; Missing = leadership commitment with no evidence in any "
    "memo; Rescoped = folded into / replaced by another workstream; "
    "Uncovered = a leadership commitment that no execution memo addresses."
)


def _ws_lines(ws) -> list:
    """Non-empty rows of a worksheet as ` | `-joined text lines."""
    lines = []
    for row in ws.iter_rows(values_only=True):
        cells = ["" if v is None else str(v).strip() for v in row]
        if any(cells):
            lines.append(" | ".join(c for c in cells if c))
    return lines


def xlsx_to_text(data: bytes) -> str:
    """Extract cell text from every sheet of an .xlsx workbook.

    Each non-empty row becomes a ` | `-joined line; sheets are separated by a
    header so the LLM can tell tabs apart. `data_only=True` reads computed
    values rather than raw formulas."""
    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    parts = []
    for ws in wb.worksheets:
        lines = _ws_lines(ws)
        if lines:
            parts.append(f"--- sheet: {ws.title} ---")
            parts.extend(lines)
    wb.close()
    return "\n".join(parts)


def memo_sheets(data: bytes) -> dict:
    """Read the per-month memo workbook -> ordered dict of memo texts.

    The workbook is expected to have two sheets: a Leadership memo and a Mini
    team memo. The leadership sheet is the one whose title contains 'lead'
    (case-insensitive); the remaining sheet is taken as the mini team memo.
    Falls back to sheet order (1st = leadership, 2nd = mini team) when the
    titles don't hint at the role. Empty sheets are skipped."""
    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    sheets = [(ws.title, "\n".join(_ws_lines(ws))) for ws in wb.worksheets]
    wb.close()
    sheets = [(t, txt) for t, txt in sheets if txt.strip()]
    if not sheets:
        return {}
    lead_idx = next((i for i, (t, _) in enumerate(sheets)
                     if "lead" in t.lower()), 0)
    out = {"Leadership memo": sheets[lead_idx][1]}
    rest = [s for i, s in enumerate(sheets) if i != lead_idx]
    if rest:
        out["Mini team memo"] = rest[0][1]
    return out


# ---------------------------------------------------------------------------
# Rolling multi-month workbook parsing
#
# The real memo workbook lays each month out as a horizontal block of columns,
# with the month's date in row 2 (a merged cell, value only in the top-left
# column) and per-column sub-headers in row 3. Leadership blocks are 3 columns
# (Type of task / Top 3 Priorities / Status); Mini team blocks are 5 columns
# (+ PIC + Break-down Task). Data rows start at row 4. Months extend to the
# right, so one upload carries the full rolling history (Mar, Apr, May, ...).
# ---------------------------------------------------------------------------
def _month_blocks(ws):
    """Find month blocks on a sheet from the dates in row 2.

    Returns [(date, col_start, col_end_exclusive), ...] ordered left→right.
    Each block runs from its date column up to the next date column (or the
    end of the used range for the last block)."""
    date_cols = []
    for c in range(1, ws.max_column + 1):
        v = ws.cell(row=2, column=c).value
        if isinstance(v, datetime):
            date_cols.append((c, v))
    blocks = []
    for i, (c, dt) in enumerate(date_cols):
        end = date_cols[i + 1][0] if i + 1 < len(date_cols) else ws.max_column + 1
        blocks.append((dt, c, end))
    return blocks


def _block_text(ws, c_start, c_end):
    """Text for one month block: row 3 sub-headers label each column, then
    every non-empty data row (row 4+) becomes a ` | `-joined line of
    `header: value` pairs."""
    headers = []
    for c in range(c_start, c_end):
        h = ws.cell(row=3, column=c).value
        headers.append(str(h).strip() if h not in (None, "") else f"col{c}")
    lines = []
    for r in range(4, ws.max_row + 1):
        parts = []
        for off, c in enumerate(range(c_start, c_end)):
            v = ws.cell(row=r, column=c).value
            if v is None:
                continue
            s = str(v).strip()
            if s:
                parts.append(f"{headers[off]}: {s}")
        if parts:
            lines.append(" | ".join(parts))
    return "\n".join(lines)


def parse_memo_workbook(data: bytes):
    """Parse a rolling memo workbook into per-month memo texts.

    Returns an ordered list of (month_label, {"Leadership memo": text,
    "Mini team memo": text}) — one entry per month found, oldest first.
    Returns [] when the workbook is not in the rolling block layout (no dated
    month blocks in row 2), so callers can fall back to the single-month path."""
    wb = load_workbook(io.BytesIO(data), data_only=True)
    worksheets = list(wb.worksheets)
    lead_ws = next((ws for ws in worksheets if "lead" in ws.title.lower()), None)
    mini_ws = next((ws for ws in worksheets if ws is not lead_ws), None)

    months = {}  # (year, month) -> {"label": str, "memos": {...}}

    def collect(ws, key):
        if ws is None:
            return
        for dt, cs, ce in _month_blocks(ws):
            txt = _block_text(ws, cs, ce)
            if not txt.strip():
                continue
            ent = months.setdefault((dt.year, dt.month),
                                    {"label": calendar.month_abbr[dt.month],
                                     "memos": {}})
            ent["memos"][key] = txt

    collect(lead_ws, "Leadership memo")
    collect(mini_ws, "Mini team memo")
    wb.close()
    return [(months[k]["label"], months[k]["memos"]) for k in sorted(months)]


# ---------------------------------------------------------------------------
# Deterministic structured parse -> dashboard dataset (no LLM)
#
# The dashboard's commitments ARE the monthly "Top 3 Priorities" read straight
# from the workbook. We parse each month block into row dicts keyed by their
# row-3 sub-header, merge the leadership priorities with the mini-team's PIC +
# break-down rows (matched by priority text), and emit the engine's
# {months, cycles} shape. No fixed framework, no LLM.
# ---------------------------------------------------------------------------
def _norm(t):
    return " ".join((t or "").lower().split())


def _block_rows(ws, c_start, c_end):
    """Rows 4+ of a month block as dicts keyed by the lowercased row-3 header."""
    headers = []
    for c in range(c_start, c_end):
        h = ws.cell(row=3, column=c).value
        headers.append(str(h).strip().lower() if h not in (None, "") else f"col{c}")
    rows = []
    for r in range(4, ws.max_row + 1):
        d, any_val = {}, False
        for off, c in enumerate(range(c_start, c_end)):
            v = ws.cell(row=r, column=c).value
            s = "" if v is None else str(v).strip()
            d[headers[off]] = s
            if s:
                any_val = True
        if any_val:
            rows.append(d)
    return rows


def _field(row, *subs):
    """Value of the first column whose header contains any of `subs`."""
    for k, v in row.items():
        if any(s in k for s in subs):
            return v
    return ""


def parse_workbook_structured(data: bytes):
    """Parse the workbook into ordered [(month_label, leadership_rows,
    miniteam_rows)] using the dated month blocks in row 2. Empty list if the
    workbook has no dated month blocks (not the rolling layout)."""
    wb = load_workbook(io.BytesIO(data), data_only=True)
    worksheets = list(wb.worksheets)
    lead_ws = next((ws for ws in worksheets if "lead" in ws.title.lower()), None)
    mini_ws = next((ws for ws in worksheets if ws is not lead_ws), None)
    months = {}

    def collect(ws, key):
        if ws is None:
            return
        for dt, cs, ce in _month_blocks(ws):
            label = f"{dt.month:02d}.{dt.year % 100:02d}"  # e.g. 03.26
            ent = months.setdefault((dt.year, dt.month),
                                    {"label": label,
                                     "leadership": [], "miniteam": []})
            ent[key] = _block_rows(ws, cs, ce)

    collect(lead_ws, "leadership")
    collect(mini_ws, "miniteam")
    wb.close()
    return [(months[k]["label"], months[k]["leadership"], months[k]["miniteam"])
            for k in sorted(months)]


def map_status(s: str) -> str:
    """Map a workbook status cell to an engine status code."""
    s = (s or "").strip().lower()
    if not s:
        return "Pending"
    if s.startswith("done") or s == "completed":
        return "Done"
    if "rescop" in s or "re-scop" in s:
        return "Rescoped"
    if "risk" in s:
        return "Atrisk"
    if s in ("ip", "wip") or "progress" in s or "ongoing" in s:
        return "Partial"
    if s.startswith("p"):          # 'P' / 'Planned' / 'Pending'
        return "Pending"
    return "Pending"


def build_cycles(structured) -> dict:
    """Build the engine dataset {months, cycles} from a structured parse.

    Each month's priorities come from the leadership memo rows; PIC(s) and
    break-down tasks are merged from the mini-team rows matched by priority
    text. The status code is taken from the leadership row (falling back to a
    mini-team row)."""
    months, cycles = [], {}
    for label, lead, mini in structured:
        mini_by = {}
        for row in mini:
            mini_by.setdefault(_norm(_field(row, "priorit")), []).append(row)
        prios = []
        for row in lead:
            title = _field(row, "priorit")
            if not title:
                continue
            typ = _field(row, "type")
            status_raw = _field(row, "status")
            pics, bds = [], []
            for mr in mini_by.get(_norm(title), []):
                pic = _field(mr, "pic")
                bd = _field(mr, "break")
                if pic and pic not in pics:
                    pics.append(pic)
                if bd:
                    bds.append(bd)
                if not status_raw:
                    status_raw = _field(mr, "status")
            prios.append({
                "title": title,
                "type": "Carry-over" if "carry" in typ.lower() else "New",
                "s": map_status(status_raw),
                "pic": "; ".join(pics) if pics else "Not specified",
                "breakdowns": bds,
            })
        # Mini team memo rows kept verbatim for the carry-forward tracker table
        # (Type of task / Top 3 Priorities / Status / PIC / Break-down Task).
        mini_rows = []
        for row in mini:
            pr = _field(row, "priorit")
            if not pr:
                continue
            typ = _field(row, "type")
            mini_rows.append({
                "type": "Carry-over" if "carry" in typ.lower() else "New",
                "task": pr,
                "s": map_status(_field(row, "status")),
                "pic": _field(row, "pic") or "Not specified",
                "breakdown": _field(row, "break"),
            })
        months.append(label)
        cycles[label] = {"priorities": prios, "miniteam": mini_rows}
    return {"months": months, "cycles": cycles}


def _client():
    key = os.getenv("LLM_API_KEY")
    if not key:
        raise RuntimeError("LLM_API_KEY is not set — configure the LLM provider "
                           "(see /agentbase-llm) before using upload extraction.")
    base = os.getenv("LLM_BASE_URL",
                     "https://maas-llm-aiplatform-hcm.api.vngcloud.vn/v1")
    return OpenAI(api_key=key, base_url=base)


def _commitments_block(data: dict) -> str:
    lines = []
    for c in data["commitments"]:
        bucket = data["buckets"][c["bucket"]]
        lines.append(f'{c["id"]} [{c["code"]}] ({bucket}) owner={c["owner"]}: '
                     f'{c["title"]}')
    return "\n".join(lines)


def _open_threads_block(data: dict) -> str:
    """Threads that are still open at the latest existing month."""
    months = data["months"]
    last = months[-1] if months else None
    lines = []
    for t in data["tracker"]:
        last_status = t["hist"].get(last) if last else None
        if last and last_status in (None, "Done", "Rescoped"):
            continue  # closed or not yet open
        lines.append(f'{t["id"]} (link={t["link"]}, pic={t["pic"]}): '
                     f'{t["task"]} — last={last_status}; '
                     f'next-check: {t.get("next") or ""}')
    return "\n".join(lines) or "(none — this may be the first month)"


def _build_prompt(month: str, memos: dict, data: dict,
                  rolling_text: str = "") -> str:
    memo_block = "\n\n".join(
        f"===== {name} =====\n{text}" for name, text in memos.items())
    rolling_block = (rolling_text.strip()
                     or "(no rolling status file provided this month)")
    return f"""You are an analyst extracting a monthly execution cycle for "{month}".

Map the memos below onto this FIXED commitment framework (do not invent new
commitment codes):
{_commitments_block(data)}

Status values (use EXACTLY one of these codes): {", ".join(sorted(VALID_STATUS))}.
{STATUS_HELP}

Currently OPEN carry-forward threads (continue their story this month):
{_open_threads_block(data)}

ROLLING STATUS (carry-forward tracker as the user maintains it, from earlier
months up to {month} — use it as the authoritative prior state when deciding
how each open thread has moved this month):
{rolling_block}

MEMOS FOR {month} (sheet (i) Leadership memo, sheet (ii) Mini team memo):
{memo_block}

Return ONLY a JSON object (no markdown fences) with this exact shape:
{{
  "status": {{
    "C1": {{"s": "<status code>", "pic": "<PIC exactly as written, or 'Not specified'>", "ev": "<short exact quote from a memo, or null>"}},
    ...one entry for every commitment C1..C{len(data['commitments'])}...
  }},
  "tracker_updates": [
    {{"id": "<existing CF-xxx id>", "s": "<status code>", "ev": "<exact quote>"}}
    ...one entry for EVERY currently-open thread listed above...
  ],
  "new_threads": [
    {{"task": "<short task>", "link": "<commitment id C1..C{len(data['commitments'])}>", "pic": "<PIC as written>", "s": "<status code>", "ev": "<exact quote>", "close": "<close condition>", "next": "<decision question for next cycle>"}}
    ...only for genuinely NEW unresolved items not covered by an open thread; [] if none...
  ]
}}

Rules: quote evidence verbatim from the memos (never paraphrase into a claim);
if a commitment has no supporting evidence set ev=null and use status Missing
(leadership side) or Uncovered (no execution memo covers it); never default a
PIC — copy it exactly as written. Output must be valid JSON."""


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.lstrip().lower().startswith("json"):
            text = text.lstrip()[4:]
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("LLM did not return JSON")
    candidate = text[start:end + 1]
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        # tolerate the two most common LLM slips: trailing commas before a
        # closing brace/bracket, and stray control characters in strings.
        repaired = re.sub(r",(\s*[}\]])", r"\1", candidate)
        repaired = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", repaired)
        return json.loads(repaired)


def _coerce_status(s: str) -> str:
    s = (s or "").strip().capitalize()
    aliases = {"At-risk": "Atrisk", "Atrisk": "Atrisk", "Re-scoped": "Rescoped",
               "Rescoped": "Rescoped"}
    s = aliases.get(s, s)
    return s if s in VALID_STATUS else "Pending"


def extract_and_merge(month: str, memos: dict, data: dict,
                      rolling_text: str = "") -> dict:
    """Call the LLM, validate, and merge a new month into `data` (in place).
    `memos` is {sheet label: text} from the month's memo workbook; `rolling_text`
    is the uploaded rolling-status file as text (optional). Returns a small
    summary dict. Raises on hard errors (bad LLM output etc)."""
    if month in data["months"]:
        raise ValueError(f"Month '{month}' already exists in the dataset. "
                         "Use a new month label or remove it first.")
    model = os.getenv("LLM_MODEL", "minimax/minimax-m2.5")
    client = _client()
    prompt = _build_prompt(month, memos, data, rolling_text)
    messages = [
        {"role": "system", "content": "You extract structured execution "
         "cycles from business memos and output strict JSON only. Never include "
         "trailing commas; every key and string must use double quotes."},
        {"role": "user", "content": prompt},
    ]
    # The model occasionally emits slightly malformed JSON; retry a couple of
    # times (parsing already repairs common slips) before giving up.
    out = None
    last_err = None
    for attempt in range(3):
        resp = client.chat.completions.create(
            model=model, temperature=0, messages=messages)
        try:
            out = _parse_json(resp.choices[0].message.content)
            break
        except (ValueError, json.JSONDecodeError) as exc:
            last_err = exc
    if out is None:
        raise ValueError(f"LLM returned unparseable JSON for {month} after "
                         f"3 attempts: {last_err}")

    # ---- merge per-commitment status ----
    cids = [c["id"] for c in data["commitments"]]
    month_status = {}
    raw_status = out.get("status", {})
    for cid in cids:
        d = raw_status.get(cid, {}) or {}
        s = _coerce_status(d.get("s"))
        ev = d.get("ev")
        if isinstance(ev, str) and not ev.strip():
            ev = None
        month_status[cid] = {"s": s, "pic": d.get("pic") or "Not specified",
                             "ev": ev}
    data["status"][month] = month_status
    data["months"].append(month)

    # ---- extend existing tracker threads ----
    by_id = {t["id"]: t for t in data["tracker"]}
    updated = 0
    for upd in out.get("tracker_updates", []) or []:
        t = by_id.get(upd.get("id"))
        if not t:
            continue
        t["hist"][month] = _coerce_status(upd.get("s"))
        # Always keep an evidence entry for every history month so downstream
        # rendering (engine.carry_forward) never hits a missing key.
        t["ev"][month] = upd.get("ev") or ""
        updated += 1

    # ---- open new threads ----
    existing_nums = [int(t["id"].split("-")[1]) for t in data["tracker"]
                     if t["id"].startswith("CF-")]
    next_num = (max(existing_nums) + 1) if existing_nums else 1
    new_count = 0
    for nt in out.get("new_threads", []) or []:
        link = nt.get("link")
        if link not in cids:
            continue
        cf_id = f"CF-{next_num:03d}"
        next_num += 1
        data["tracker"].append({
            "id": cf_id, "task": nt.get("task") or "Untitled", "link": link,
            "pic": nt.get("pic") or "Not specified", "orig": month,
            "hist": {month: _coerce_status(nt.get("s"))},
            "ev": {month: nt.get("ev") or ""},
            "close": nt.get("close") or "Done when resolved",
            "next": nt.get("next") or "What is the next decision needed?",
        })
        new_count += 1

    return {"month": month, "model": model,
            "commitments_scored": len(month_status),
            "threads_updated": updated, "new_threads": new_count}


def rebuild_from_blocks(blocks, data: dict) -> dict:
    """Rebuild the whole cycle dataset (in place) from a rolling workbook's
    month blocks. Keeps the fixed framework (`buckets`, `commitments`) but
    resets `months`, `status` and `tracker`, then runs the LLM extraction for
    each month in chronological order so the carry-forward tracker accumulates
    across months. Returns a summary covering every month imported."""
    if not blocks:
        raise ValueError("no month blocks found in the workbook")
    data["months"] = []
    data["status"] = {}
    data["tracker"] = []
    per_month = []
    for label, memos in blocks:
        summary = extract_and_merge(label, memos, data)
        per_month.append(summary)
    return {
        "months": [s["month"] for s in per_month],
        "model": per_month[-1]["model"] if per_month else None,
        "commitments_scored": per_month[-1]["commitments_scored"] if per_month else 0,
        "threads_total": len(data["tracker"]),
        "per_month": per_month,
    }


def remove_month(month: str, data: dict) -> dict:
    """Remove a month from the dataset (in place): drop it from `months` and
    `status`, strip it from every tracker thread's append-only history, drop
    threads left with no history, and re-base any thread whose origin month was
    removed. After this the month can be re-uploaded fresh."""
    if month not in data["months"]:
        raise ValueError(f"Month '{month}' is not in the dataset.")
    data["months"].remove(month)
    data["status"].pop(month, None)
    kept = []
    for t in data["tracker"]:
        t["hist"].pop(month, None)
        t["ev"].pop(month, None)
        if not t["hist"]:
            continue  # no remaining history → thread disappears with the month
        if t.get("orig") == month or t.get("orig") not in data["months"]:
            t["orig"] = next((m for m in data["months"] if m in t["hist"]), None)
            if t["orig"] is None:
                continue
        kept.append(t)
    data["tracker"] = kept
    return {"month": month, "remaining_months": list(data["months"]),
            "threads": len(kept)}
