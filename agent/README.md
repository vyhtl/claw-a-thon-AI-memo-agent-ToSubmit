# memo-intelligence-agent (agent/)

The deployable **GreenNode AgentBase** agent (Custom framework). It reads the
cycle dataset built from the monthly memo folders (`../data/cycles.json`) and
returns the full R1 + R2 intelligence. The visual layer is `../web/index.html`;
the monthly workflow is in `../RUN_GUIDE.md`.

## API

`POST /invocations`

| body | returns |
|---|---|
| `{"month": "May"}` | R1 + R2 for that month |
| `{}` | latest month |
| `{"list": true}` | available months |

`GET /health` → 200 HEALTHY

R1 = health score + trend, scoreboard, Top-3 decisions, executive answer, RAG
board (with evidence quotes), coverage gaps. R2 = carry-forward tracker with
`cycles_open`, `escalated`, append-only `history`, evidence, close condition.

Escalation rule: open **≥ 3 cycles** OR **At-risk** → flagged into Top-3.

## Run locally

```bash
python3 -m venv venv && source venv/bin/activate   # Windows: python -m venv venv; venv\Scripts\Activate.ps1
pip install -r requirements.txt
python3 main.py
```

```bash
curl -X POST http://127.0.0.1:8080/invocations -H "Content-Type: application/json" -d '{"month":"May"}'
curl http://127.0.0.1:8080/health
```

Inspect the engine without the SDK:

```bash
CYCLES_PATH=../data/cycles.json python3 engine.py
```

## Deploy to AgentBase Runtime

Use the AgentBase skills/wizard: `/agentbase-wizard` (full lifecycle) or
`/agentbase-deploy`. Set the endpoint to **PUBLIC** for the Claw-a-thon test link.

## From demo to production

1. **Extraction** — the demo builds `cycles.json` from the memos in Cowork. For a
   fully autonomous agent, replace this with an LLM call (configure via
   `/agentbase-llm` + `LLM_*` env vars) that parses raw memo text into the same
   schema.
2. **Persistence** — store the R2 tracker in the **AgentBase Memory** module
   keyed by Carry-forward ID, so each cycle recalls the prior tracker
   automatically. Use `/agentbase-memory`.

## Files

- `main.py` — AgentBase entrypoint
- `engine.py` — R1 + R2 logic, reads `CYCLES_PATH` (default `../data/cycles.json`)
- `requirements.txt`, `Dockerfile`, `.env.example`, `.greennode.json`
