"""Track provenance and validate decision readiness after host semantic extraction."""

from copy import deepcopy
from pathlib import Path

from contracts import InputError, read_json, validate
from planning import validate_brief
from practices import date_value, route


REFERENCES = Path(__file__).resolve().parents[1] / "references"
RULES = read_json(REFERENCES / "discovery-rules.json")
RESOLVED = {"provided", "inferred", "delegated", "not_applicable"}


def merge_client(previous, updates):
    """Patch explicit values. Array replacements and source corrections are intentional."""
    previous = client_record(previous)
    result = deepcopy(previous)
    for key, value in updates.items():
        if key == "brief":
            result.setdefault("brief", {}).update(deepcopy(value))
        elif key == "discovery":
            tracking = result.setdefault("discovery", {})
            fields = tracking.setdefault("fields", {})
            fields.update(deepcopy(value.get("fields", {})))
            asked = list(dict.fromkeys([*tracking.get("asked", []), *value.get("asked", [])]))
            tracking.update({item: data for item, data in deepcopy(value).items() if item not in {"fields", "asked"}})
            tracking["asked"] = asked
        else:
            result[key] = deepcopy(value)
    older_fields = previous.get("discovery", {}).get("fields", {})
    tracked = result.get("discovery", {})
    known = tracked.get("fields", {})
    supplied = updates.get("discovery", {}).get("fields", {})
    old_brief, new_brief = previous.get("brief", {}), result.get("brief", {})
    for field, rule in RULES["fields"].items():
        previous_field = older_fields.get(field)
        if not previous_field:
            continue
        values_changed = any(old_brief.get(key) != new_brief.get(key) for key in rule["paths"])
        if field == "timeline":
            values_changed |= any(previous.get(key) != result.get(key) for key in
                                  ("planning_start", "hiring_deadline", "launch_date", "duration_days", "start_window_days"))
        if field in supplied and supplied[field] != previous_field or field not in supplied and values_changed:
            history = tracked.setdefault("history", [])
            history.append({"field": field, "fact": previous_field})
            if len(history) > 100:
                raise InputError("discovery history limit reached; archive a copy before rolling the case forward")
            if field not in supplied:
                known.pop(field, None)
    return result


def client_record(data):
    if isinstance(data, dict) and set(data) == {"client", "readiness"}:
        return data["client"]
    return data


def _legacy_pointers(client, fields):
    brief = client["brief"]
    paths = [key for key in fields if key in brief and brief[key] != "undecided"]
    return ", ".join(f"brief.{key}" for key in paths)


def _check_fact(field, record):
    state = record["state"]
    if state in {"provided", "inferred"} and not record.get("source", "").strip():
        raise InputError(f"discovery {field}: {state} values need a source or inference basis")
    if state == "conflicting" and len(record.get("alternatives", [])) < 2:
        raise InputError(f"discovery {field}: record the competing statements")
    if state in {"ambiguous", "conflicting", "delegated"} and not (record.get("source") or record.get("note")):
        raise InputError(f"discovery {field}: record why it has state {state}")


def discover(client):
    validate(client, "client-brief")
    validate_brief(client["brief"])
    brief = client["brief"]
    tracking = client.get("discovery", {})
    mandate = "market" if brief.get("market_study_only") else client.get("mandate", "workforce")
    given = tracking.get("fields", {})
    fields = {}
    for field, rule in RULES["fields"].items():
        automatic = _legacy_pointers(client, rule["paths"])
        if field == "timeline":
            automatic = automatic or ", ".join(key for key in ("launch_date", "hiring_deadline", "duration_days",
                                                             "start_window_days") if key in client)
        fields[field] = given.get(field, {"state": "provided", "source": automatic} if automatic else
                                  {"state": "missing"})
        _check_fact(field, fields[field])
    for key in ("planning_start", "launch_date", "hiring_deadline"):
        date_value(client.get(key))

    # A conflict can override a previous supplied field, without deleting original statements.
    start = date_value(client.get("planning_start"))
    deadline = date_value(client.get("hiring_deadline"))
    if start and deadline and deadline < start:
        fields["timeline"] = {"state": "conflicting", "source": "planning_start, hiring_deadline",
                              "alternatives": [f"Planning begins {start}", f"Hiring deadline is {deadline}"]}
    material = set(RULES["mandates"][mandate]) | set(tracking.get("material_fields", []))
    hard = set(tracking.get("blockers", []))
    if mandate != "market" and client.get("cost_required"):
        hard.add("budget")
    if mandate != "market" and ("start_window_days" in client or "hiring_deadline" in client):
        material.add("timeline")
    if mandate == "requisition":
        hard.add("role_requirements")
    hard.add("business_objective")
    material.update(hard)
    unresolved = {key for key in material if fields[key]["state"] not in RESOLVED}
    blocking = {key for key in unresolved if key in hard or fields[key]["state"] == "conflicting"}

    # Record identifiers per field, so a later question can still ask about a newly material field.
    asked = set(tracking.get("asked", []))
    questions = []
    for group in RULES["groups"]:
        applicable = [key for key in group["fields"] if key in unresolved and f'{group["id"]}:{key}' not in asked]
        if not applicable:
            continue
        states = {key: fields[key]["state"] for key in applicable}
        if "conflicting" in states.values():
            conflict = next(key for key in applicable if states[key] == "conflicting")
            prompt = "Which requirement governs for " + conflict.replace("_", " ") + "? " + " / ".join(fields[conflict]["alternatives"])
            applicable = [conflict]
        elif len(applicable) == len(group["fields"]):
            prompt = group["prompt"]
        else:
            key = applicable[0]
            prompt = {
                "business_objective": "What outcome must the team deliver?",
                "role_requirements": "Which existing requisitions should this plan use?",
                "existing_workforce": "Which responsibilities can the current team absorb with its available capacity?",
                "business_stage": "Which business stage or launch milestone should the staffing plan support?",
                "budget": "What ceiling, currency, period and cost components should the plan use?",
                "timeline": "By when must the team be hired or ready to operate?",
                "geography": "Which work locations or time zones should the plan cover?",
                "employment_model": "Which engagement arrangements are required or out of scope?",
                "constraints": "Which operating conditions are hard constraints?",
                "business_context": "Which aspects of the business model or operations change the work required?",
            }[key]
        custom = next((entry for entry in tracking.get("questions", [])
                       if set(entry["fields"]) == set(applicable)), None)
        if custom and "conflicting" not in states.values():
            prompt = custom["prompt"]
        questions.append({"id": group["id"], "fields": applicable, "prompt": prompt,
                          "decision": custom["decision"] if custom else group["decision"],
                          "record_if_asked": [f'{group["id"]}:{key}' for key in applicable]})
    for entry in tracking.get("questions", []):
        needed = set(entry["fields"])
        if needed <= unresolved and all(f'{entry["id"]}:{key}' not in asked for key in needed):
            replaced = [item for item in questions if set(item["fields"]) & needed]
            if all(set(item["fields"]) <= needed for item in replaced):
                marks = [mark for item in replaced for mark in item["record_if_asked"]]
                marks.extend(f'{entry["id"]}:{key}' for key in entry["fields"])
                questions = [item for item in questions if item not in replaced]
                questions.append({**entry, "record_if_asked": list(dict.fromkeys(marks))})

    playbooks = {"client-discovery-playbook.md"}
    playbooks.update(RULES["fields"][key]["reference"] for key in material)
    if mandate == "market":
        playbooks.add("practices/talent-pool-analysis.md")
    else:
        for role in brief.get("roles", []):
            practices = route(role, brief, brief.get("volume_threshold", 20))
            playbooks.update(f"practices/{key}.md" for key in [practices["primary"], *practices["supporting"]])
        if brief.get("embedded_process_ownership") and brief.get("recurring_demand"):
            playbooks.add("practices/rpo.md")
    return {
        "mandate": mandate, "fields": fields, "status": "blocked" if blocking else
        "provisional" if unresolved or any(fields[key]["state"] == "inferred" for key in material) else "ready",
        "blocking_fields": sorted(blocking), "unresolved": sorted(unresolved), "questions": questions,
        "delegated": [key for key, value in fields.items() if value["state"] == "delegated"],
        "playbooks": sorted(playbooks), "notes": tracking.get("notes", []),
    }
