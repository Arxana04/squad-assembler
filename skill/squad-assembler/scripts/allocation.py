"""Bounded deterministic team allocation over the same comparisons shown to reviewers."""

from collections import Counter
from decimal import Decimal
import sys

from contracts import InputError
from matching import match
from planning import SCENARIOS, budget_cents, scenario_count


def optimize(brief, pool, scenario, max_nodes=100000):
    if scenario not in SCENARIOS or not 1 <= max_nodes <= 2_000_000:
        raise InputError("invalid scenario or search node limit")
    comparisons = match(brief, pool)["comparisons"]
    roles = {role["id"]: role for role in brief["roles"]}
    counts = {key: scenario_count(role, scenario) for key, role in roles.items()}
    budget = brief.get("budget")
    cap = budget_cents(budget) if budget else None
    targets = set(brief.get("capability_targets", []))
    options = {}
    for key, results in comparisons.items():
        if not counts[key]:
            continue
        options[key] = sorted([
            (result["candidate_id"],
             int(Decimal(str(result["known_cost"])) * 100) if result["known_cost"] is not None else 0,
             frozenset(result["supported_capabilities"]),
             result["preferred_evidence_points"])
            for result in results if result["eligible_for_allocation_review"]
        ], key=lambda item: (-len(item[2] & targets), -item[3], item[1], item[0]))
    order = sorted(options, key=lambda key: (len(options[key]), -roles[key]["priority"], key))
    slots = [key for key in order for _ in range(min(counts[key], len(options[key])))]
    if len(slots) > 450 or len(slots) > sys.getrecursionlimit() - 60:
        raise InputError("allocation has too many fillable slots for exact search; split approved cohorts")
    role_end = {key: index + 1 for index, key in enumerate(slots)}
    role_bounds = {
        key: (min(item[1] for item in options[key]),
              frozenset().union(*(item[2] for item in options[key])) & targets,
              max(item[3] for item in options[key]))
        for key in role_end
    }
    remaining_priority = [0] * (len(slots) + 1)
    remaining_capabilities = [frozenset()] * (len(slots) + 1)
    remaining_points = [0] * (len(slots) + 1)
    remaining_min_cost = [0] * (len(slots) + 1)
    for index in range(len(slots) - 1, -1, -1):
        key = slots[index]
        min_cost, capabilities, max_points = role_bounds[key]
        remaining_priority[index] = remaining_priority[index + 1] + roles[key]["priority"]
        remaining_capabilities[index] = remaining_capabilities[index + 1] | capabilities
        remaining_points[index] = remaining_points[index + 1] + max_points
        remaining_min_cost[index] = remaining_min_cost[index + 1] + min_cost

    chosen = []
    used = set()
    best = ()
    best_score = (0, 0, 0, 0, 0)
    best_capabilities = frozenset()
    nodes = 0
    exhausted = False

    def visit(index, start, spent, priority, capabilities, points):
        nonlocal best, best_score, best_capabilities, nodes, exhausted
        if nodes == max_nodes:
            exhausted = True
            return
        nodes += 1
        score = (len(chosen), priority, len(capabilities & targets), points, -spent)
        if score > best_score:
            best = tuple(chosen)
            best_score = score
            best_capabilities = capabilities
        if index == len(slots):
            return
        # The optimistic bound ignores candidate exclusivity and stage-specific choices.
        bound = (len(chosen) + len(slots) - index, priority + remaining_priority[index],
                 len((capabilities | remaining_capabilities[index]) & targets),
                 points + remaining_points[index], -(spent + remaining_min_cost[index]))
        if bound <= best_score:
            return
        key = slots[index]
        for option in range(start, len(options[key])):
            candidate_id, price, skills, evidence = options[key][option]
            if candidate_id in used or (cap is not None and spent + price > cap):
                continue
            used.add(candidate_id)
            chosen.append((key, candidate_id, price, skills))
            next_start = option + 1 if index + 1 < role_end[key] else 0
            visit(index + 1, next_start, spent + price, priority + roles[key]["priority"],
                  capabilities | skills, points + evidence)
            chosen.pop()
            used.remove(candidate_id)
            if exhausted:
                return
        # Once one indistinguishable slot is skipped, skip the remainder of that role.
        visit(role_end[key], 0, spent, priority, capabilities, points)

    visit(0, 0, 0, 0, frozenset(), 0)
    assigned = Counter(key for key, _, _, _ in best)
    capability_coverage = {}
    for key, candidate_id, _, skills in sorted(best):
        for skill in sorted(skills):
            capability_coverage.setdefault(skill, []).append({"role_id": key, "candidate_id": candidate_id})
    return {
        "scenario": scenario,
        "status": "search_limit" if exhausted else "optimal",
        "objective": [*best_score[:4], -best_score[4]],
        "assignments": [{"role_id": key, "candidate_id": candidate_id,
                         "known_cost": price / 100 if budget else None}
                        for key, candidate_id, price, _ in sorted(best)],
        "unfilled": {key: count - assigned[key] for key, count in counts.items() if count > assigned[key]},
        "uncovered_capabilities": sorted(targets - best_capabilities),
        "capability_coverage": capability_coverage,
        "known_cost": -best_score[4] / 100 if budget else None,
        "budget": budget,
        "search_nodes": nodes,
        "candidate_counts": {
            key: {"eligible": len(options.get(key, [])), "compared": len(results)}
            for key, results in comparisons.items() if counts[key]
        },
        "dependency_gaps": {
            key: missing for key, count in assigned.items() if count
            and (missing := [dependency for dependency in roles[key].get("depends_on", []) if not assigned[dependency]])
        },
        "human_review_required": True,
    }
