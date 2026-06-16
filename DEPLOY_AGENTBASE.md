# Deploy to GreenNode AgentBase

Run this on **your own machine** (Docker Desktop running + the IAM account BTC
emailed your team). This agent needs **no LLM key and no env vars**, so the
deploy is the short path. Build context is the `agent/` folder (Dockerfile +
bundled `data/cycles.json` live there).

---

## ✅ Live deployment (current)

Already deployed to a PUBLIC runtime. The endpoint serves **both** the API and
the live dashboard at `GET /`.

| | |
|---|---|
| **Agent Endpoint** | `https://endpoint-191f7e32-3757-4f9f-b6dc-9b26ef2eb0b5.agentbase-runtime.aiplatform.vngcloud.vn` |
| Runtime name | `memo-intelligence-agent` |
| Runtime ID | `runtime-cc00897a-7142-4021-a962-dcd6ad6b7d24` |
| Flavor | `runtime-s2-general-2x4` (PUBLIC) |
| Registry | `vcr.vngcloud.vn/111480-abp111820` (managed CR) |

Open the endpoint URL in a browser to see the dashboard, or:
```powershell
curl https://endpoint-191f7e32-3757-4f9f-b6dc-9b26ef2eb0b5.agentbase-runtime.aiplatform.vngcloud.vn/health
```

> **Prereq on this machine:** the skill scripts need `jq` (installed via
> `winget install jqlang.jq`). If `jq` isn't on PATH in a fresh shell, prepend
> its WinGet package folder before running the scripts.

---

## Route A — let the AgentBase skill do it (recommended)

In your local Claude Code / Cowork session, from inside the `agent/` folder:

1. **Set IAM credentials** once (so the skill can call the platform). Edit
   `agent/.greennode.json`:
   ```json
   { "client_id": "<YOUR_CLIENT_ID>", "client_secret": "<YOUR_CLIENT_SECRET>", "agent_identity": "" }
   ```
   (values from the BTC email). `.gitignore` already excludes this file.

2. Run the deploy skill: **`/agentbase-deploy`** and answer:
   - Registry: **AgentBase managed CR** (recommended)
   - Env file: **none**
   - Network mode: **PUBLIC**
   - Flavor: **runtime-s2-general-2x4** (2 CPU / 4 GB — smallest PUBLIC flavor
     available; the old `1x1-general` no longer exists)
   - Runtime name: **memo-intelligence-agent**
   - Build platform: **linux/amd64**

   It builds the image, pushes to the managed CR, creates the runtime, waits for
   ACTIVE, and prints the **public endpoint URL**.

---

## Route B — manual (full control)

From the `agent/` folder, Docker Desktop running:

```powershell
# 0. credentials (PowerShell, current session)
$env:GREENNODE_CLIENT_ID="<YOUR_CLIENT_ID>"
$env:GREENNODE_CLIENT_SECRET="<YOUR_CLIENT_SECRET>"

# 1. managed Container Registry: read repo + docker login
#    (our repo is 111480-abp111820 on vcr.vngcloud.vn — confirm with `repo get`)
bash .claude/skills/agentbase/scripts/cr.sh repo get          # note registryUrl + repo name
bash .claude/skills/agentbase/scripts/cr.sh credentials docker-login

# 2. build + push  (use the registryUrl/repo from step 1)
docker build --platform linux/amd64 -t vcr.vngcloud.vn/111480-abp111820/memo-intelligence-agent:v1 .
docker push vcr.vngcloud.vn/111480-abp111820/memo-intelligence-agent:v1

# 3. create the runtime (PUBLIC, managed-CR auth)
bash .claude/skills/agentbase/scripts/runtime.sh create \
  --name memo-intelligence-agent \
  --image vcr.vngcloud.vn/111480-abp111820/memo-intelligence-agent:v1 \
  --flavor runtime-s2-general-2x4 \
  --from-cr \
  --network-mode PUBLIC \
  --min-replicas 1 --max-replicas 1 --cpu-scale 50 --mem-scale 50

# 4. get the endpoint URL + test
bash .claude/skills/agentbase/scripts/runtime.sh endpoints list <RUNTIME_ID>
curl <ENDPOINT_URL>/health
curl -X POST <ENDPOINT_URL>/invocations -H "Content-Type: application/json" -d "{\"month\":\"May\"}"
```

The `DEFAULT` endpoint is PUBLIC — that URL is your **Agent Endpoint** for the
Claw-a-thon submission. Paste it on the submission form.

---

## After deploy

- Monitor / debug: **`/agentbase-monitor`** (logs, metrics).
- Redeploy after a new month: rebuild the image (it re-bundles the latest
  `data/cycles.json`), push a new tag, then update the existing runtime:
  ```powershell
  docker build --platform linux/amd64 -t vcr.vngcloud.vn/111480-abp111820/memo-intelligence-agent:v2 .
  docker push vcr.vngcloud.vn/111480-abp111820/memo-intelligence-agent:v2
  bash .claude/skills/agentbase/scripts/runtime.sh update runtime-cc00897a-7142-4021-a962-dcd6ad6b7d24 `
    --image vcr.vngcloud.vn/111480-abp111820/memo-intelligence-agent:v2 --from-cr
  ```
- Console: https://aiplatform.console.vngcloud.vn/agent-runtime?tab=runtime

## Reminders

- Do **not** put `GREENNODE_*` vars in any env file — the runtime injects them.
- This agent serves the **API** *and* the live dashboard at `GET /` — the
  deployed endpoint URL opens the dashboard directly in a browser (no local
  hosting needed). `web/index.html` remains a static offline copy.
- The contest only *optionally* requires an endpoint; the GitHub repo + 2–3 min
  video + use-case text are the mandatory items.
