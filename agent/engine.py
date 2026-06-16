"""Memo Intelligence engine — reads the cycle dataset from cycles.json.

Month-centric and file-driven: the dashboard's commitments ARE the monthly
"Top 3 Priorities" parsed straight from the uploaded workbook (no fixed C1..C8
framework, no LLM mapping). Each month is self-contained; the carry-forward
tracker (R2) is computed across months by matching priority titles.

Data shape (built by extract.build_cycles):
  {
    "months": ["Mar","Apr","May","Jun"],
    "cycles": {
      "Jun": {"priorities": [
        {"title": "...", "type": "New"|"Carry-over", "s": "<status code>",
         "pic": "Trúc; Đức", "breakdowns": ["...", "..."]}, ...]},
      ...
    }
  }
Status codes: Done / Partial / Atrisk / Pending / Rescoped (see extract.map_status).
"""
import json
import os


def _resolve_data_path():
    """Find cycles.json. Env override wins; else prefer the project data/ dir
    (local dev: agent/../data) and fall back to a bundled copy (container:
    agent/data, included in the Docker image)."""
    env = os.getenv("CYCLES_PATH")
    if env:
        return env
    here = os.path.dirname(__file__)
    for cand in (os.path.join(here, "..", "data", "cycles.json"),
                 os.path.join(here, "data", "cycles.json")):
        if os.path.exists(cand):
            return cand
    return os.path.join(here, "..", "data", "cycles.json")


DATA_PATH = _resolve_data_path()

WEIGHT = {"Done": 1.0, "Partial": 0.5, "Rescoped": 0.5,
          "Atrisk": 0.25, "Pending": 0.0, "Missing": 0.0, "Uncovered": 0.0}
LABEL = {"Done": "Done", "Partial": "Partial", "Atrisk": "At-risk",
         "Pending": "Pending", "Missing": "Missing evidence",
         "Rescoped": "Re-scoped", "Uncovered": "Uncovered"}
ORDER = ["Done", "Partial", "Rescoped", "Atrisk", "Pending", "Missing", "Uncovered"]
ESCALATE_AFTER_CYCLES = 3  # tunable: carried >= N cycles auto-escalates


def load(path=DATA_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _norm(t):
    return " ".join((t or "").lower().split())


class MemoIntelligence:
    def __init__(self, data):
        self.months = data.get("months", [])
        self.cycles = data.get("cycles", {})

    # ---- helpers ----
    def _prios(self, month):
        return self.cycles.get(month, {}).get("priorities", [])

    def _months_upto(self, month):
        i = self.months.index(month)
        return self.months[: i + 1]

    # ---- R1 ----
    def health_score(self, month):
        ps = self._prios(month)
        if not ps:
            return 0.0
        total = sum(WEIGHT.get(p.get("s"), 0.0) for p in ps)
        return round(total / len(ps) * 10, 1)

    def status_counts(self, month):
        counts = {}
        for p in self._prios(month):
            lab = LABEL.get(p.get("s"), "Pending")
            counts[lab] = counts.get(lab, 0) + 1
        return counts

    def _card(self, p, code):
        bds = p.get("breakdowns") or []
        ev = "; ".join(bds) if bds else f"Status: {LABEL.get(p.get('s'), 'Pending')}"
        return {"code": f"P{code}", "title": p.get("title", "Untitled"),
                "owner": p.get("pic") or "Not specified",
                "pic": p.get("pic") or "Not specified",
                "status": LABEL.get(p.get("s"), "Pending"),
                "evidence": ev, "coverage_gap": False, "missing_evidence": False}

    def rag_board(self, month):
        prios = self._prios(month)
        board, code = [], 0
        groups = [("New this month", "New"), ("Carry-over", "Carry-over")]
        used = set()
        for bi, (label, typ) in enumerate(groups):
            items = []
            for p in prios:
                if (p.get("type") or "New") == typ:
                    code += 1
                    items.append(self._card(p, code))
                    used.add(id(p))
            if items:
                board.append({"bucket": label, "priority": bi + 1,
                              "commitments": items})
        others = [p for p in prios if id(p) not in used]
        if others:
            items = []
            for p in others:
                code += 1
                items.append(self._card(p, code))
            board.append({"bucket": "Other", "priority": len(board) + 1,
                          "commitments": items})
        return board

    def coverage_gaps(self, month):
        # No fixed framework to leave "uncovered"; surface at-risk priorities as
        # the cross-cutting risks needing attention.
        cross = [{"task": p["title"], "pic": p.get("pic") or "Not specified",
                  "affects": p["title"]}
                 for p in self._prios(month) if p.get("s") == "Atrisk"]
        return {"uncovered_commitments": [], "cross_memo_risk": cross}

    # ---- R2: carry-forward tracker = the month's Mini Team memo rows ----
    def carry_forward(self, month):
        """The tracker is the Mini Team memo for the cycle: each granular task
        row with Type of task / Task / Status / PIC / Break-down task."""
        rows = []
        for r in self.cycles.get(month, {}).get("miniteam", []):
            rows.append({
                "type": r.get("type") or "New",
                "task": r.get("task", ""),
                "status": LABEL.get(r.get("s"), "Pending"),
                "pic": r.get("pic") or "Not specified",
                "breakdown": r.get("breakdown") or "",
            })
        return rows

    def top_decisions(self, month, n=3):
        # The month's "New" priorities from the leadership memo (Type of task =
        # New) are what needs a decision/action this cycle.
        out = []
        for p in self._prios(month):
            if (p.get("type") or "New") != "New":
                continue
            bds = p.get("breakdowns") or []
            out.append({"task": p.get("title", "Untitled"),
                        "reason": LABEL.get(p.get("s"), "Pending"),
                        "pic": p.get("pic") or "Not specified",
                        "affects": "",
                        "decision_question": "; ".join(bds)})
        return out[:n]

    def executive_answer(self, month):
        c = self.status_counts(month)
        s = self.health_score(month)
        total = sum(c.values())
        parts = [f"Cycle health is {s}/10 across {total} priorities."]
        if month == self.months[0]:
            parts.append("This is the first cycle in the dataset — no prior "
                         "baseline, so change detection is limited.")
        seg = [f"{c[lab]} {lab.lower()}"
               for lab in ("Done", "Partial", "At-risk", "Pending") if c.get(lab)]
        if seg:
            parts.append(", ".join(seg) + ".")
        return " ".join(parts)

    # ---- assembly ----
    def report(self, month):
        if month not in self.months:
            raise ValueError(f"Unknown month '{month}'. Available: {self.months}")
        i = self.months.index(month)
        prev = self.months[i - 1] if i > 0 else None
        s = self.health_score(month)
        return {
            "month": month,
            "no_baseline": prev is None,
            "R1": {
                "health_score": s,
                "score_trend_vs_prev": None if prev is None else round(
                    s - self.health_score(prev), 1),
                "scoreboard": {k: v for k, v in self.status_counts(month).items() if v},
                "top_3_decisions": self.top_decisions(month),
                "executive_answer": self.executive_answer(month),
                "rag_board": self.rag_board(month),
                "coverage_gaps": self.coverage_gaps(month),
            },
            "R2_carry_forward_tracker": self.carry_forward(month),
        }


def memo_intelligence(month, path=DATA_PATH):
    return MemoIntelligence(load(path)).report(month)


def available_months(path=DATA_PATH):
    return load(path).get("months", [])


if __name__ == "__main__":
    mi = MemoIntelligence(load())
    for m in mi.months:
        r = mi.report(m)
        escs = [x["id"] for x in r["R2_carry_forward_tracker"] if x["escalated"]]
        print(f"{m}: score={r['R1']['health_score']} "
              f"trend={r['R1']['score_trend_vs_prev']} escalated={escs}")
