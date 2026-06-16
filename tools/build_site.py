"""Generate the dashboard (web/index.html) and per-month exec summaries
(reports/<month>_exec_summary.md) from cycles.json via the engine.

Run after each monthly update:  python3 tools/build_site.py
Everything is computed in Python by the engine, so the dashboard always matches
the agent's JSON output exactly.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "agent"))
os.environ.setdefault("CYCLES_PATH", os.path.join(ROOT, "data", "cycles.json"))

from engine import MemoIntelligence, load, available_months  # noqa: E402

YEAR = "2026"

# ---------------- dashboard HTML ----------------
HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI Memo Intelligence & MoM Carry-forward Tracker</title>
<style>
:root{--bg:#0f1521;--panel:#161e2e;--panel2:#1d2740;--line:#2a3550;--ink:#e9eef7;--muted:#9aa7c0;
--accent:#3b82f6;--green:#22c55e;--amber:#f59e0b;--red:#ef4444;--grey:#64748b;--violet:#8b5cf6;--chip:#222d44;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 -apple-system,Segoe UI,Roboto,Arial,sans-serif}
header{padding:18px 26px;background:linear-gradient(90deg,#0b1020,#162033);border-bottom:1px solid var(--line);display:flex;align-items:center;gap:18px;flex-wrap:wrap}
header h1{font-size:18px;margin:0;font-weight:700}
header .sub{color:var(--muted);font-size:12px}
.spacer{flex:1}
.cycle-sel{display:flex;gap:6px;background:var(--panel);padding:4px;border-radius:10px;border:1px solid var(--line)}
.cycle-sel button{background:transparent;border:0;color:var(--muted);padding:7px 16px;border-radius:7px;cursor:pointer;font-weight:600;font-size:13px}
.cycle-sel button.on{background:var(--accent);color:#fff}
.wrap{padding:22px 26px;max-width:1280px;margin:0 auto}
.grid{display:grid;gap:16px}.g3{grid-template-columns:1fr 1fr 1fr}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px}
.card h2{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin:0 0 12px}
.score{display:flex;align-items:baseline;gap:10px}.score .num{font-size:46px;font-weight:800;line-height:1}
.score .den{color:var(--muted);font-size:18px}.trend{font-size:13px;font-weight:700;margin-left:6px}
.up{color:var(--green)}.down{color:var(--red)}.flat{color:var(--muted)}
.verdict{margin-top:10px;color:var(--muted);font-size:13px}
.sb{display:flex;flex-wrap:wrap;gap:8px;margin-top:4px}
.pill{display:flex;align-items:center;gap:7px;background:var(--chip);border:1px solid var(--line);border-radius:999px;padding:6px 12px;font-size:12px;font-weight:600}
.dot{width:9px;height:9px;border-radius:50%}.pill .t{margin-left:2px;font-size:11px}
.dec{display:flex;gap:12px;padding:11px 0;border-bottom:1px dashed var(--line)}.dec:last-child{border-bottom:0}
.dec .rk{width:24px;height:24px;border-radius:50%;background:var(--red);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:12px;flex:0 0 auto}
.dec .body b{display:block}.dec .body span{color:var(--muted);font-size:12.5px}
.board{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.col h3{font-size:12px;margin:0 0 10px;color:var(--muted);display:flex;justify-content:space-between}
.cmt{background:var(--panel2);border:1px solid var(--line);border-left:4px solid var(--grey);border-radius:10px;padding:11px 12px;margin-bottom:10px}
.cmt.s-Done{border-left-color:var(--green)}.cmt.s-Partial{border-left-color:var(--amber)}
.cmt.s-Atrisk{border-left-color:var(--red)}.cmt.s-Pending{border-left-color:var(--grey)}
.cmt.s-Missing{border-left-color:var(--violet)}.cmt.s-Rescoped{border-left-color:#0ea5e9}
.cmt .top{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
.cmt .title{font-weight:700;font-size:13px}.cmt .code{color:var(--muted);font-size:11px;font-weight:600}
.badge{font-size:10.5px;font-weight:800;padding:3px 8px;border-radius:6px;white-space:nowrap}
.b-Done{background:rgba(34,197,94,.15);color:#5ee08a}.b-Partial{background:rgba(245,158,11,.15);color:#f7c163}
.b-Atrisk{background:rgba(239,68,68,.16);color:#ff8a8a}.b-Pending{background:rgba(100,116,139,.2);color:#aab6cc}
.b-Missing{background:rgba(139,92,246,.18);color:#c4b1fb}.b-Rescoped{background:rgba(14,165,233,.16);color:#7dd3fc}
.ev{margin-top:7px;font-size:12px;color:var(--muted);border-left:2px solid var(--line);padding-left:8px;font-style:italic}
.ev.miss{color:#c4b1fb;font-style:normal;font-weight:600}
.meta{margin-top:7px;display:flex;gap:8px;flex-wrap:wrap}
.tag{font-size:10.5px;background:var(--chip);border:1px solid var(--line);padding:2px 7px;border-radius:6px;color:var(--muted)}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.05em}
tr.esc{background:rgba(239,68,68,.07)}
.age{display:flex;align-items:center;gap:7px}
.agebar{height:7px;border-radius:4px;background:var(--line);width:54px;overflow:hidden;flex:0 0 auto}
.agebar i{display:block;height:100%;background:var(--amber)}.agebar i.hot{background:var(--red)}
.escflag{font-size:10px;font-weight:800;color:#fff;background:var(--red);padding:2px 7px;border-radius:6px}
.hist{font-size:11px;color:var(--muted)}.hist b{color:var(--ink)}
.gap{background:rgba(239,68,68,.08);border:1px dashed var(--red);border-radius:9px;padding:10px 12px;margin-top:6px}
.legend{display:flex;gap:14px;flex-wrap:wrap;color:var(--muted);font-size:11.5px}.legend span{display:flex;align-items:center;gap:6px}
.note{color:var(--muted);font-size:12px;margin-top:8px}
.flagbar{background:rgba(245,158,11,.12);border:1px solid rgba(245,158,11,.4);color:#f7c163;border-radius:9px;padding:9px 13px;font-size:12.5px;font-weight:600;margin-bottom:14px;display:none}
footer{padding:18px 26px;color:var(--muted);font-size:11.5px;border-top:1px solid var(--line)}
@media(max-width:900px){.g3,.board{grid-template-columns:1fr}}
</style></head><body>
<header><div><h1>AI Memo Intelligence &amp; MoM Carry-forward Tracker</h1>
<div class="sub">Retail PFM &middot; Leadership memo &times; Retail execution memos &middot; __SUBTITLE__</div></div>
<div class="spacer"></div><div class="cycle-sel" id="cycleSel"></div></header>
<div class="wrap">
<div class="flagbar" id="baselineFlag"></div>
<div class="grid g3" style="margin-bottom:16px">
<div class="card"><h2>Cycle Health Score</h2><div class="score"><span class="num" id="scoreNum">-</span><span class="den">/ 10</span><span class="trend" id="scoreTrend"></span></div><div class="verdict" id="scoreVerdict"></div></div>
<div class="card"><h2>Commitment Scoreboard <span style="text-transform:none;color:var(--muted)">(vs prev month)</span></h2><div class="sb" id="scoreboard"></div></div>
<div class="card"><h2>Top 3 Decisions Needed</h2><div id="decisions"></div></div>
</div>
<div class="card" style="margin-bottom:16px"><h2>Executive Answer</h2><div id="execAnswer" style="font-size:14px"></div></div>
<div class="card" style="margin-bottom:16px"><h2>RAG Commitment Board <span style="text-transform:none;color:var(--muted)">- by priority bucket, with evidence</span></h2>
<div class="board" id="board"></div>
<div class="legend" style="margin-top:12px">
<span><i class="dot" style="background:var(--green)"></i>Done</span><span><i class="dot" style="background:var(--amber)"></i>Partial</span>
<span><i class="dot" style="background:var(--red)"></i>At-risk</span><span><i class="dot" style="background:var(--grey)"></i>Pending</span>
<span><i class="dot" style="background:var(--violet)"></i>Missing evidence</span><span><i class="dot" style="background:#0ea5e9"></i>Re-scoped</span></div></div>
<div class="card" style="margin-bottom:16px"><h2>Cross-memo Dependency &amp; Coverage Gaps</h2><div id="gaps"></div></div>
<div class="card"><h2>MoM Carry-forward Tracker <span style="text-transform:none;color:var(--muted)">- aging &amp; auto-escalation</span></h2>
<div style="overflow:auto"><table><thead><tr><th>ID</th><th>Task</th><th>PIC</th><th>Linked commitment</th><th>Status</th><th>Cycles open</th><th>History</th><th>Evidence</th><th>Close condition</th></tr></thead><tbody id="trackerBody"></tbody></table></div>
<div class="note">Escalation rule: <b>cycles open &ge; 3</b> OR status <b>At-risk</b> &rarr; auto-flagged into Top-3 Decisions. Status History is append-only (audit trail).</div></div>
</div>
<footer>Generated by memo-intelligence-agent for GreenNode Claw-a-thon 2026 &middot; evidence quotes are taken from the uploaded memos &middot; PIC values taken exactly from input, never defaulted.</footer>
<script>
const MONTHS=__MONTHS__;const REPORTS=__REPORTS__;const YEAR="__YEAR__";
let CUR=MONTHS[MONTHS.length-1];
const SCLS={"Done":"Done","Partial":"Partial","At-risk":"Atrisk","Pending":"Pending","Missing evidence":"Missing","Re-scoped":"Rescoped","Uncovered":"Pending"};
const COL={"Done":"var(--green)","Partial":"var(--amber)","Re-scoped":"#0ea5e9","At-risk":"var(--red)","Pending":"var(--grey)","Missing evidence":"var(--violet)","Uncovered":"#475569"};
function el(t,c,h){const e=document.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e;}
function sel(){const w=document.getElementById("cycleSel");w.innerHTML="";MONTHS.forEach(m=>{const b=el("button",m===CUR?"on":"",m+" "+YEAR);b.onclick=()=>{CUR=m;render();};w.appendChild(b);});}
function render(){
 const r=REPORTS[CUR],R1=r.R1,i=MONTHS.indexOf(CUR),prev=i>0?MONTHS[i-1]:null;
 // baseline
 const f=document.getElementById("baselineFlag");
 if(r.no_baseline){f.style.display="block";f.textContent="No prior baseline in dataset - change detection is limited this cycle. The agent does not fabricate deltas.";}else f.style.display="none";
 // score
 document.getElementById("scoreNum").textContent=R1.health_score.toFixed(1);
 const tEl=document.getElementById("scoreTrend");
 if(R1.score_trend_vs_prev==null){tEl.textContent="(no baseline)";tEl.className="trend flat";}
 else{const d=R1.score_trend_vs_prev;tEl.textContent=(d>0?"▲ +":d<0?"▼ ":"= ")+(d!=0?Math.abs(d):"0");tEl.className="trend "+(d>0?"up":d<0?"down":"flat");}
 const sb=R1.scoreboard;
 document.getElementById("scoreVerdict").innerHTML=`${sb["Done"]||0}/${Object.values(sb).reduce((a,b)=>a+b,0)} on-track · ${sb["At-risk"]||0} at-risk · ${sb["Pending"]||0} pending · ${sb["Missing evidence"]||0} missing evidence`;
 // scoreboard
 const w=document.getElementById("scoreboard");w.innerHTML="";const pv=prev?REPORTS[prev].R1.scoreboard:null;
 Object.keys(sb).forEach(k=>{let tr="";if(pv){const d=(sb[k]||0)-(pv[k]||0);tr=`<span class="t ${d>0?'up':d<0?'down':'flat'}">${d>0?'▲'+d:d<0?'▼'+Math.abs(d):'='}</span>`;}
  w.appendChild(el("div","pill",`<i class="dot" style="background:${COL[k]||'#777'}"></i>${k} <b>${sb[k]}</b>${tr}`));});
 // decisions
 const dw=document.getElementById("decisions");dw.innerHTML="";
 if(!R1.top_3_decisions.length)dw.innerHTML='<div class="note">No escalations this cycle - nothing requires a leadership decision.</div>';
 R1.top_3_decisions.forEach((t,k)=>dw.appendChild(el("div","dec",`<div class="rk">${k+1}</div><div class="body"><b>${t.task}</b><span>${t.reason} · PIC ${t.pic} · affects ${t.affects} - ${t.decision_question}</span></div>`)));
 // exec
 document.getElementById("execAnswer").textContent=R1.executive_answer;
 // board
 const bw=document.getElementById("board");bw.innerHTML="";
 R1.rag_board.forEach(bk=>{const c=el("div","col");c.appendChild(el("h3",null,`<span>${bk.bucket}</span><span>P${bk.priority}</span>`));
  bk.commitments.forEach(cm=>{const sc=SCLS[cm.status]||"Pending";const card=el("div","cmt s-"+sc);
   let ev=cm.coverage_gap?`<div class="ev miss">⚠ No execution mapped - coverage gap</div>`:(cm.evidence?`<div class="ev">“${cm.evidence}”</div>`:`<div class="ev miss">⚠ Missing evidence</div>`);
   card.innerHTML=`<div class="top"><div><span class="code">${cm.code}</span><div class="title">${cm.title}</div></div><span class="badge b-${sc}">${cm.status}</span></div>${ev}<div class="meta"><span class="tag">PIC: ${cm.pic}</span><span class="tag">Owner: ${cm.owner}</span></div>`;
   c.appendChild(card);});bw.appendChild(c);});
 // gaps
 const gw=document.getElementById("gaps");gw.innerHTML="";let gh="";
 R1.coverage_gaps.cross_memo_risk.forEach(x=>gh+=`<div style="margin-bottom:8px"><b>${x.task}</b> (PIC ${x.pic}) → bottom-up risk to <b>${x.affects}</b>.</div>`);
 if(R1.coverage_gaps.uncovered_commitments.length)gh+=`<div class="gap"><b>⚠ Coverage gaps:</b> ${R1.coverage_gaps.uncovered_commitments.length} leadership commitment(s) have no mapped execution this cycle - ${R1.coverage_gaps.uncovered_commitments.join("; ")}.</div>`;
 gw.innerHTML=gh||'<div class="note">All commitments have mapped execution and no bottom-up risk this cycle.</div>';
 // tracker
 const tb=document.getElementById("trackerBody");tb.innerHTML="";
 r.R2_carry_forward_tracker.forEach(t=>{const sc=SCLS[t.current_status.replace(" (closed)","")]||"Pending";const pct=Math.min(t.cycles_open,3)/3*100;const closed=t.current_status.includes("closed");
  const tr=el("tr",t.escalated?"esc":"");
  tr.innerHTML=`<td><b>${t.id}</b></td><td>${t.task}</td><td>${t.pic}</td><td>${t.linked_commitment}</td>
  <td><span class="badge b-${sc}">${t.current_status}</span></td>
  <td><div class="age"><div class="agebar"><i class="${t.cycles_open>=3?'hot':''}" style="width:${pct}%"></i></div>${closed?'-':t.cycles_open}${t.escalated?' <span class="escflag">ESCALATE</span>':''}</div></td>
  <td class="hist">${t.history.replace(/(\w+):/g,'$1:').replace(/->/g,'→')}</td>
  <td style="max-width:210px;color:var(--muted)">${t.evidence?'“'+t.evidence+'”':'-'}</td>
  <td style="color:var(--muted)">${closed?(t.close_condition||''):(t.next_cycle_check||'')}</td>`;
  tb.appendChild(tr);});
}
sel();render();
</script></body></html>"""


def build_dashboard(mi, out_path):
    reports = {m: mi.report(m) for m in mi.months}
    sub = f"{mi.months[0]}-{mi.months[-1]} {YEAR}"
    html = (HTML
            .replace("__MONTHS__", json.dumps(mi.months))
            .replace("__REPORTS__", json.dumps(reports, ensure_ascii=False))
            .replace("__YEAR__", YEAR)
            .replace("__SUBTITLE__", sub))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    return reports


# ---------------- exec summary markdown ----------------
def summary_md(mi, month):
    r = mi.report(month)
    R1 = r["R1"]
    L = [f"# Memo Intelligence — {month} {YEAR}", ""]
    trend = R1["score_trend_vs_prev"]
    tr = "no baseline" if trend is None else (f"+{trend}" if trend > 0 else str(trend)) + " vs prev"
    L.append(f"**Cycle Health Score: {R1['health_score']}/10** ({tr})")
    L.append("")
    L.append("## Executive answer")
    L.append(R1["executive_answer"])
    L.append("")
    L.append("## Scoreboard")
    L.append(" · ".join(f"{k}: {v}" for k, v in R1["scoreboard"].items()))
    L.append("")
    L.append("## Top 3 decisions needed")
    if R1["top_3_decisions"]:
        for i, d in enumerate(R1["top_3_decisions"], 1):
            L.append(f"{i}. **{d['task']}** — {d['reason']}; PIC {d['pic']}; affects {d['affects']}. _{d['decision_question']}_")
    else:
        L.append("None — no escalations this cycle.")
    L.append("")
    L.append("## Commitment status")
    for bk in R1["rag_board"]:
        L.append("")
        L.append(f"### {bk['bucket']} (P{bk['priority']})")
        L.append("")
        L.append("| Commitment | Status | PIC | Evidence |")
        L.append("|---|---|---|---|")
        for c in bk["commitments"]:
            ev = "⚠ coverage gap" if c["coverage_gap"] else (c["evidence"] or "⚠ missing evidence")
            L.append(f"| {c['title']} | {c['status']} | {c['pic']} | {ev} |")
    L.append("")
    L.append("## Carry-forward tracker")
    L.append("")
    L.append("| ID | Task | PIC | Status | Cycles open | Escalate | History | Close condition / next check |")
    L.append("|---|---|---|---|---|---|---|---|")
    for t in r["R2_carry_forward_tracker"]:
        esc = "🚩" if t["escalated"] else ""
        nxt = t["close_condition"] or t["next_cycle_check"] or ""
        L.append(f"| {t['id']} | {t['task']} | {t['pic']} | {t['current_status']} | {t['cycles_open']} | {esc} | {t['history']} | {nxt} |")
    cg = R1["coverage_gaps"]
    if cg["uncovered_commitments"]:
        L += ["", "## Coverage gaps", "Leadership commitments with no mapped execution this cycle: "
              + "; ".join(cg["uncovered_commitments"]) + "."]
    L.append("")
    return "\n".join(L)


def main():
    data = load(os.environ["CYCLES_PATH"])
    mi = MemoIntelligence(data)
    os.makedirs(os.path.join(ROOT, "web"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "reports"), exist_ok=True)
    build_dashboard(mi, os.path.join(ROOT, "web", "index.html"))
    monthnum = {"Jan": "01", "Feb": "02", "Mar": "03", "Apr": "04", "May": "05", "Jun": "06",
                "Jul": "07", "Aug": "08", "Sep": "09", "Oct": "10", "Nov": "11", "Dec": "12"}
    for m in mi.months:
        fn = f"{YEAR}-{monthnum.get(m, m)}_{m}_exec_summary.md"
        with open(os.path.join(ROOT, "reports", fn), "w", encoding="utf-8") as f:
            f.write(summary_md(mi, m))
    # mirror the data into the agent build context so the Docker image stays fresh
    import shutil
    agent_data = os.path.join(ROOT, "agent", "data")
    os.makedirs(agent_data, exist_ok=True)
    shutil.copy(os.environ["CYCLES_PATH"], os.path.join(agent_data, "cycles.json"))
    print("dashboard ->", os.path.join("web", "index.html"))
    print("summaries ->", "reports/  (" + ", ".join(mi.months) + ")")
    print("bundled    -> agent/data/cycles.json (for Docker image)")


if __name__ == "__main__":
    main()
