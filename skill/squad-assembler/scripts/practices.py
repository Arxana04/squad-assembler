"""Historical website estimator, proposed practice routing and capacity models."""

from datetime import date
from math import ceil

from contracts import InputError, validate


PERMANENT = "permanent-recruitment"
CONTRACT = "contract-staffing"
EXECUTIVE = "executive-search"
VOLUME = "volume-hiring"
MARKET = "talent-pool-analysis"
RPO = "rpo"

PRACTICES = {
    PERMANENT: "Permanent Recruitment",
    CONTRACT: "Contract Staffing",
    EXECUTIVE: "Executive Search",
    VOLUME: "Volume Hiring & Rampups",
    MARKET: "Talent Pool Analysis",
    RPO: "Recruitment Process Outsourcing (RPO)",
}

WEBSITE = {
    PERMANENT: ("14 - 21 Days", "2 Dedicated Recruiters"),
    CONTRACT: ("48 - 72 Hours", "Contract Squad Lead + Sourcer"),
    EXECUTIVE: ("21 - 35 Days", "1 Retained Partner + 2 Researchers"),
    VOLUME: ("30 - 45 Days (Batch Rollout)", "Full Sprint Pod (5-8 Recruiters)"),
    RPO: ("Continuous On-Demand Pipeline", "Embedded On-site / Remote Talent Team"),
}
WEBSITE_REVISION = "32513e4f68c9663340dae928da66bcc59632caec"


def website_estimate(practice, immediate=False):
    if practice not in PRACTICES:
        raise InputError(f"unknown practice: {practice}")
    days, staff = WEBSITE.get(practice, WEBSITE[PERMANENT])
    return {
        "practice": PRACTICES[practice],
        "timeline_display": "Priority Sprint: 7 - 12 Days" if immediate else days,
        "delivery_display": staff,
        "uses_default_branch": practice in (PERMANENT, MARKET),
        "revision": WEBSITE_REVISION,
        "basis": "Historical website display, unvalidated and nonbinding.",
    }


def route(role, brief, volume_threshold):
    signal = role.get("signals", {})
    employment = role["employment_type"]
    repeated = role["headcount"] >= volume_threshold and signal.get("repeatable", False)
    triggers = {
        EXECUTIVE: (signal.get("executive_mandate", False),
                    "Board, enterprise or equivalent strategic leadership mandate.",
                    "No calibrated executive mandate."),
        VOLUME: (repeated, "Repeatable cohort at or above the configured volume threshold.",
                 "No repeatable cohort at the configured volume threshold."),
        CONTRACT: (employment == "contract", "Time-bounded contract engagement.",
                   "No contract engagement specified."),
        PERMANENT: (employment == "permanent", "Ongoing permanent role.",
                    "No permanent engagement specified."),
        MARKET: (brief.get("market_study_only", False) or signal.get("market_uncertain", False)
                 or employment == "undecided",
                 "Market feasibility or engagement design needs evidence.",
                 "No market study or feasibility trigger."),
        RPO: (brief.get("embedded_process_ownership", False)
              and brief.get("recurring_demand", False),
              "Recurring demand with delegated recruitment process ownership.",
              "Recurring demand and delegated process ownership are both required."),
    }
    if brief.get("market_study_only"):
        primary = MARKET
        supporting = []
    else:
        active = [key for key, (enabled, _, _) in triggers.items() if enabled]
        primary = active[0]
        supporting = active[1:]
        if primary == EXECUTIVE and VOLUME in supporting:
            supporting.remove(VOLUME)
    selected = {primary, *supporting}
    excluded = {
        key: (skip if not enabled else "Outside the agreed market-only mandate."
              if brief.get("market_study_only") else "Use bespoke executive assessment.")
        for key, (enabled, _, skip) in triggers.items() if key not in selected
    }
    risks = {
        EXECUTIVE: "Agree confidentiality and decision authority before outreach.",
        VOLUME: "Model screening, panel and onboarding capacity before setting cohort dates.",
        CONTRACT: "Confirm classification locally, delivery scope, gates and rate basis.",
        PERMANENT: "Calibrate offer band, approval timing and retention risks.",
        MARKET: "Verify source freshness, geographic scope and occupation equivalence.",
        RPO: "Agree process ownership, ATS access scope, service levels and escalation.",
    }
    return {
        "primary": primary,
        "supporting": supporting,
        "rationale": {key: triggers[key][1] for key in [primary, *supporting]},
        "excluded": excluded,
        "dependencies": [f"Read references/practices/{key}.md" for key in [primary, *supporting]],
        "risks": [risks[key] for key in [primary, *supporting]],
        "basis": "Proposed routing framework",
    }


STAGES = ("screen", "interview", "offer", "onboard")
DELIVERY_ROLES = {
    "screen": "Sourcer / recruitment coordinator",
    "interview": "Assessment panel / recruitment coordinator",
    "offer": "Recruitment lead / offer owner",
    "onboard": "Onboarding coordinator",
}


def simulate_funnel(config):
    validate(config, "funnel")
    from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR

    def dec(value):
        return Decimal(str(value))

    def integer(value, rounding):
        return int(value.to_integral_value(rounding=rounding))

    stages = config["stages"]
    needed = config["target_starts"]
    required = {}
    staffing = {}
    for stage in reversed(STAGES):
        info = stages[stage]
        needed = integer(dec(needed) / dec(info["conversion"]), ROUND_CEILING)
        required[stage] = needed
        staffing[stage] = {
            "role": DELIVERY_ROLES[stage],
            "activity_units_per_week": ceil(needed / config["weeks"]),
            "staff_at_flat_load": ceil(needed / (info["units_per_person"] * config["weeks"])),
        }

    queues = dict.fromkeys(STAGES, 0)
    passed_totals = dict.fromkeys(STAGES, 0)
    processed_totals = dict.fromkeys(STAGES, 0)
    retained = Decimal(0)
    weeks = []
    for week in range(1, config["weeks"] + 1):
        queues["screen"] += config["sourced_per_week"]
        next_arrivals = dict.fromkeys(STAGES, 0)
        counts = {}
        for index, stage in enumerate(STAGES):
            info = stages[stage]
            capacity = info["people"] * info["units_per_person"]
            processed = min(capacity, queues[stage])
            processed_totals[stage] += processed
            total_passes = integer(dec(processed_totals[stage]) * dec(info["conversion"]), ROUND_FLOOR)
            passed = total_passes - passed_totals[stage]
            passed_totals[stage] = total_passes
            queues[stage] -= processed
            counts[stage] = {"processed": processed, "passed": passed, "backlog": queues[stage]}
            if index + 1 < len(STAGES):
                next_arrivals[STAGES[index + 1]] = passed
        retained = retained * (1 - dec(config.get("weekly_post_start_attrition", 0)))
        retained += counts["onboard"]["passed"]
        weeks.append({"week": week, "stages": counts, "expected_retained": float(round(retained, 2))})
        queues = {stage: queues[stage] + next_arrivals[stage] for stage in STAGES}

    started = passed_totals["onboard"]
    lead_time = len(STAGES)
    warnings = []
    if config["weeks"] < lead_time:
        warnings.append(f"A new lead takes at least {lead_time} weekly cohorts to reach a start.")
    if started < config["target_starts"]:
        warnings.append("Modeled starts fall short. Review sourcing, stage backlog and cohort lag.")
    return {
        "basis": "Proposed funnel using supplied assumptions, zero starting pipeline.",
        "input": config,
        "required_stage_intake": {stage: required[stage] for stage in STAGES},
        "indicative_flat_load_staffing": staffing,
        "weeks": weeks,
        "stages_waiting_after_last_week": queues,
        "starts": started,
        "start_gap": max(0, config["target_starts"] - started),
        "warnings": warnings,
    }


def date_value(value):
    if value is None:
        return None
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return parsed
    except ValueError:
        pass
    raise InputError("date must be a valid YYYY-MM-DD")
