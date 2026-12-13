"""Organize one approved mixed resume pool into role groups with traceable evidence."""

from collections import Counter

from contracts import validate
from master_plan import approved_brief, digest
from matching import match
from planning import plan


def _evidence_refs(rows, index):
    evidence = index["evidence"]
    checks = []
    for check in rows:
        references = []
        for item in check["evidence"]:
            quote = {key: item[key] for key in ("category", "text", "source", "locator", "origin")}
            key = "ev-" + digest(quote)[:20]
            evidence.setdefault(key, quote)
            references.append({"evidence_id": key, "matched_terms": item["matched_terms"]})
        checks.append({**check, "evidence": references})
    return checks


def categorize(client, approval, pool):
    brief = approved_brief(client, approval)
    checked = match(brief, pool)
    play = plan(brief)
    index = {}
    groups = {role["id"]: {
        "title": role["title"], "required_headcount": role["headcount"], "primary": [], "additional": [],
        "qualification_comparisons": [], "possible_shared_candidates": [],
        "interview_questions": play["business_squad"]["workstreams"][role["id"]]["execution"]["questions"],
    } for role in brief["roles"]}
    roles = {role["id"]: role for role in brief["roles"]}
    candidates = {item["candidate_id"]: item for item in pool["candidates"]}
    by_candidate = {key: [] for key in candidates}
    for comparisons in checked["comparisons"].values():
        for row in comparisons:
            by_candidate[row["candidate_id"]].append(row)
    duplicates = [issue for issue in pool["issues"] if issue["status"] in {"duplicate_file", "possible_duplicate"}]
    involved = {key for issue in duplicates for key in
                [issue.get("candidate_id"), *issue.get("related_candidate_ids", [])] if key}
    missing_information = []
    unmatched = []
    for key, comparisons in by_candidate.items():
        status = []
        facts = candidates[key]
        visible = {name: facts[name] for name in ("job_titles", "employment_types", "compensation",
                                                  "availability_date", "location_preference") if name in facts}
        index[key] = record = {"candidate_id": key, "categories": status, "primary_role": None,
                               "additional_roles": [], "evidence": {}, "candidate_supplied": visible}
        if key in involved:
            status.append("duplicate_record")
        if not facts["evidence"]:
            status.append("unreadable_or_processing_failure")
        def relevance(row):
            return any(check["status"] != "missing" for check in row["criteria"])
        relevant = [row for row in comparisons if relevance(row)]
        direct = [row for row in relevant if not row["unsupported_mandatory"]
                  and any(check["status"] == "supported" for check in row["criteria"])]
        best = min(direct, key=lambda row: (
            -sum(check["status"] == "supported" for check in row["criteria"]),
            -roles[row["role_id"]]["priority"], row["role_id"],
        ), default=None)
        if direct and key not in involved:
            record["primary_role"] = best["role_id"]
            status.append("primary_applicable_role")
        record["additional_roles"] = sorted(row["role_id"] for row in relevant if row["role_id"] != record["primary_role"])
        if record["additional_roles"]:
            status.append("additional_potentially_applicable_roles")
        if facts["evidence"] and not relevant and key not in involved:
            status.append("unmatched_current_requirements")
            unmatched.append(key)
        if (not facts["evidence"] or key in involved or not best and relevant or
            any(row["unsupported_mandatory"] or row["allocation_blocks"] or len(row["verification"]) > 1
                for row in relevant)):
            status.append("needs_verification")
            missing_information.append({
                "candidate_id": key,
                "items": [{"role_id": row["role_id"], "unsupported_mandatory": row["unsupported_mandatory"],
                           "constraints_to_resolve": row["allocation_blocks"],
                           "follow_up": row["verification"]} for row in relevant],
                "intake_status": [item for item in status if item in {"duplicate_record", "unreadable_or_processing_failure"}],
            })
        for row in relevant:
            role_id = row["role_id"]
            group = groups[role_id]
            group["primary" if role_id == record["primary_role"] else "additional"].append(key)
            if len(relevant) > 1:
                group["possible_shared_candidates"].append(key)
            group["qualification_comparisons"].append({
                "candidate_id": key, "documented_mandatory_missing": row["unsupported_mandatory"],
                "notes": row["verification"], "constraints_to_resolve": row["allocation_blocks"],
                "criteria": _evidence_refs(row["criteria"], record),
                "demonstrated_for_review": row in direct and key not in involved,
                "interview_follow_ups": [check["verify"] for check in row["criteria"] if check["status"] != "supported"],
            })

    for key, group in groups.items():
        qualified = sum(row["demonstrated_for_review"] for row in group["qualification_comparisons"])
        group["coverage"] = {"records_with_documented_mandatory_evidence": qualified,
                             "relevant_records": len(group["qualification_comparisons"]),
                             "status": "no_demonstrated_mandatory" if not qualified else
                                       "limited" if qualified < group["required_headcount"] else "sufficient_for_review",
                             "basis": "Unique nonduplicate records within this role. Shared candidates can appear across roles."}
        if group["coverage"]["status"] != "sufficient_for_review":
            sourcing = play["business_squad"]["workstreams"][key]["sourcing"]
            group["sourcing_follow_up"] = {"queries": sourcing["boolean"], "filters": sourcing["filters"],
                                            "title_alternatives": sourcing["title_alternatives"],
                                            "action": "Review missing criterion evidence, then calibrate the broad query and resample authorized channels."}
    summary = Counter(issue["status"] for issue in pool["issues"])
    result = {"version": 1, "configuration_id": approval["configuration_id"],
              "approval_digest": digest(approval), "candidate_index": index, "roles": groups,
              "processing_summary": {"canonical_records": len(index), "issue_counts": dict(summary),
                                     "issues": pool["issues"], "method": "Evidence triage for human review."},
              "duplicates": duplicates, "missing_information": missing_information,
              "unmatched": unmatched, "human_review_required": True}
    validate(result, "resume-categorization")
    return result
