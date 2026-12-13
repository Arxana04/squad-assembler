"""Build a versioned consulting report and bind client approval to its configuration."""

from copy import deepcopy
from hashlib import sha256
import json

from compensation import dec
from contracts import InputError, validate
from discovery import discover
from planning import plan, validate_brief
from practices import date_value
from workforce import RECRUIT_MODES, configurations


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                             allow_nan=False).encode()).hexdigest()


def _recruiting_brief(client, configuration):
    brief = deepcopy(client["brief"])
    brief.pop("selection_approval", None)
    if configuration is None:
        return brief
    original = {role["id"]: role for role in brief["roles"]}
    selected = []
    for row in configuration["composition"]:
        if row["mode"] not in RECRUIT_MODES:
            continue
        role = original[row["role_id"]]
        role.update(employment_type=RECRUIT_MODES[row["mode"]], headcount=row["headcount"])
        role.pop("lean_headcount", None)
        role.pop("growth_headcount", None)
        if brief.get("budget") and (control := client.get("budget_control")):
            role["budget_units"] = {}
            payable = [line["estimate"] for line in row["cost_breakdown"]
                       if line["estimate"]["component"] in {"base_pay", "contract_fees"}
                       and line["estimate"]["scope"] == "per_person"
                       and line["estimate"]["currency"] == brief["budget"]["currency"]]
            if payable:
                estimate = payable[0]
                period = control["period"]
                quantity = estimate.get("units", {}).get(period)
                if quantity is None and estimate["timing"] == "recurring":
                    months = {"monthly": 1, "annual": 12, "mandate": client.get("mandate_months"), "setup": None}[period]
                    if months is not None and estimate["basis"] in {"annual", "monthly"}:
                        quantity = months / 12 if estimate["basis"] == "annual" else months
                if quantity is None and estimate["timing"] == "mandate" and estimate["basis"] == "fixed" and period == "mandate":
                    quantity = 1
                role["budget_units"] = {estimate["basis"]: quantity} if quantity is not None and quantity > 0 else {}
        selected.append(role)
    selected_ids = {role["id"] for role in selected}
    for role in selected:
        # Non-recruitment dependencies are represented in the upstream operational plan.
        parents = configuration["dependencies"][role["id"]] if configuration["dependency_order"] else role.get("depends_on", [])
        role["depends_on"] = [key for key in parents if key in selected_ids]
    brief["roles"] = selected
    return brief


def _protocol(role, profile):
    responsibilities = role["responsibilities"]
    output = role["outcome"]
    first = responsibilities[0]
    suggested = {
        "daily": [f"Triage and execute work related to {first.rstrip('.')} against the active work queue."],
        "weekly": [f"Demonstrate progress toward {output.rstrip('.')} and review blocked handoffs."],
        "monthly": [f"Review results and recurring exceptions against {output.rstrip('.')}."],
        "inputs": [f"Approved priorities for {role['title']}", "Current work and exception log"],
        "steps": [f"Confirm acceptance conditions for {first.rstrip('.')}.", *responsibilities,
                  f"Record delivered work and unresolved items affecting {output.rstrip('.')}."],
        "quality_checks": [f"Compare completed work against the agreed acceptance criteria for {output.rstrip('.')}."],
        "approvals": [f"{profile.get('approver', 'Leadership')} approves changes to scope, spend and commitments."],
        "handoffs": [f"For {first.rstrip('.')}, record the receiving owner, due date and next action."],
        "exceptions": ["Log the exception, impact and next decision. Escalate unresolved scope or risk to the approver."],
        "automation": ["Template repeated intake and routine status summaries once the team verifies the workflow."],
        "tools": ["Use the approved existing work tracker, shared documents and communication channel."],
        "escalation": [f"{profile.get('approver', 'Leadership')} handles cross-team priority and control conflicts."],
        "priorities": [f"Protect the next deliverable tied to {output.rstrip('.')} before accepting discretionary work."],
    }
    supplied = profile.get("procedure", {})
    return {"basis": "Proposed protocol. Confirm locally with the role owner.",
            **{key: supplied.get(key, value) for key, value in suggested.items()}}


def _roles(client, configuration, recruiting):
    if configuration is None:
        return {}
    original = {item["id"]: item for item in client["brief"]["roles"]}
    profiles = {item["role_id"]: item for item in client.get("profiles", [])}
    rows = {row["role_id"]: row for row in configuration["composition"]}
    result = {}
    for key, row in rows.items():
        if row["mode"] == "defer":
            continue
        role, profile = original[key], profiles.get(key, {})
        workstream = recruiting["business_squad"]["workstreams"].get(key, {})
        result[key] = {
            "role": role["title"], "headcount": row["headcount"], "seniority": role["seniority"],
            "employment_model": row["mode"], "reason": profile.get("necessity", row["rationale"]),
            "origin": profile.get("origin", "proposed"),
            "expected_contribution": role["outcome"], "responsibilities": role["responsibilities"],
            "essential": [item["label"] for item in role["criteria"] if item["level"] == "mandatory"],
            "preferred": [item["label"] for item in role["criteria"] if item["level"] == "preferred"],
            "experience": role.get("experience_filter"), "compensation": row["cost_breakdown"],
            "reports_to": profile.get("reports_to", "leadership"), "hiring_priority": role["priority"],
            "recruitment_practice": workstream.get("recruitment_practices"),
            "dependencies": configuration["dependencies"][key],
            "prerequisites": profile.get("prerequisites", []),
            "if_unfilled": profile.get("unfilled_effect", f"Assign an interim owner for this outcome: {role['outcome']}"),
            "alternatives": [{"option_id": item["id"], "mode": item["mode"], "rationale": item["rationale"],
                              "tradeoffs": item.get("tradeoffs", [])}
                             for item in profile.get("options", []) if item["id"] != row["option_id"]],
            "operating_protocol": _protocol(role, profile),
            "performance_indicators": profile.get("performance_indicators") or [{
                "name": "Accepted deliverables", "definition": f"Accepted outputs supporting {role['outcome']}",
                "data_source": "Agreed work tracker and owner review", "cadence": "Weekly",
                "target_basis": "Establish baseline before setting a target",
            }],
            "responsibility_allocation": {"responsible": (
                row["rationale"] if row["mode"] in {"existing", "automation", "agency"} else role["title"]),
                "accountable": profile.get("approver", profile.get("reports_to", "leadership")),
                "consulted": profile.get("consulted", configuration["dependencies"][key]),
                "informed": profile.get("informed", ["leadership"])},
            "scaling_trigger": profile.get("scaling_trigger",
                                          "Revisit staffing when recurring demand exceeds verified productive capacity after workflow improvements."),
        }
    return result


def _roadmap(client, roles, recruitment):
    if not roles:
        return []
    duration = client.get("duration_days", 90)
    if duration <= 3:
        return [{"by_day": duration, "owner": "Workstream owner",
                 "milestones": ["Confirm ownership and access", "Execute and verify the scoped deliverable",
                                "Hand off open items and close temporary access"]}]
    checkpoints = (30, 60, 90) if duration >= 90 else (max(1, duration // 3), (2 * duration) // 3, duration)
    owners = list(roles)
    return [
        {"by_day": checkpoints[0], "owner": "Business sponsor and staffing owner",
         "milestones": ["Approve controls and operating inputs",
                        "Open approved requisitions and reserve onboarding capacity" if recruitment else
                        "Confirm current-owner availability and handoffs", f"Confirm ownership for {', '.join(owners)}"]},
        {"by_day": checkpoints[1], "owner": "Role and onboarding owners",
         "milestones": ["Onboard or transition responsibilities", "Pilot the first deliverable and record baseline quality and throughput"]},
        {"by_day": checkpoints[2], "owner": "Business sponsor",
         "milestones": ["Review workload, capability gaps and early outcomes",
                        "Stabilize critical workflows and set the handoff or scaling decision"]},
    ]


def _hiring_sequence(roles, configuration, recruiting):
    if configuration is None:
        return []
    hiring = set(recruiting["business_squad"]["workstreams"])
    waves = {}
    for key in configuration["dependency_order"]:
        if key not in roles:
            continue
        parents = configuration["dependencies"][key]
        stage = 1 + max((waves.get(parent, 0) for parent in parents), default=0)
        waves[key] = stage
    return [{"phase": phase, "parallel_roles": [key for key in waves if key in hiring and waves[key] == phase],
             "reason": "Start independent, higher-priority roles together." if phase == 1 else
                       "Sequence dependent work after prerequisite owners and inputs are ready."}
            for phase in sorted({waves[key] for key in hiring if key in waves})]


def _risks(config, discovery):
    entries = []
    if config:
        for description in config["hard_failures"] + config["conditions"]:
            lower = description.casefold()
            mitigation = ("Reconcile scope, cost units and quotes, or obtain approval for a changed mandate."
                          if "cost" in lower or "budget" in lower else
                          "Assign a dependency owner, confirm dates and capacity, and test a phased or alternative delivery option.")
            entries.append({"risk": description, "mitigation": mitigation,
                            "action": "required_change" if description in config["hard_failures"] else "verification"})
        for key, capability in config["capabilities"].items():
            if capability["essential"] and (len(capability["existing_owners"]) + len(capability["workstreams"])) == 1:
                entries.append({"risk": f"{key}: a single owner or workstream covers an essential capability.",
                                "mitigation": "Assign backup coverage, access and a tested handoff.",
                                "action": "continuity_improvement"})
    entries.extend({"risk": f"Unresolved discovery: {key}", "mitigation": "Confirm the fact or use explicitly scoped scenarios.",
                    "action": "required_change" if key in discovery["blocking_fields"] else "verification"}
                   for key in discovery["unresolved"])
    return entries


def master_plan(client):
    readiness = discover(client)
    brief = client["brief"]
    market = readiness["mandate"] == "market"
    items, strategies, search = ([], dict.fromkeys(("efficiency_first", "budget_first", "balanced")), {})
    if not market and brief.get("roles"):
        items, strategies, search = configurations(client)
    preferred = next((item for item in items if item["id"] == strategies["balanced"]), None)
    status = ("market_study" if market else "infeasible" if preferred and preferred["feasibility"] == "infeasible" else
              "provisional" if readiness["status"] != "ready" or preferred is None or
              preferred["feasibility"] == "conditional" else "ready")
    choice = None if status == "infeasible" or readiness["status"] == "blocked" else preferred
    basis = ("Resolve decision-critical discovery before selecting a configuration." if readiness["status"] == "blocked" else
             "Analyze market feasibility before opening recruiting workstreams." if market else
             "Change the limiting requirements before choosing a configuration." if status == "infeasible" else
             "Calibrate workstreams, existing capacity and role options before selecting a configuration." if choice is None else
             "Balanced minimizes the worse of the cost and execution ranks among the best feasibility tier.")
    recruiting = plan(_recruiting_brief(client, choice or preferred))
    if status == "infeasible" or readiness["status"] == "blocked":
        recruiting["status"] = "blocked"
    roles = _roles(client, choice or preferred, recruiting)
    for key, stream in recruiting["business_squad"]["workstreams"].items():
        stream["estimated_recruitment_timeline"] = {
            "workstream_ready_in_days": (choice or preferred or {}).get("ready_by_workstream", {}).get(key),
            "basis": "Supplied staffing lead-time inputs plus prerequisite lead times. Website displays remain historical.",
        }
    phases = _hiring_sequence(roles, choice or preferred, recruiting)
    result = {
        "version": 1, "client_digest": digest(client), "status": status, "objective": brief["objective"],
        "discovery": readiness,
        "executive_summary": basis,
        "provisional_squad_design": recruiting["intake"]["provisional_role_design"] if not brief.get("roles") else None,
        "requirements": {key: value for key, value in brief.items() if key not in {"roles", "selection_approval"}},
        "timeline": {key: client[key] for key in ("planning_start", "hiring_deadline", "launch_date", "duration_days") if key in client},
        "configurations": items, "strategies": strategies, "configuration_search": search,
        "recommendation": {"configuration_id": choice["id"] if choice else None, "rationale": basis,
                           "conditional_on": choice["conditions"] if choice else [],
                           "tradeoffs": choice["disadvantages"] if choice else [],
                           "revisit_if": (["The approved cost cap or staffing deadline changes.",
                                          "New evidence changes existing capacity, lead times or scope."]
                                          if choice else []),
                           "alternative_differences": [
                               {"id": item["id"], "readiness_days": item["ready_days"], "new_headcount": item["new_headcount"],
                                "cost_comparison": item["budget_comparison"], "feasibility": item["feasibility"]}
                               for item in items if not choice or item["id"] != choice["id"]
                           ] + search.get("other_constraint_examples", [])},
        "roles": roles, "hierarchy": {key: value["reports_to"] for key, value in roles.items()},
        "management": {
            "leadership": "Own priorities, budget exceptions, control boundaries and unresolved cross-team decisions.",
            "delegation": "Give workstream owners authority for routine delivery and handoffs within approved scope.",
            "communication": "Use a shared work and decision log, a concise weekly review, and immediate escalation for material blockers.",
            "cadence_basis": "Proposed default. Adapt to shift handoffs, regulated activity and actual approval delay.",
            "client_context": client.get("management_notes", []),
            "scaling_triggers": [*client.get("scaling_triggers", []),
                                 *[{"role_id": key, "trigger": item["scaling_trigger"]} for key, item in roles.items()]],
            "consultant_opinion": (basis if not choice else
                "Confirm the owners and conditions above. Expand when measured demand and dependency delays justify capacity."),
        } if not market else {},
        "hiring_sequence": phases, "roadmap": _roadmap(client, roles, phases),
        "risks": _risks(choice or preferred, readiness),
        "recruitment": recruiting,
        "optional_resume_intake": ("Approve the selected configuration, then import authorized files into a private case directory."
                                   if any(item.get("recruitment_practice") for item in roles.values()) else None),
    }
    validate(result, "master-plan")
    return result


def _selection(report, selection):
    key = report["strategies"].get(selection, selection)
    result = next((item for item in report["configurations"] if item["id"] == key), None)
    if not result:
        raise InputError("unknown or unavailable workforce configuration")
    return result


def _approval_for(report, selection, reviewer, date, accept_conditions):
    reviewer = reviewer.strip()
    if not reviewer or len(reviewer) > 240 or not isinstance(date, str) or date_value(date) is None:
        raise InputError("approval requires a reviewer and approval date")
    config = _selection(report, selection)
    if config["feasibility"] == "infeasible" or report["discovery"]["status"] == "blocked":
        raise InputError("resolve hard constraints or discovery blockers before approval")
    conditional = config["feasibility"] == "conditional" or report["discovery"]["status"] != "ready"
    if conditional and not accept_conditions:
        raise InputError("configuration or discovery is provisional; review the conditions before explicitly accepting them")
    return {"version": 1, "client_digest": report["client_digest"], "configuration_id": config["id"],
            "configuration_digest": digest(config), "reviewer": reviewer, "date": date,
            "accepted_conditions": conditional,
            "conditions": config["conditions"] + report["discovery"]["unresolved"]}


def approve(client, selection, reviewer, date, accept_conditions=False):
    return _approval_for(master_plan(client), selection, reviewer, date, accept_conditions)


def approved_brief(client, approval, for_allocation=False):
    if not isinstance(approval, dict) or approval.get("version") != 1:
        raise InputError("invalid configuration approval record")
    if approval.get("client_digest") != digest(client):
        raise InputError("stale configuration approval; the current client brief has changed")
    if type(approval.get("accepted_conditions")) is not bool or not isinstance(approval.get("reviewer"), str):
        raise InputError("invalid configuration approval record")
    report = master_plan(client)
    current = _approval_for(report, approval.get("configuration_id"), approval["reviewer"], approval.get("date"),
                            approval["accepted_conditions"])
    if current != approval:
        raise InputError("stale or altered configuration approval; approve the current plan")
    config = _selection(report, approval["configuration_id"])
    brief = _recruiting_brief(client, config)
    if not brief["roles"]:
        raise InputError("the approved configuration has no recruiting roles")
    brief["selection_approval"] = {"reviewer": approval["reviewer"], "date": approval["date"]}
    # Legacy allocator prices candidate compensation only. An all-in or consumed workforce budget is not a candidate pay ceiling.
    budget = brief.get("budget")
    if budget:
        rows = {row["role_id"]: row for row in config["composition"]}
        controlled_period = client.get("budget_control", {}).get("period")
        comparison = config["budget_comparison"]
        if controlled_period is None or not comparison["complete"]:
            if for_allocation:
                raise InputError("complete the approved budget scope and employment costs before candidate allocation")
            brief.pop("budget")
        else:
            recruiting = {role["id"] for role in brief["roles"]}
            modeled_pay = sum(
                dec(line["cost"][controlled_period]["high"] or 0)
                for key in recruiting for line in rows[key]["cost_breakdown"]
                if line["estimate"]["component"] in {"base_pay", "contract_fees"}
                and line["estimate"]["scope"] == "per_person"
            )
            residual = dec(budget["amount"]) - (dec(comparison["known_high"]) - modeled_pay)
            if for_allocation and residual < 0:
                raise InputError("reserved costs alone exceed the approved budget")
            budget["amount"] = float(max(dec(0), residual))
            budget["scope"] = f"Candidate compensation remaining within {budget['scope']}"[:240]
    validate_brief(brief, for_matching=True)
    return brief
