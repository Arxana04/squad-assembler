"""Workforce planning, role calibration and cost comparisons."""

from decimal import Decimal, ROUND_CEILING

from contracts import InputError, index_unique, validate
from practices import MARKET, PRACTICES, RPO, date_value, route, simulate_funnel, website_estimate


SCENARIOS = ("lean", "balanced", "growth")
UNIT_KEYS = {"hourly", "daily", "monthly", "annual", "fixed"}
ROLE_EMPLOYMENT = ("permanent", "contract")
# Initial prompts for common work, not an occupation classification or staffing norm.
STARTERS = (
    (("creator", "influencer"), "Creator Partnerships Lead", "Creator Operations Coordinator",
     "own partner selection, engagement outcomes and campaign measurement",
     "coordinate briefs, delivery schedules and approved usage records"),
    (("customer support", "customer service", "help desk"), "Support Operations Lead", "Support Specialist",
     "own service quality, escalations and workload prioritization", "resolve cases and maintain the knowledge base"),
    (("healthcare", "patient"), "Healthcare Operations Lead", "Service Operations Coordinator",
     "own nonclinical service operations and agree escalation with clinical governance",
     "coordinate authorized patient or service workflows within the approved scope"),
    (("marketing", "campaign", "demand generation"), "Marketing Lead", "Campaign Specialist",
     "own campaign outcomes, channel choices and measurement", "deliver approved campaigns and track results"),
    (("sales", "revenue", "pipeline"), "Sales Lead", "Business Development Specialist",
     "own pipeline, revenue and account priorities", "prospect, qualify demand and prepare handoffs"),
    (("finance", "bookkeeping"), "Finance Operations Lead", "Finance Operations Specialist",
     "own financial controls and maintain independent review", "process scoped transactions and reporting"),
    (("product", "software", "launch", "startup"), "Product Delivery Lead", "Delivery Specialist",
     "own the product outcome and critical decisions", "deliver and validate the critical work with users"),
)
QUESTIONS = {
    "outcomes": "What measurable outcomes and deadlines must the squad deliver?",
    "existing_workforce": "Which responsibilities can the current team own, and with what capacity?",
    "budget": "What is the approved budget, currency and cost period or project scope?",
    "deadline": "What is the latest feasible start or delivery date?",
    "location": "Which locations or time-zone coverage are genuinely required?",
    "work_arrangement": "Which roles require onsite, hybrid or remote delivery?",
    "employment_preference": "Which work needs permanent ownership versus a time-bounded engagement?",
}
ANCHORS = [
    {"rating": 1, "guide": "No relevant example or unclear personal contribution after a fair probe."},
    {"rating": 2, "guide": "Limited example with material gaps in scope, method or verification."},
    {"rating": 3, "guide": "Relevant example with a clear contribution and credible outcome."},
    {"rating": 4, "guide": "Role-scale example with explicit trade-offs, contribution and outcome."},
    {"rating": 5, "guide": "Strong evidence at the required complexity with learning and confirmable impact."},
]

DELIVERY_TEMPLATES = {
    "permanent-recruitment": ("Recruitment lead", "Sourcer", "Hiring manager / assessment panel", "Onboarding owner"),
    "contract-staffing": ("Contract lead", "Specialist sourcer", "Project assessor", "Engagement coordinator"),
    "executive-search": ("Retained search partner", "Executive researcher", "Authorized board / sponsor panel"),
    "volume-hiring": ("Volume hiring lead", "Sourcers and screeners", "Assessment panel",
                      "Offer coordinator", "Onboarding owner"),
    "talent-pool-analysis": ("Market analyst", "Recruitment calibration owner", "Compensation or workforce reviewer"),
    "rpo": ("Embedded program lead", "Recruiter and sourcer", "ATS coordinator", "Reporting owner"),
}


def topological_order(roles):
    ready = []
    visited = set()
    active = set()

    def visit(role_id):
        if role_id in active:
            raise InputError(f"circular role dependency: {role_id}")
        if role_id in visited:
            return
        if role_id not in roles:
            raise InputError(f"unknown role dependency: {role_id}")
        active.add(role_id)
        for dependency in roles[role_id].get("depends_on", []):
            visit(dependency)
        active.remove(role_id)
        visited.add(role_id)
        ready.append(role_id)

    for role_id in sorted(roles, key=lambda key: (-roles[key]["priority"], key)):
        visit(role_id)
    return ready


def validate_brief(brief, for_matching=False):
    validate(brief, "brief")
    date_value(brief.get("deadline"))
    roles = index_unique(brief.get("roles", []), "id", "role ID")
    topological_order(roles)
    approval = brief.get("selection_approval")
    if approval:
        date_value(approval["date"])
        if not approval["reviewer"].strip():
            raise InputError("approval reviewer cannot be blank")
    if for_matching and (not approval or not roles or brief.get("market_study_only")):
        raise InputError("matching requires approved recruiting roles and a selection_approval record")
    for role in roles.values():
        role_id = role["id"]
        date_value(role.get("target_start"))
        index_unique(role["criteria"], "id", f"criterion ID for {role_id}")
        if not role.get("lean_headcount", role["headcount"]) <= role["headcount"] <= role.get(
            "growth_headcount", role["headcount"]
        ):
            raise InputError(f"{role_id}: expected lean <= balanced <= growth headcount")
        if set(role.get("budget_units", {})) - UNIT_KEYS:
            raise InputError(f"{role_id}: use hourly, daily, monthly, annual or fixed budget units")
        if for_matching and (role["employment_type"] not in ROLE_EMPLOYMENT or not role["criteria"]):
            raise InputError(f"{role_id}: matching requires approved criteria and employment type")
    return roles


def scenario_count(role, scenario):
    return role.get(f"{scenario}_headcount", role["headcount"])


def cost_cents(cost, role, budget):
    """Return normalized minor units, rounded conservatively, or None if incomparable."""
    if not cost or not budget or cost["currency"] != budget["currency"]:
        return None
    units = role.get("budget_units", {}).get(cost["basis"])
    if units is None:
        return None
    extended = Decimal(str(cost["amount"])) * Decimal(str(units)) * 100
    return int(extended.to_integral_value(rounding=ROUND_CEILING))


def budget_cents(budget):
    return int(Decimal(str(budget["amount"])) * 100)


def _sourcing(role, brief):
    def query(terms):
        quoted = ['"' + item.replace('"', '').replace("\n", " ").replace("\r", " ") + '"' for item in terms]
        return "(" + " OR ".join(quoted) + ")"

    titles = [role["title"], *role.get("alternatives", [])]
    mandatory = [item for item in role["criteria"] if item["level"] == "mandatory"]
    skill_groups = [query(item["terms"]) for item in mandatory if item["category"] in ("skill", "experience")]
    title_query = query(titles)
    channel = {
        "Naukri / Resdex": "Use the authorized resume-search UI, calibrate keyword groups and apply local work filters.",
        "LinkedIn Recruiter": "Use a title filter plus role keywords in Recruiter and calibrate the Boolean query.",
        "Zoho Recruit": "Search authorized internal candidate records or import a permitted export.",
        "Indeed": "Use the available employer tools or approved applicant export.",
        "Professional portfolios and industry channels": "Select a relevant association, community or portfolio channel and request permission for reuse.",
    }
    return {
        "job_description": {
            "title": role["title"], "outcome": role["outcome"],
            "responsibilities": role["responsibilities"], "employment_type": role["employment_type"],
            "seniority": role["seniority"], "duration": role.get("duration"),
            "mandatory": [item["label"] for item in mandatory],
            "preferred": [item["label"] for item in role["criteria"] if item["level"] == "preferred"],
        },
        "title_alternatives": role.get("alternatives", []),
        "skill_synonyms": {
            item["id"]: {"direct": item["terms"], "transferable": item.get("transferable_terms", [])}
            for item in role["criteria"]
        },
        "boolean": {
            "focused": " AND ".join([title_query, *skill_groups]),
            "broad": " OR ".join([title_query, *skill_groups]),
        },
        "filters": {
            "location": role.get("location", brief.get("location")),
            "work_arrangement": role.get("work_arrangement", brief.get("work_arrangement")),
            "experience": role.get("experience_filter"),
        },
        "evidence_required": {
            item["id"]: item.get("evidence_prompt", f"Verify a job-related example of {item['label']}.")
            for item in role["criteria"]
        },
        "manual_channels": channel,
    }


def _execution(role, mapping):
    questions = [
        {
            "criterion_id": criterion["id"],
            "question": criterion.get("evidence_prompt", (
                f"Describe a relevant example of {criterion['label']}. "
                "What was your contribution, scope, approach and result?"
            )),
        }
        for criterion in role["criteria"]
    ]
    return {
        "steps": [
            {"owner": "Hiring manager", "action": "Approve outcomes, criteria, pay scope and panel availability."},
            {"owner": "Recruitment lead", "action": "Calibrate a small sourcing sample and record funnel assumptions."},
            {"owner": "Assessment panel", "action": "Use identical core prompts and record independent evidence ratings before debrief."},
            {"owner": "Hiring manager", "action": "Resolve evidence gaps, confirm constraints and document the human decision."},
            {"owner": "Onboarding owner", "action": "Confirm start, access, deliverables and early success measures."},
        ],
        "questions": questions,
        "rating_anchors": ANCHORS,
        "practice_handoff": mapping["dependencies"],
    }


def _design_start(brief):
    text = (brief["objective"] + " " + brief.get("industry", "")).casefold()
    title, helper, own, delivery = next(
        (entry[1:] for entry in STARTERS if any(term in text for term in entry[0])),
        ("Business Outcome Owner", "Delivery Specialist", "own the objective and critical decisions",
         "deliver agreed work on the critical path"),
    )
    return {
        "basis": "Provisional role shapes. Check ownership, workload, skills, pay and capacity with the client.",
        "role_shapes": [
            {"title": title, "contribution": own, "seniority": "Accountable lead",
             "employment_type": brief.get("employment_preference", "undecided"),
             "priority": 10, "depends_on": []},
            {"title": helper, "contribution": delivery, "seniority": "Specialist",
             "employment_type": brief.get("employment_preference", "undecided"),
             "priority": 6, "depends_on": [title]},
        ],
        "scenarios_to_calibrate": {
            "lean": {"owned_slots": 1, "specialist_slots": 0,
                     "condition": "An existing owner or the lead can absorb delivery work."},
            "balanced": {"owned_slots": 1, "specialist_slots": 1,
                         "condition": "Separate accountability and delivery to cover the expected workload."},
            "growth": {"owned_slots": 1, "specialist_slots": 2,
                       "condition": "Add delivery capacity after sustained demand exceeds the approved baseline."},
        },
    }


def plan(brief):
    roles = validate_brief(brief)
    order = topological_order(roles)
    threshold = brief.get("volume_threshold", 20)
    budget = brief.get("budget")
    scenarios = {}
    for scenario in SCENARIOS:
        counts = {key: scenario_count(roles[key], scenario) for key in order}
        selected = {key: count for key, count in counts.items() if count}
        priced = {
            key: cost_cents(roles[key].get("planned_cost"), roles[key], budget)
            for key in selected
        }
        known = sum((priced[key] or 0) * count for key, count in selected.items())
        missing = [key for key, price in priced.items() if price is None]
        gaps = {
            key: [dependency for dependency in roles[key].get("depends_on", []) if dependency not in selected]
            for key in selected
        }
        scenarios[scenario] = {
            "headcount": sum(selected.values()), "roles": selected,
            "known_cost": known / 100, "unpriced_roles": missing,
            "budget_status": (
                "unavailable" if not budget else
                "over_budget" if known > budget_cents(budget) else
                "partial_cost" if missing else "within_budget"
            ),
            "dependency_gaps": {key: value for key, value in gaps.items() if value},
        }
    workstreams = {}
    for key in order:
        role = roles[key]
        mapping = route(role, brief, threshold)
        workstreams[key] = {
            "business_role": role, "recruitment_practices": mapping,
            "website_delivery_baseline": website_estimate(mapping["primary"], brief.get("immediate_website_sprint", False)),
        }
        if not brief.get("market_study_only"):
            workstreams[key].update(sourcing=_sourcing(role, brief), execution=_execution(role, mapping))
    requested_capacity = brief.get("capacity")
    active_practices = {
        practice for stream in workstreams.values()
        for practice in [stream["recruitment_practices"]["primary"], *stream["recruitment_practices"]["supporting"]]
    } | ({MARKET} if brief.get("market_study_only") else set())
    rpo_workstream = (brief.get("recurring_demand", False) and brief.get("embedded_process_ownership", False)
                      and not brief.get("market_study_only"))
    if rpo_workstream:
        active_practices.add(RPO)
    questions = [question for key, question in QUESTIONS.items() if key not in brief]
    if brief.get("market_study_only"):
        questions = []
        if "location" not in brief:
            questions.append("Which regions and remote markets should the study compare?")
        if not roles:
            questions.append("Which role families, skills and levels should the study compare?")
        if "outcomes" not in brief:
            questions.append("What decision should the market evidence inform?")
    return {
        "objective": brief["objective"],
        "status": "market_study" if brief.get("market_study_only") else
                  "provisional" if not roles or not brief.get("selection_approval") else "calibrated",
        "intake": {
            "questions": questions,
            "assumptions": brief.get("assumptions", []),
            "provisional_role_design": None if roles or brief.get("market_study_only") or rpo_workstream else _design_start(brief),
        },
        "business_squad": {"hiring_order": order, "budget": budget, "scenarios": scenarios, "workstreams": workstreams},
        "recruitment_delivery_squad": {
            "practice_names": {key: PRACTICES[key] for key in sorted(active_practices)},
            "proposed_staff_by_practice": {key: list(DELIVERY_TEMPLATES[key]) for key in sorted(active_practices)},
            "staffing_basis": "Suggested recruiting responsibilities. Size or share roles based on observed capacity.",
            "rpo_workstream": {
                "practice": RPO,
                "rationale": "Recurring hiring and delegated process ownership.",
                "playbook": "references/practices/rpo.md",
                "website_baseline": website_estimate(RPO, brief.get("immediate_website_sprint", False)),
            } if rpo_workstream else None,
            "capacity": simulate_funnel(requested_capacity) if requested_capacity and not brief.get("market_study_only") else None,
            "capacity_inputs_needed": [] if requested_capacity or brief.get("market_study_only") else
                ["Hiring window", "Role or workstream start target", "Weekly sourcing flow",
                 "Stage conversions", "People and weekly per-person screening, interview, offer and onboarding capacities"],
        },
        "market_study": {
            "output": "Dated source ledger, comparable geography and compensation, feasibility and alternatives",
            "playbook": "references/practices/talent-pool-analysis.md",
        } if brief.get("market_study_only") else None,
    }
