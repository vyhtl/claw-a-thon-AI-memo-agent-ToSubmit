# RUN GUIDE — monthly flow

This agent runs once per memo cycle. You upload a month's two Excel files; the
outputs (dashboard + exec summary) refresh, with unresolved items carried
forward and aged automatically.

## 1. Upload the month's files

Each month you upload **two `.xlsx` files** (via the agent's `/upload` page — see
the box below — or by dropping them in a `Memo conso_<Month>` folder for the
offline Cowork flow):

- **Memo workbook** (required) — one `.xlsx` with **two sheets**:
  1. **Leadership memo** (the sheet whose name contains "lead"), and
  2. **Mini team memo** (the other sheet — the execution side, PICs DUCDM3 /
     DanCC / TRANGNTT27 / TRUCVLT).
- **Rolling status** (optional) — one `.xlsx` carrying the **carry-forward
  status from earlier months up to this month**. It is passed to the LLM as the
  authoritative prior tracker state so each open thread continues correctly.

```
Data to upload/
  Memo conso_Mar/   ← done
  Memo conso_Apr/   ← done
  Memo conso_May/   ← done
  Memo conso_Jun/   ← drop next month's memo workbook + rolling status here
```

> Upload via the web UI: open **`http://localhost:8080/upload`** (or the deployed
> agent's URL), drop the **memo workbook** into the 📗 slot and the **rolling
> status** into the 📊 slot, set the month label, and click **Upload & extract**.
> Extraction runs through the configured LLM and the dashboard refreshes.

> OneDrive tip: right-click the folder → **Always keep on this device** so the
> files are readable (otherwise they stay cloud-only and can't be opened).

## 2. Say "run <month>"

Tell the assistant, e.g. **"run June"**. It will:

1. Read the month's **memo workbook** (Leadership + Mini team sheets) and the
   **rolling status** file (via `tools/read_memos.py` offline, or `/ingest` on
   the deployed agent).
2. Extract the month's commitment + execution status, with an **evidence quote**
   for each status (no quote → flagged *Missing evidence*), using the rolling
   status as the prior carry-forward state.
3. Append the month to `data/cycles.json`:
   - add the new month to `months` and `status`;
   - for each existing carry-forward thread, append the new month to its
     **append-only** `hist` (never overwrite history);
   - de-duplicate against existing threads by `(task + linked commitment + PIC)`
     so a re-worded task doesn't create a new row;
   - open new threads for newly unresolved items.
4. Run `tools/build_site.py` to regenerate the **dashboard** (`web/index.html`)
   and the **exec summaries** (`reports/`).

Escalation is automatic: any thread open **≥ 3 cycles** or currently **At-risk**
is flagged and pushed into the month's **Top-3 Decisions**.

## 3. Outputs for the demo video

- `web/index.html` — interactive dashboard; the month toggle now includes the
  new month. The carry-forward tracker shows aging bars and ESCALATE flags.
- `reports/<YYYY-MM>_<Month>_exec_summary.md` — written R1 summary for voiceover.

## Producing the contest video

1. Open `web/index.html`. Walk the month toggle in order (Mar → Apr → May → …)
   so the health score and carry-forward aging visibly build.
2. Narrate from the matching `reports/*.md` exec summary.
3. Show one thread aging across three months into an **ESCALATE** flag and into
   the Top-3 Decisions (e.g. CVS PayLater onboarding).
4. Point out the evidence quotes (trust) and a coverage gap / missing-evidence
   flag (honesty — the agent never invents).

## Re-running / fixing a month

If you correct a memo, just say "re-run <month>"; the assistant updates that
month's entry in `cycles.json` and rebuilds. History for other months is
untouched.

## Notes

- `data/cycles.json` is the single source of truth. The agent (`agent/main.py`)
  and the dashboard both read it, so they never disagree.
- In the deployed AgentBase agent, step 2's extraction is an LLM call and the
  tracker persists in **AgentBase Memory** keyed by Carry-forward ID.
