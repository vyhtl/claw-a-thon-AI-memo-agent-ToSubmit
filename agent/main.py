"""AI Memo Intelligence & MoM Carry-forward Tracker — GreenNode AgentBase agent.

Custom-framework agent. Reads the cycle dataset (data/cycles.json) produced from
the monthly memo folders and returns the full R1 + R2 intelligence.

  POST /invocations  body {"month": "May"}  -> R1 + R2 for that month
                     body {}                 -> latest month
                     body {"list": true}     -> available months
  GET  /health       -> 200 HEALTHY
  GET  /             -> live dashboard (ui.html)
  GET  /upload       -> upload UI (upload.html)
  POST /ingest       -> multipart {month, memo.xlsx (2 sheets: leadership +
                        mini team), rolling.xlsx (optional carry-forward
                        status)} -> LLM extraction, appends the month to
                        cycles.json (see extract.py)

Production note: the cycle dataset is built from the uploaded memo .xlsx files.
The autonomous path (POST /ingest) runs LLM extraction via the GreenNode AIP
endpoint; the offline equivalent is encoded in tools/build_data.py. For durable
persistence across restarts, mount data/ as a volume locally, or persist the R2
tracker in AgentBase Memory (keyed by Carry-forward ID). See README / RUN_GUIDE.
"""
import asyncio
import json
import os
import uuid
from datetime import datetime

from dotenv import load_dotenv
from greennode_agentbase import (
    GreenNodeAgentBaseApp,
    RequestContext,
    PingStatus,
)
from starlette.requests import Request
from starlette.responses import HTMLResponse, PlainTextResponse, JSONResponse
from starlette.middleware.cors import CORSMiddleware

import engine
from engine import memo_intelligence, available_months

load_dotenv()

app = GreenNodeAgentBaseApp()

# Allow the dashboard to call the API when it is opened from a different origin
# (e.g. file:// preview, or web/ served on another port). When served from the
# agent itself (GET /) it is same-origin and this is a no-op.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_HERE = os.path.dirname(__file__)


def _serve(filename):
    def handler(request: Request):
        try:
            with open(os.path.join(_HERE, filename), encoding="utf-8") as f:
                return HTMLResponse(f.read())
        except FileNotFoundError:
            return PlainTextResponse(f"{filename} not found in image",
                                     status_code=500)
    return handler


app.add_route("/", _serve("ui.html"), methods=["GET"])
app.add_route("/ui", _serve("ui.html"), methods=["GET"])
app.add_route("/upload", _serve("upload.html"), methods=["GET"])


# In-memory progress for rolling (multi-month) ingest jobs. A rolling workbook
# runs one LLM extraction per month, which can exceed the endpoint's request
# timeout — so /ingest returns immediately with a job_id and the work runs in
# the background; the UI polls /ingest_status. (Single worker per replica, so
# this dict is authoritative; the dataset file is the durable result.)
INGEST_JOBS = {}


async def _run_rolling_ingest(job_id, blocks, path):
    """Background task: rebuild the dataset from a rolling workbook's month
    blocks, one LLM extraction per month, writing once at the end."""
    from extract import extract_and_merge
    loop = asyncio.get_event_loop()
    job = INGEST_JOBS[job_id]
    job.setdefault("errors", [])
    try:
        with open(path, encoding="utf-8") as fp:
            data = json.load(fp)
        # Start a fresh dataset from the fixed framework; the uploaded rolling
        # workbook is the full source of truth for months/status/tracker.
        data["months"] = []
        data["status"] = {}
        data["tracker"] = []
        for label, memos in blocks:
            try:
                await loop.run_in_executor(
                    None, lambda l=label, m=memos: extract_and_merge(l, m, data))
            except Exception as exc:
                # A single flaky month must not discard the whole import — log
                # it and keep going so the other months still land.
                job["errors"].append({"month": label, "error": str(exc)})
            # Persist progress after every month so partial results survive a
            # later failure and the dashboard updates as it goes.
            with open(path, "w", encoding="utf-8") as fp:
                json.dump(data, fp, ensure_ascii=False, indent=2)
            job["done"] += 1
            job["months"] = list(data["months"])
            job["threads_total"] = len(data["tracker"])
        if not data["months"]:
            job["state"] = "error"
            job["error"] = ("no month could be extracted; "
                            + "; ".join(e["error"] for e in job["errors"]))
        else:
            job["state"] = "done"
    except Exception as exc:  # unexpected hard failure (file IO, etc.)
        job["state"] = "error"
        job["error"] = str(exc)


async def ingest_status(request: Request):
    """Poll the progress of a rolling ingest job started by /ingest."""
    jid = request.query_params.get("id", "")
    job = INGEST_JOBS.get(jid)
    if not job:
        return JSONResponse({"status": "error", "error": "unknown job id"},
                            status_code=404)
    return JSONResponse({"status": "success", **job})


async def ingest(request: Request):
    """Upload the rolling memo workbook -> parse every month directly into the
    dashboard dataset (no LLM). Multipart form: `memo` (.xlsx, required) with
    two sheets (Leadership + Mini team), each laying months out as column
    blocks (month date in row 2). Rebuilds the whole dataset from the file."""
    from extract import parse_workbook_structured, build_cycles

    try:
        form = await request.form()
    except Exception as exc:
        return JSONResponse({"status": "error",
                             "error": f"bad multipart form: {exc}"},
                            status_code=400)

    memo_file = form.get("memo")
    name = getattr(memo_file, "filename", None)
    if not name:
        return JSONResponse(
            {"status": "error",
             "error": "memo workbook is required (.xlsx with a Leadership "
                      "memo sheet and a Mini team memo sheet)"},
            status_code=400)
    if not name.lower().endswith(".xlsx"):
        return JSONResponse({"status": "error",
                             "error": f"'{name}' is not an .xlsx file"},
                            status_code=400)

    try:
        memo_bytes = await memo_file.read()
        structured = parse_workbook_structured(memo_bytes)
    except Exception as exc:
        return JSONResponse({"status": "error",
                             "error": f"cannot read workbook {name}: {exc}"},
                            status_code=400)
    if not structured:
        return JSONResponse(
            {"status": "error",
             "error": "no month blocks found — each month needs a date in "
                      "row 2 of its column block (the rolling layout)"},
            status_code=400)

    dataset = build_cycles(structured)
    path = engine.DATA_PATH
    try:
        with open(path, "w", encoding="utf-8") as fp:
            json.dump(dataset, fp, ensure_ascii=False, indent=2)
    except Exception as exc:
        return JSONResponse({"status": "error", "error": str(exc)},
                            status_code=400)

    latest = dataset["months"][-1]
    report = memo_intelligence(latest)
    sheets = ["Leadership memo"]
    if any(mini for _, _, mini in structured):
        sheets.append("Mini team memo")
    summary = {
        "months": dataset["months"],
        "model": "deterministic (parsed from workbook, no LLM)",
        "commitments_scored": len(dataset["cycles"][latest]["priorities"]),
        "threads_total": len(report["R2_carry_forward_tracker"]),
    }
    return JSONResponse({"status": "success",
                         "mode": "rolling",
                         "files": [name],
                         "months": dataset["months"],
                         "sheets": sheets,
                         "summary": summary,
                         "report": report})


app.add_route("/ingest", ingest, methods=["POST"])
app.add_route("/ingest_status", ingest_status, methods=["GET"])


async def remove(request: Request):
    """Remove a single month from the cycle dataset. JSON body: {"month": "May"}.
    Re-upload the workbook to bring it back."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    month = (body.get("month") or "").strip()
    if not month:
        return JSONResponse({"status": "error", "error": "month is required"},
                            status_code=400)
    path = engine.DATA_PATH
    try:
        with open(path, encoding="utf-8") as fp:
            data = json.load(fp)
        if month not in data.get("months", []):
            raise ValueError(f"Month '{month}' is not in the dataset.")
        data["months"] = [m for m in data["months"] if m != month]
        data.get("cycles", {}).pop(month, None)
        with open(path, "w", encoding="utf-8") as fp:
            json.dump(data, fp, ensure_ascii=False, indent=2)
    except Exception as exc:
        return JSONResponse({"status": "error", "error": str(exc)},
                            status_code=400)
    return JSONResponse({"status": "success",
                         "remaining_months": data["months"]})


app.add_route("/remove", remove, methods=["POST"])


async def clear(request: Request):
    """Clear ALL cycle data: wipe every month and its priorities. Use this to
    start over before re-uploading a workbook."""
    path = engine.DATA_PATH
    try:
        with open(path, encoding="utf-8") as fp:
            data = json.load(fp)
        removed = list(data.get("months", []))
        data["months"] = []
        data["cycles"] = {}
        with open(path, "w", encoding="utf-8") as fp:
            json.dump(data, fp, ensure_ascii=False, indent=2)
    except Exception as exc:
        return JSONResponse({"status": "error", "error": str(exc)},
                            status_code=400)
    return JSONResponse({"status": "success", "cleared_months": removed,
                         "months": []})


app.add_route("/clear", clear, methods=["POST"])


@app.entrypoint
def handler(payload: dict, context: RequestContext) -> dict:
    payload = payload or {}
    months = available_months()
    if payload.get("list"):
        return {"status": "success", "available_months": months}
    if not months:
        return {"status": "error", "available_months": [],
                "error": "no data yet — upload a workbook on /upload"}
    month = payload.get("month", months[-1])
    try:
        result = memo_intelligence(month)
    except ValueError as exc:
        return {"status": "error", "error": str(exc), "available_months": months}
    return {
        "status": "success",
        "generated_at": datetime.now().isoformat(),
        "session_id": context.session_id,
        **result,
    }


@app.ping
def health_check() -> PingStatus:
    return PingStatus.HEALTHY


if __name__ == "__main__":
    app.run(port=8080, host="0.0.0.0")
