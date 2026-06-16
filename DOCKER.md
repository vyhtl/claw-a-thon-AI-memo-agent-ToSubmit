# Run the agent on Docker

The Docker image runs the **agent API** (`/invocations`, `/health`). The
dashboard (`web/index.html`) is a static file you open in a browser separately.

> Run these on your own machine where Docker Desktop is installed. Make sure
> Docker Desktop is started (whale icon) before building.

## 1. Build

PowerShell or CMD:

```powershell
cd "C:\Users\LAP60604-local\OneDrive - VNG Corporation\Desktop\[Claw-a-thon] Clawver Minds\memo-intelligence-agent\agent"
docker build -t memo-intelligence-agent .
```

## 2. Run

```powershell
docker run --rm -p 8080:8080 memo-intelligence-agent
```

The agent is now at `http://localhost:8080`. Leave this window open.

## 3. Test (open a second terminal)

Health check:

```powershell
curl http://localhost:8080/health
```

Get the May report (PowerShell):

```powershell
Invoke-RestMethod -Uri http://localhost:8080/invocations -Method Post -ContentType "application/json" -Body '{"month":"May"}'
```

Get the May report (CMD / curl):

```cmd
curl -X POST http://localhost:8080/invocations -H "Content-Type: application/json" -d "{\"month\":\"May\"}"
```

Other bodies: `{"month":"Mar"}`, `{"month":"Apr"}`, `{}` (latest), `{"list":true}`.

## 4. Stop

Press `Ctrl+C` in the run window (the `--rm` flag auto-removes the container).

## Refreshing data from the `datasource/` folder

The memos live in `datasource/Memo conso_<Month>/`. To rebuild the agent's data
from them, run the refresh tool inside Docker (no Python needed on the host):

```powershell
$proj = "C:\Users\LAP60604-local\OneDrive - VNG Corporation\Desktop\clawathon"
docker run --rm -v "${proj}:/work" -w /work python:3.13-slim `
  sh -c "pip install -q openpyxl && python tools/refresh.py"
```

It reads every `.xlsx` in each month folder, then rewrites `data/cycles.json`
and `agent/data/cycles.json`.

To make the running agent serve fresh data **without rebuilding the image**,
start it with the data folder mounted (the engine reads the file on every
request, so a refresh shows up immediately — just re-load the dashboard):

```powershell
docker run -d --name memo-agent -p 8080:8080 -v "${proj}\data:/app/data" memo-intelligence-agent
```

Without the mount, the image uses its bundled snapshot — rebuild (step 1) to
refresh it. The structured extraction (xlsx → commitments/status/evidence) is
encoded in `tools/build_data.py`; adding a brand-new month folder is flagged by
`refresh.py` as needing that extraction step.

## Notes / troubleshooting

- "Cannot connect to the Docker daemon" → Docker Desktop isn't running. Start it
  and wait for the whale icon to go steady.
- Port 8080 busy → run with a different host port, e.g. `-p 8090:8080`, then test
  on `http://localhost:8090`.
- On Apple Silicon add `--platform linux/amd64` to the build command.
- To deploy this same image to GreenNode AgentBase (PUBLIC endpoint for the
  contest), run `/agentbase-deploy` from the `agent/` folder.
