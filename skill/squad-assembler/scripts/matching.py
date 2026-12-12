"""Compare submitted evidence against a human-approved, job-related role rubric."""

from functools import lru_cache
import re

from contracts import InputError, index_unique, validate
from planning import cost_cents, validate_brief
from practices import date_value
from resumes import norm


CATEGORIES = {
    "skill": {"skill", "experience", "responsibility", "project", "achievement"},
    "experience": {"experience", "responsibility", "project", "achievement"},
    "responsibility": {"experience", "responsibility", "project", "achievement"},
    "education": {"education"},
    "certification": {"certification"},
    "project": {"project", "experience"},
    "achievement": {"achievement", "project", "experience"},
}
NEGATION = re.compile(r"\b(?:no|not|never|without|lack(?:s|ed|ing)?|learning|studying|aspiring|"
                      r"plan(?:s|ning)? to|coursework in|in progress|expired)\b")
SPLIT = re.compile(r";|(?<=[.!?])\s+|,(?=\s*(?:but|however)\b)")
CAP_EVIDENCE = 3


@lru_cache(maxsize=4096)
def _phrase(term):
    return re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)")


def _hits(terms, text):
    return [term for term in terms if norm(term) and _phrase(norm(term)).search(text)]


def _check_criterion(criterion, evidence):
    matches = {"supported": [], "transferable": [], "verification_needed": []}
    allowed = CATEGORIES[criterion["category"]]
    context_terms = criterion.get("context_terms", [])
    for claim in evidence:
        related = _hits(criterion["terms"], norm(claim["text"]))
        related += _hits(criterion.get("transferable_terms", []), norm(claim["text"]))
        if not related or claim["category"] not in allowed:
            continue
        for fragment in SPLIT.split(norm(claim["text"])):
            direct = _hits(criterion["terms"], fragment)
            adjacent = _hits(criterion.get("transferable_terms", []), fragment)
            if not direct and not adjacent:
                continue
            context_ok = not context_terms or bool(_hits(context_terms, fragment))
            if not context_ok or NEGATION.search(fragment):
                status = "verification_needed"
            elif criterion["category"] in {"experience", "responsibility", "achievement", "project"} and claim["category"] in {"experience", "responsibility", "achievement", "project"} and not context_terms:
                # A title or bare keyword should not establish responsibility, experience or impact.
                status = "verification_needed"
            else:
                status = "supported" if direct else "transferable"
            item = {**claim, "matched_terms": direct or adjacent}
            if item not in matches[status] and len(matches[status]) < CAP_EVIDENCE:
                matches[status].append(item)
    status = next((key for key, items in matches.items() if items), "missing")
    return {
        "criterion_id": criterion["id"], "label": criterion["label"],
        "level": criterion["level"], "status": status,
        "evidence": matches["supported"] + matches["transferable"] + matches["verification_needed"],
        "verify": criterion.get("evidence_prompt") or f"Verify {criterion['label']} with a job-related example.",
    }


def compare(role, candidate, budget, is_duplicate=False):
    checks = [_check_criterion(criterion, candidate["evidence"]) for criterion in role["criteria"]]
    missing = [check["criterion_id"] for check in checks
               if check["level"] == "mandatory" and check["status"] != "supported"]
    score = sum(criterion.get("weight", 1) * (
        2 if check["status"] == "supported" else 1 if check["status"] == "transferable" else 0
    ) for criterion, check in zip(role["criteria"], checks) if criterion["level"] == "preferred")
    capabilities = sorted({criterion["capability"] for criterion, check in zip(role["criteria"], checks)
                           if criterion.get("capability") and check["status"] == "supported"})
    blocked = []
    verification = ["All resume claims are self-reported and need appropriate human verification."]
    if is_duplicate:
        blocked.append("reconcile_possible_duplicate")
    if not candidate["evidence"]:
        blocked.append("no_usable_evidence")
    elif not any(check["status"] in ("supported", "transferable") for check in checks):
        blocked.append("no_supported_role_evidence")
    if missing:
        blocked.append("mandatory_evidence_gap")
    candidate_types = candidate.get("employment_types")
    if candidate_types and role["employment_type"] not in candidate_types:
        blocked.append("employment_type_conflict")
    if not candidate_types:
        verification.append("Confirm employment preference.")
    available = date_value(candidate.get("availability_date"))
    target = date_value(role.get("target_start"))
    if target and available and available > target:
        blocked.append("availability_conflict")
    if not available:
        verification.append("Confirm availability.")
    cost = cost_cents(candidate.get("compensation"), role, budget)
    if budget and cost is None:
        blocked.append("compensation_unpriced_or_incomparable")
    if not candidate.get("compensation"):
        verification.append("Confirm compensation expectations.")
    if candidate.get("location_preference"):
        verification.append("Compare the supplied location preference with actual work requirements.")
    return {
        "candidate_id": candidate["candidate_id"],
        "role_id": role["id"],
        "eligible_for_allocation_review": not blocked,
        "allocation_blocks": blocked,
        "unsupported_mandatory": missing,
        "preferred_evidence_points": score,
        "supported_capabilities": capabilities,
        "criteria": checks,
        "known_cost": cost / 100 if cost is not None else None,
        "reported_constraints": {key: candidate[key] for key in (
            "availability_date", "employment_types", "compensation", "location_preference"
        ) if key in candidate},
        "verification": verification,
    }


def match(brief, pool):
    roles = validate_brief(brief, for_matching=True)
    validate(pool, "candidate-pool")
    if pool.get("diagnostics_truncated"):
        raise InputError("pool diagnostics were truncated; split and reimport the intake before matching")
    candidates = index_unique(pool["candidates"], "candidate_id", "candidate ID")
    if len(roles) * len(candidates) > 50000:
        raise InputError("too many role-candidate comparisons; split by workstream or use a smaller approved pool")
    duplicates = set()
    for issue in pool["issues"]:
        if issue["status"] == "possible_duplicate":
            if issue.get("candidate_id"):
                duplicates.add(issue["candidate_id"])
            duplicates.update(issue.get("related_candidate_ids", []))
    comparisons = {}
    for role_id, role in roles.items():
        people = [compare(role, candidate, brief.get("budget"), key in duplicates)
                  for key, candidate in candidates.items()]
        comparisons[role_id] = sorted(people, key=lambda item: (
            not item["eligible_for_allocation_review"], len(item["unsupported_mandatory"]),
            -item["preferred_evidence_points"], item["candidate_id"]
        ))
    return {"comparisons": comparisons, "intake_issues": pool["issues"], "human_review_required": True}
