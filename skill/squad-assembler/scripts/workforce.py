"""Validate and compare workforce configurations, independently of candidate matching."""

from hashlib import sha256
from itertools import islice, product
from math import ceil

from compensation import checked_estimate, combine, dec, display, price
from contracts import InputError, index_unique, read_json, validate
from discovery import REFERENCES
from planning import budget_cents, topological_order, validate_brief
from practices import date_value


RULES = read_json(REFERENCES / "optimization-rules.json")
RECRUIT_MODES = RULES["employment_modes"]
MODES = set(RECRUIT_MODES) | {"undecided"}


def _legacy_options(role):
    result = []
    count_options = (("balanced", role["headcount"]), ("lean", role.get("lean_headcount", role["headcount"])),
                     ("growth", role.get("growth_headcount", role["headcount"])))
    counts = set()
    for name, count in count_options:
        if count in counts:
            continue
        counts.add(count)
        item = {"id": name, "mode": role["employment_type"] if count else "defer", "headcount": count,
                "rationale": f"Use the supplied {name} staffing level.", "costs_complete": count == 0}
        if count and (cost := role.get("planned_cost")):
            item["costs"] = [{
                "component": "contract_fees" if item["mode"] == "contract" else "base_pay",
                "currency": cost["currency"], "basis": cost["basis"],
                "timing": "recurring" if cost["basis"] in {"annual", "monthly"} else "mandate",
                "scope": "per_person", "low": cost["amount"], "typical": cost["amount"], "high": cost["amount"],
                "units": {"mandate": role["budget_units"][cost["basis"]]}
                         if cost["basis"] in role.get("budget_units", {}) else {},
                "benchmark": {"kind": "client_input", "source": "brief.roles.planned_cost",
                              "limitations": "Single planning value. Additional employment costs are unpriced."},
            }]
        result.append(item)
    return result


def _checked_options(role, profile, client, capabilities, roles):
    options = profile.get("options") or _legacy_options(role)
    index_unique(options, "id", f"option ID for {role['id']}")
    options = sorted(options, key=lambda item: (item["id"] != "balanced", item["id"]))
    if role["id"] in client.get("choice_overrides", {}):
        selected = client["choice_overrides"][role["id"]]
        options = [option for option in options if option["id"] == selected]
        if not options:
            raise InputError(f"{role['id']}: unknown choice override {selected}")
    for option in options:
        mode = option["mode"]
        if (mode in MODES) != bool(option["headcount"]):
            raise InputError(f"{role['id']}/{option['id']}: workforce mode and headcount conflict")
        if mode == "defer" and (option.get("capabilities") or option.get("weekly_capacity_hours") or option.get("shared_hours")):
            raise InputError(f"{role['id']}/{option['id']}: deferred work cannot provide capacity")
        if option.get("costs_complete") and mode in RECRUIT_MODES and not any(
            item["component"] in RULES["direct_components"] for item in option.get("costs", [])
        ):
            raise InputError(f"{role['id']}/{option['id']}: complete hiring cost needs a direct cost estimate")
        unknown = set(option.get("capabilities", [])) - capabilities
        if unknown:
            raise InputError(f"{role['id']}: unknown capability {min(unknown)}")
        unknown = set(option.get("shared_hours", {})) - client.get("shared_hours_available", {}).keys()
        if unknown:
            raise InputError(f"{role['id']}: unknown shared resource {min(unknown)}")
        if set(option.get("dependencies", [])) - roles.keys():
            raise InputError(f"{role['id']}: unknown option dependency")
        for item in option.get("costs", []):
            checked_estimate(item)
    return options


def _finish_days(order, active, dependencies, options):
    result = {}
    for key in order:
        if key not in active:
            continue
        durations = [result.get(parent) for parent in dependencies[key]]
        days = options[key].get("ready_days")
        result[key] = None if days is None or None in durations else days + max(durations, default=0)
    return result


class WorkforceModel:
    def __init__(self, client):
        self.client = client
        self.brief = client["brief"]
        self.roles = validate_brief(self.brief)
        self.profiles = index_unique(client.get("profiles", []), "role_id", "role profile")
        self.capabilities = index_unique(client.get("capabilities", []), "id", "capability")
        for key in set(self.profiles) | client.get("choice_overrides", {}).keys():
            if key not in self.roles:
                raise InputError(f"unknown role: {key}")
        self.currency = client.get("currency") or self.brief.get("budget", {}).get("currency")
        if self.currency and self.brief.get("budget", {}).get("currency", self.currency) != self.currency:
            raise InputError("planning currency must match the approved budget currency")
        self.budget = self.brief.get("budget")
        self.budget_scope = client.get("budget_control")
        self.window = client.get("start_window_days")
        if self.window is None and client.get("hiring_deadline") and client.get("planning_start"):
            self.window = max(0, (date_value(client["hiring_deadline"]) - date_value(client["planning_start"])).days)
        self.support = {key: self.profiles.get(key, {}) for key in self.roles}
        self._validate_graphs()
        self.options = {key: _checked_options(role, self.support[key], client, self.capabilities.keys(), self.roles)
                        for key, role in self.roles.items()}
        for item in client.get("shared_costs", []):
            checked_estimate(item)
        self.shared = price(client.get("shared_costs", []), 1, self.currency, client.get("mandate_months"),
                            client.get("shared_costs_complete", False))
        self.prices = {(key, option["id"]): price(option.get("costs", []), option["headcount"], self.currency,
                       client.get("mandate_months"), option.get("costs_complete", False))
                       for key, group in self.options.items() for option in group}

    def _validate_graphs(self):
        graph = {}
        for key, role in self.roles.items():
            profile = self.support[key]
            manager = profile.get("reports_to", "leadership")
            if manager != "leadership" and manager not in self.roles:
                raise InputError(f"{key}: unknown reporting manager {manager}")
            if set(profile.get("capabilities", [])) - self.capabilities.keys():
                raise InputError(f"{key}: unknown capability in role profile")
            graph[key] = {"priority": role["priority"], "depends_on": [manager] if manager != "leadership" else []}
        try:
            topological_order(graph)
        except InputError as error:
            raise InputError(f"reporting hierarchy: {error}") from error
        cap_graph = {key: {"priority": 1, "depends_on": cap.get("dependencies", [])}
                     for key, cap in self.capabilities.items()}
        try:
            self.capability_order = topological_order(cap_graph)
        except InputError as error:
            raise InputError(f"capability dependency: {error}") from error

    def evaluate(self, options):
        active = {key for key, option in options.items() if option["mode"] != "defer"}
        prerequisites = {}
        graph = {}
        hard = []
        conditional = []
        assumptions = list(self.brief.get("assumptions", []))
        shared_use = dict.fromkeys(self.client.get("shared_hours_available", {}), dec(0))
        workload = {}
        coverage = {key: {"description": value["description"], "essential": value["essential"],
                          "existing_owners": value.get("existing_owners", []), "workstreams": []}
                    for key, value in self.capabilities.items()}
        composition, total_costs, direct_costs = [], [self.shared[0]], [self.shared[1]]
        peak_shortage = dec(0)
        for key, option in options.items():
            role = self.roles[key]
            profile = self.support[key]
            mode = option["mode"]
            assumed = option.get("assumptions", [])
            assumptions.extend(assumed)
            price_data, direct, breakdown = self.prices[key, option["id"]]
            total_costs.append(price_data)
            direct_costs.append(direct)
            if key in active or breakdown:
                composition.append({"role_id": key, "option_id": option["id"], "mode": mode,
                                    "headcount": option["headcount"], "rationale": option["rationale"],
                                    "tradeoffs": option.get("tradeoffs", []), "cost": display(price_data),
                                    "cost_breakdown": [_display_item(line) for line in breakdown]})
            parents = list(dict.fromkeys([*role.get("depends_on", []), *option.get("dependencies", [])]))
            prerequisites[key] = parents
            graph[key] = {"priority": role["priority"], "depends_on": [parent for parent in parents if parent in active]}
            if profile.get("allowed_modes") and mode not in profile["allowed_modes"]:
                hard.append(f"{key}: {mode} conflicts with the allowed delivery modes.")
            minimum = profile.get("minimum_hires", role["headcount"] if profile.get("origin") == "client_required" else 0)
            if option["headcount"] < minimum:
                hard.append(f"{key}: requires at least {minimum} new people.")
            for pool, hours in option.get("shared_hours", {}).items():
                shared_use[pool] += dec(hours)
            work = profile.get("workload")
            if work:
                demand = dec(work["units_per_week"]) * dec(work["minutes_per_unit"]) / 60 + dec(work.get("overhead_hours_week", 0))
                capacity = (dec(option["weekly_capacity_hours"]) if "weekly_capacity_hours" in option else
                            dec(0) if mode == "defer" else
                            dec(work["productive_hours_per_person"]) * option["headcount"]
                            if "productive_hours_per_person" in work and mode in MODES else
                            sum(map(dec, option["shared_hours"].values())) if option.get("shared_hours") else None)
                productive = work.get("productive_hours_per_person")
                minimum_people = ceil(demand / dec(productive)) if productive else None
                gap = max(dec(0), demand - capacity) if capacity is not None else None
                if "peak_hours_week" in work and capacity is not None:
                    peak_shortage += max(dec(0), dec(work["peak_hours_week"]) - capacity)
                workload[key] = {"required_hours_week": float(demand),
                                 "capacity_hours_week": float(capacity) if capacity is not None else None,
                                 "gap_hours_week": float(gap) if gap is not None else None,
                                 "minimum_people_at_productive_hours": minimum_people}
                if gap:
                    (hard if self.client.get("workload_hard_limit", True) else conditional).append(
                        f"{key}: scoped workload exceeds capacity by {gap:.2f} hours per week.")
                elif gap is None and demand:
                    conditional.append(f"{key}: available productive hours are unverified.")
            if key not in active:
                continue
            if mode == "undecided":
                conditional.append(f"{key}: engagement model is unresolved.")
            for capability in option.get("capabilities", profile.get("capabilities", [])):
                coverage[capability]["workstreams"].append(key)
            manager = profile.get("reports_to", "leadership")
            if manager != "leadership" and manager not in active:
                conditional.append(f"{key}: reporting owner {manager} is deferred.")
            inactive = set(parents) - active
            if inactive:
                hard.append(f"{key}: dependencies not staffed: {', '.join(sorted(inactive))}.")
            for item in profile.get("prerequisites", []):
                if item["status"] != "ready":
                    target = hard if item["status"] == "blocked" else conditional
                    target.append(f"{key}: {item['description']} ({item['status']}, owner {item['owner']}).")
        for pool, used in sorted(shared_use.items()):
            if used > dec(self.client["shared_hours_available"][pool]):
                hard.append(f"{pool}: {used} shared hours requested against {self.client['shared_hours_available'][pool]} available.")
        for key in self.capability_order:
            item = coverage[key]
            missing = [dependency for dependency in self.capabilities[key].get("dependencies", [])
                       if not coverage[dependency]["covered"]]
            item.update(covered=bool(item["workstreams"] or item["existing_owners"]) and not missing,
                        overlap=len(item["workstreams"]) + len(item["existing_owners"]) > 1, unmet_dependencies=missing)
            if item["essential"] and not item["covered"]:
                hard.append(f"{key}: essential capability is uncovered.")
        try:
            order = topological_order(graph)
            ready = _finish_days(order, active, prerequisites, options)
        except InputError as error:
            hard.append(str(error))
            order, ready = [], {}
        if self.window is not None:
            if any(value is not None and value > self.window for value in ready.values()):
                hard.append("A workstream's modeled lead time exceeds the staffing window.")
            if active and (not ready or None in ready.values()):
                conditional.append("A workstream lacks an applicable lead-time estimate.")
        latest = None if None in ready.values() else max(ready.values(), default=0) if len(ready) == len(active) else None
        total = combine(total_costs)
        direct = combine(direct_costs)
        cost_key = self.budget_scope or {"period": "mandate" if self.client.get("mandate_months") else "annual",
                                        "coverage": "total_workforce"}
        scoped = direct if cost_key["coverage"] == "direct_compensation" else total
        relevant = dict(scoped[cost_key["period"]])
        include_setup = cost_key.get("include_setup", cost_key["period"] == "mandate")
        if include_setup and cost_key["period"] != "setup":
            relevant["low"] += scoped["setup"]["low"]
            relevant["high"] += scoped["setup"]["high"]
            relevant["complete"] = relevant["complete"] and scoped["setup"]["complete"]
        if self.budget:
            if not self.budget_scope:
                conditional.append("The approved budget needs an explicit cost period and component scope.")
            elif relevant["low"] > budget_cents(self.budget):
                hard.append("Known low cost exceeds the approved budget.")
            elif relevant["high"] > budget_cents(self.budget):
                conditional.append("The high cost estimate exceeds the approved budget.")
            elif not relevant["complete"]:
                conditional.append("The budget comparison is incomplete because costs or period units are unpriced.")
        elif self.client.get("cost_required"):
            conditional.append("The client requires a budget comparison and has not established a comparable ceiling.")
        headcount = sum(option["headcount"] for option in options.values())
        if "max_new_headcount" in self.client and headcount > self.client["max_new_headcount"]:
            hard.append("New headcount exceeds the approved ceiling.")
        token = "|".join(f"{key}:{options[key]['id']}" for key in sorted(options))
        return {
            "id": "config-" + sha256(token.encode()).hexdigest()[:16],
            "composition": composition, "new_headcount": headcount,
            "cost": display(total), "direct_cost": display(direct), "currency": self.currency,
            "shared_cost_breakdown": [_display_item(line) for line in self.shared[2]],
            "budget_comparison": {"period": cost_key["period"], "coverage": cost_key["coverage"],
                                  "limit": self.budget["amount"] if self.budget else None,
                                  "known_low": relevant["low"] / 100, "known_high": relevant["high"] / 100,
                                  "complete": relevant["complete"], "includes_setup": include_setup or cost_key["period"] == "setup"},
            "feasibility": "infeasible" if hard else "conditional" if conditional else "feasible",
            "capabilities": coverage, "hard_failures": hard, "conditions": conditional, "workload": workload,
            "shared_hours_used": {key: float(hours) for key, hours in shared_use.items()},
            "ready_days": latest, "ready_by_workstream": ready, "dependency_order": order,
            "dependencies": prerequisites, "peak_shortfall_hours": float(peak_shortage),
            "management_complexity": {"active_workstreams": len(active),
                                      "external_workstreams": sum(options[key]["mode"] in {"agency", "consultant", "freelance"}
                                                                  for key in active)},
            "assumptions": list(dict.fromkeys(assumptions)),
            "advantages": [item["rationale"] for item in composition],
            "disadvantages": list(dict.fromkeys([*conditional, *hard, *[tradeoff for item in composition
                                                                        for tradeoff in item["tradeoffs"]]])),
        }


def _display_item(line):
    return {"estimate": line["estimate"], "cost": display(line["cost"])}


def _priorities(item):
    cap_gaps = sum(value["essential"] and not value["covered"] for value in item["capabilities"].values())
    return {"feasible": 0, "conditional": 1, "infeasible": 2}[item["feasibility"]], cap_gaps, len(item["hard_failures"])


def _efficiency(item):
    return (item["ready_days"] is None, item["ready_days"] or 0, item["peak_shortfall_hours"],
            sum((value["gap_hours_week"] or 0) for value in item["workload"].values()))


def _budget(item):
    data = item["budget_comparison"]
    return not data["complete"], data["known_high"] if data["complete"] else 0


def configurations(client):
    model = WorkforceModel(client)
    keys = list(model.roles)
    limit = client.get("max_evaluations", RULES["default_max_evaluations"])
    choices = product(*(model.options[key] for key in keys))
    finalists = []
    rejected = {}
    best_rank = None
    evaluated = 0
    for selection in islice(choices, limit):
        evaluated += 1
        result = model.evaluate(dict(zip(keys, selection)))
        rank = _priorities(result)
        blockers = result["hard_failures"] or result["conditions"]
        if blockers:
            key = (result["feasibility"], blockers[0])
            if key not in rejected and len(rejected) < 8:
                rejected[key] = {field: result[field] for field in (
                    "id", "feasibility", "ready_days", "budget_comparison", "hard_failures", "conditions")}
                rejected[key]["choices"] = {role: option["id"] for role, option in zip(keys, selection)}
        if best_rank is None or rank < best_rank:
            best_rank = rank
            finalists.clear()
        if rank == best_rank:
            finalists.append({
                "selection": selection, "id": result["id"], "efficiency": _efficiency(result), "budget": _budget(result),
                "headcount": result["new_headcount"], "external": result["management_complexity"]["external_workstreams"],
            })
    truncated = next(choices, None) is not None
    e_ranks = {value: rank for rank, value in enumerate(sorted({item["efficiency"] for item in finalists}))}
    b_ranks = {value: rank for rank, value in enumerate(sorted({item["budget"] for item in finalists}))}
    efficiency = min(finalists, key=lambda item: (item["efficiency"], item["budget"], item["headcount"], item["id"]))
    budget = min(finalists, key=lambda item: (item["budget"], item["efficiency"], item["headcount"], item["id"]))

    def compromise(item):
        e_cost, b_cost = e_ranks[item["efficiency"]], b_ranks[item["budget"]]
        return max(e_cost, b_cost), e_cost + b_cost, item["external"], item["headcount"], b_cost, item["id"]

    balanced = min(finalists, key=compromise)
    picks = {"efficiency_first": efficiency, "budget_first": budget, "balanced": balanced}
    distinct = {item["id"]: item["selection"] for item in picks.values()}
    unique = {key: model.evaluate(dict(zip(keys, selection))) for key, selection in distinct.items()}
    for result in unique.values():
        validate(result, "squad-configuration")
    return list(unique.values()), {key: item["id"] for key, item in picks.items()}, {
        "evaluated": evaluated, "limit": limit, "status": "search_limit" if truncated else "complete",
        "distinct_strategies": len(unique),
        "reason_for_overlap": "Multiple objectives select the same option under the supplied metrics and constraints."
                              if len(unique) < 3 else None,
        "other_constraint_examples": [example for example in rejected.values() if example["id"] not in unique],
        "model": RULES["strategies"],
    }
