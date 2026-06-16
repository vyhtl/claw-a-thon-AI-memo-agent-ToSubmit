"""Synthesize the Mar/Apr/May 2026 cycle dataset from the Retail PFM memos.

Output: data/cycles.json — the single source of truth the engine + dashboard read.
When a new month is run, a new entry is appended to `months` / `status`, and
`tracker` threads are extended with the new month's status (append-only history).

Evidence quotes are lifted from the actual memos. PIC values are taken exactly
as written in the memos (DUCDM3 / DanCC / TRANGNTT27 / TRUCVLT / leadership
owners) — never defaulted.
"""
import json, sys

MONTHS = ["Mar", "Apr", "May"]

BUCKETS = [
    "PayLater Growth & GTM Scale",
    "FS Revenue & Competitive Defense",
    "Operational Resilience & Governance",
]

COMMITMENTS = [
    {"id": "C1", "code": "G1", "bucket": 0, "owner": "Cross-functional leadership",
     "title": "Complete mass PayLater BAU rollout across priority KKAs"},
    {"id": "C2", "code": "G2", "bucket": 0, "owner": "DUCDM3",
     "title": "Onboard CVS to PayLater (~10% remaining FS gap)"},
    {"id": "C3", "code": "G3", "bucket": 0, "owner": "Cross-functional leadership",
     "title": "Finalize unified GTM commercial model & ways of working"},
    {"id": "C4", "code": "R1", "bucket": 1, "owner": "Senior Leadership",
     "title": "Prove Q2 FS revenue uplift & lock conversion KPI baseline"},
    {"id": "C5", "code": "R2", "bucket": 1, "owner": "TRUCVLT",
     "title": "Defend key KKA territory vs MoMo (MC M / MC B / MC L / MC C)"},
    {"id": "C6", "code": "O1", "bucket": 2, "owner": "DanCC",
     "title": "Complete E2E incident SOP & operation excellence"},
    {"id": "C7", "code": "O2", "bucket": 2, "owner": "TRANGNTT27",
     "title": "Re-heat BAU campaigns across priority KAs"},
    {"id": "C8", "code": "O3", "bucket": 2, "owner": "Senior Leadership",
     "title": "Align investment approach (approve selected short-term negative P&L)"},
]

STATUS = {
    "Mar": {
        "C1": {"s": "Partial",   "pic": "Cross-functional leadership", "ev": "Secured full alignment with top Retail KAs on BNPL expansion; readiness to scale from Q2."},
        "C2": {"s": "Pending",   "pic": "DUCDM3", "ev": "CVS lagged materially in March; user-growth coordination not yet a real execution agenda."},
        "C3": {"s": "Pending",   "pic": "Cross-functional leadership", "ev": "Metrics and ownership across Sales, Marketing Growth, and FP&A are not yet fully aligned for scale."},
        "C4": {"s": "Uncovered", "pic": "Not specified", "ev": None},
        "C5": {"s": "Pending",   "pic": "TRUCVLT", "ev": "Consolidate competitor insights (MoMo, Kredivo, Fundiin) into a clear BNPL positioning for Sales."},
        "C6": {"s": "Partial",   "pic": "DanCC", "ev": "Pilot AI CS tool for MC H and dedicated credit for MC L; lock refund and SR handling flow for large KKAs."},
        "C7": {"s": "Pending",   "pic": "TRANGNTT27", "ev": "Reheat MC YD, MC HP, and MC DC to recover baseline TPV before low season deepens."},
        "C8": {"s": "Missing",   "pic": "Senior Leadership", "ev": None},
    },
    "Apr": {
        "C1": {"s": "Done",    "pic": "Cross-functional leadership", "ev": "Completed mass PayLater BAU rollout across 12 KKAs, covering ~72.6% of current FS volume."},
        "C2": {"s": "Pending", "pic": "DUCDM3", "ev": "CVS (~10% FS volume) is the only remaining rollout gap, still under GTM cost review."},
        "C3": {"s": "Partial", "pic": "Cross-functional leadership", "ev": "Validate growth thesis in progress; identify the winning activation lever by KKA (merchant vs user push)."},
        "C4": {"s": "Pending", "pic": "Senior Leadership", "ev": "Decision needed: approve one-time ZDS x FS study to size Retail's share of the 76.3% post-whitelist drop and lock conversion KPI baseline."},
        "C5": {"s": "Partial", "pic": "TRUCVLT", "ev": "Offline POSM rollout started in April; performance as of 17/4 has not yet shown the expected uplift."},
        "C6": {"s": "Partial", "pic": "DanCC", "ev": "Tighten VQR SR and refund flow for MC L, MC H, and MC F; define merchant alert and fallback routine."},
        "C7": {"s": "Partial", "pic": "TRANGNTT27", "ev": "Maximize live merchants (MC Y, MC KP, MC BT) and reheat Middle pipeline (MC MK, MC VS, MC DC)."},
        "C8": {"s": "Pending", "pic": "Senior Leadership", "ev": "Investment approach for selected short-term negative P&L still pending approval."},
    },
    "May": {
        "C1": {"s": "Done",   "pic": "Cross-functional leadership", "ev": "Mass PayLater BAU rollout completed across all major KKAs, covering ~76.3% of FS volume."},
        "C2": {"s": "Atrisk", "pic": "DUCDM3", "ev": "CVS treated as a separate activation problem; needs in-app / ZLP-site activation, still below KPI."},
        "C3": {"s": "Partial","pic": "Cross-functional leadership", "ev": "PayLater phase 2 by segment underway; scaling actions based on PFM and channel fit."},
        "C4": {"s": "Atrisk", "pic": "Senior Leadership", "ev": "FS TPV/Revenue rose only ~16.3% MoM, still ~45% below May'25 KPI."},
        "C5": {"s": "Atrisk", "pic": "TRUCVLT", "ev": "MC M shifted 72.6% of TPV to MoMo (~128M revenue loss/month); MC B evaluating MoMo; MC L re-approached."},
        "C6": {"s": "Atrisk", "pic": "DanCC", "ev": "Two incidents 20/4-8/5 raised merchant concern; MC H reduced payment volume 45% until incident SOP completed."},
        "C7": {"s": "Done",   "pic": "TRANGNTT27", "ev": "Completed BAU re-heat campaigns across 18 KAs, focused on revenue-driving MCs."},
        "C8": {"s": "Done",   "pic": "Senior Leadership", "ev": "Investment guardrails approved to scale BNPL without defaulting to short-term breakeven bias."},
    },
}

TRACKER = [
    {"id": "CF-001", "task": "CVS PayLater onboarding", "link": "C2", "pic": "DUCDM3", "orig": "Mar",
     "hist": {"Mar": "Pending", "Apr": "Pending", "May": "Atrisk"},
     "ev": {"Mar": "CVS lagged materially; not yet a real execution agenda.",
            "Apr": "Only remaining rollout gap (~10% FS), under GTM cost review.",
            "May": "Separate activation problem; in-app / ZLP-site activation needed, still below KPI."},
     "close": "Done when CVS PayLater is live and converting",
     "next": "Is the CVS activation plan approved and live with measurable conversion?"},
    {"id": "CF-002", "task": "Unified GTM commercial model & ways of working", "link": "C3", "pic": "Cross-functional leadership", "orig": "Mar",
     "hist": {"Mar": "Pending", "Apr": "Partial", "May": "Partial"},
     "ev": {"Mar": "Metrics/ownership across FP&A, Sales, Growth not aligned.",
            "Apr": "Growth-thesis validation in progress.",
            "May": "Phase-2 segmentation underway; activation approach by segment being set."},
     "close": "Done when one repeatable GTM model is locked",
     "next": "Is the unified GTM model finalized with locked metrics and ownership?"},
    {"id": "CF-003", "task": "Prove Q2 FS uplift & lock conversion KPI baseline", "link": "C4", "pic": "Senior Leadership", "orig": "Apr",
     "hist": {"Apr": "Pending", "May": "Atrisk"},
     "ev": {"Apr": "Decision needed: ZDS x FS study to size the 76.3% post-whitelist drop.",
            "May": "FS rose only ~16.3% MoM, ~45% below KPI."},
     "close": "Done when conversion KPI baseline is locked and FS uplift proven",
     "next": "Is the ZDS x FS study approved and the conversion baseline locked?"},
    {"id": "CF-004", "task": "Defend key KKA territory vs MoMo (MC M / MC B / MC L)", "link": "C5", "pic": "TRUCVLT", "orig": "Mar",
     "hist": {"Mar": "Pending", "Apr": "Partial", "May": "Atrisk"},
     "ev": {"Mar": "Consolidate competitor insights into BNPL positioning.",
            "Apr": "Offline visibility uplift not yet proven.",
            "May": "MC M shifted 72.6% of TPV to MoMo; MC B evaluating MoMo; MC L re-approached."},
     "close": "Done when key KKAs are retained on new commercial terms",
     "next": "Are MC M / MC B / MC L retained and new commercial terms signed?"},
    {"id": "CF-005", "task": "E2E incident SOP & operation excellence", "link": "C6", "pic": "DanCC", "orig": "Mar",
     "hist": {"Mar": "Partial", "Apr": "Partial", "May": "Atrisk"},
     "ev": {"Mar": "Pilot AI CS tool; lock refund / SR handling flow.",
            "Apr": "Tighten VQR SR and refund flow; define merchant alert routine.",
            "May": "Incidents 20/4-8/5; MC H cut volume 45% pending the SOP package."},
     "close": "Done when the E2E incident SOP package is complete and merchant-off risk is contained",
     "next": "Is the E2E incident SOP package finalized across Product and Tech?"},
    {"id": "CF-006", "task": "Complete mass PayLater BAU rollout", "link": "C1", "pic": "Cross-functional leadership", "orig": "Mar",
     "hist": {"Mar": "Partial", "Apr": "Done"},
     "ev": {"Mar": "Alignment secured; readiness to scale in Q2.",
            "Apr": "BAU rollout completed across 12 KKAs (~72.6% of FS volume)."},
     "close": "Done — BAU rollout completed Apr",
     "next": "Monitor adoption / usage beyond rollout."},
    {"id": "CF-007", "task": "Re-heat BAU campaigns across priority KAs", "link": "C7", "pic": "TRANGNTT27", "orig": "Apr",
     "hist": {"Apr": "Partial", "May": "Done"},
     "ev": {"Apr": "Maximize live merchants; reheat Middle pipeline.",
            "May": "Completed BAU re-heat across 18 KAs."},
     "close": "Done — re-heat completed May",
     "next": "Sustain active BAU contribution into the 1H catch-up."},
    {"id": "CF-008", "task": "Competitor insight -> Sales positioning", "link": "C5", "pic": "TRUCVLT", "orig": "Mar",
     "hist": {"Mar": "Pending", "Apr": "Partial", "May": "Rescoped"},
     "ev": {"Mar": "Consolidate MoMo / Kredivo / Fundiin insights for Sales.",
            "Apr": "Positioning partially built.",
            "May": "Folded into the broader 'Defend KKA territory vs MoMo' workstream (re-scoped: shifted from positioning to active commercial defense)."},
     "close": "Closed — Re-scoped into CF-004 territory defense (reason captured)",
     "next": "None — re-scoped."},
    {"id": "CF-009", "task": "Approve investment approach (short-term negative P&L)", "link": "C8", "pic": "Senior Leadership", "orig": "Apr",
     "hist": {"Apr": "Pending", "May": "Done"},
     "ev": {"Apr": "Approval still pending.", "May": "Investment guardrails approved."},
     "close": "Done — approved May",
     "next": "None — closed."},
]

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "cycles.json"
    data = {"months": MONTHS, "buckets": BUCKETS,
            "commitments": COMMITMENTS, "status": STATUS, "tracker": TRACKER}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("wrote", out)
