# AI Memo Intelligence & MoM Carry-forward Tracker

Demo agent for GreenNode **Claw-a-thon 2026**. Each month you drop a Leadership
memo + the team's execution memos into a folder and run the agent. It reads both
sides, scores the cycle, maps bottom-up execution gaps to top-down commitments,
backs every status with an exact memo quote, and maintains a month-over-month
carry-forward tracker so **nothing falls through the cracks** — unresolved items
age across cycles and auto-escalate.

Runs on real data: `Data to upload/Memo conso_{Mar,Apr,May}` 2026.

## How to run it →  see [RUN_GUIDE.md](RUN_GUIDE.md)

Short version: drop the month's files in `Data to upload/Memo conso_<Month>/`,
say **"run <month>"**, and the dashboard + exec summary refresh.

## Use case (100–200 words)

Leadership publishes a monthly memo of priorities and commitments; the retail
execution team reports per PIC. Reconciling the two and tracking unresolved items
across months is manual, slow, and error-prone — tasks quietly stall and no one
notices until it's too late. This agent reads both memos and produces one scored
intelligence report: a 0–10 cycle health score, a commitment scoreboard with
trend vs the previous month, the Top-3 decisions leadership must make, and a RAG
board where every status is backed by an exact memo quote (so nothing is
invented). It then maintains a carry-forward tracker: each unresolved item is
linked to the affected leadership commitment, owned by the correct PIC, and
carried forward with an append-only history until it is Done, Cancelled, or
Re-scoped. Items open three or more cycles — or flagged at-risk — escalate
automatically. The result: faster reviews, full traceability, and no dropped
commitments.

## What the demo data shows (Mar → Apr → May 2026)

A real quarter-long arc for Retail PayLater/BNPL:

- **Mar (1.2/10, no baseline)** — BNPL launching; GTM model fragmented; CVS
  lagging; one commitment has *missing evidence*, one has *no execution coverage*.
- **Apr (3.8/10, ▲2.6)** — mass BAU rollout **Done** (12 KKAs, ~72.6% FS); FS KPI
  baseline study *pending*; competitor pressure building.
- **May (5.6/10, ▲1.8)** — re-heat **Done**, investment approach **Done**, but two
  incidents + MoMo poaching MC M (72.6% of TPV) push **5 items to escalate**.
  CVS, MoMo defense, and the FS KPI baseline have now been open 3 cycles / are
  at-risk and become the **Top-3 Decisions**.

## Repository layout

```
memo-intelligence-agent/
├── RUN_GUIDE.md       how the monthly flow works
├── agent/             deployable GreenNode AgentBase agent (Custom framework)
│   ├── main.py            /invocations (?{"month":"May"}) + /health
│   ├── engine.py          R1 + R2 logic; reads data/cycles.json (month-agnostic)
│   ├── requirements.txt, Dockerfile, .env.example, .greennode.json
│   └── README.md
├── tools/
│   ├── read_memos.py      dump a month folder's memo text (ingest helper)
│   └── build_site.py      regenerate dashboard + exec summaries from cycles.json
├── data/
│   ├── cycles.json        single source of truth (months, commitments, status, tracker)
│   └── sample_output.json the agent's R1+R2 output for all months
├── web/
│   └── index.html         interactive dashboard (Mar/Apr/May selector)
└── reports/
    └── 2026-0X_<Month>_exec_summary.md   written R1 summary per month
```

## Try it now

- **Visual**: open `web/index.html`, toggle Mar → Apr → May.
- **Agent**: see `agent/README.md` to run locally or deploy to AgentBase.

Built on the Vy-V2 backbone (R1 pyramid, R2 carry-forward tracker, quantified
scoring, aging+escalation, evidence quotes, edge-case hardening, AgentBase Memory
persistence) — see `Claw a thon_Backbone_Vyhtl update.xlsx`, sheet **Vy-V2**.
