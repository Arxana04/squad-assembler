#!/usr/bin/env python3
"""Reproducible synthetic matching and allocation workload."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
from random import Random
import sys
from time import perf_counter

SKILL = Path(__file__).resolve().parents[1] / "skill" / "squad-assembler"
sys.path.insert(0, str(SKILL / "scripts"))

from allocation import optimize
from contracts import read_json
from matching import match
from resumes import Importer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=int, default=500)
    parser.add_argument("--max-nodes", type=int, default=100000)
    args = parser.parse_args()
    if not 4 <= args.candidates <= 10000 or not 1 <= args.max_nodes <= 2000000:
        parser.error("use 4–10,000 candidates and a search limit of 1–2,000,000 nodes")

    random = Random(731)
    assets = SKILL / "assets"
    brief = read_json(assets / "demo-brief.json")
    brief["budget"]["amount"] = 400000
    brief["roles"][0]["headcount"] = 2
    brief["roles"][1]["headcount"] = 2
    examples = Importer().run([assets / "demo-candidates.json"])["candidates"]
    pool = {"version": 1, "candidates": [], "issues": []}
    for index in range(args.candidates):
        candidate = deepcopy(examples[index % len(examples)])
        candidate["candidate_id"] = f"synthetic-{index:05d}"
        if "compensation" in candidate:
            candidate["compensation"]["amount"] *= round(random.uniform(0.85, 1.25), 2)
        pool["candidates"].append(candidate)

    start = perf_counter()
    comparison = match(brief, pool)
    matched = perf_counter()
    result = optimize(brief, pool, "balanced", args.max_nodes)
    completed = perf_counter()
    if len({row["candidate_id"] for row in result["assignments"]}) != len(result["assignments"]):
        raise RuntimeError("duplicate assignment")
    if result["known_cost"] > brief["budget"]["amount"]:
        raise RuntimeError("budget violated")
    expected = sum(len(rows) for rows in comparison["comparisons"].values())
    if expected != args.candidates * len(brief["roles"]):
        raise RuntimeError("comparison is incomplete")
    print(json.dumps({
        "seed": 731, "candidates": args.candidates, "comparisons": expected,
        "match_seconds": round(matched - start, 3),
        "optimize_seconds_including_match": round(completed - matched, 3),
        "search_nodes": result["search_nodes"], "allocation_status": result["status"],
        "filled": len(result["assignments"]), "unfilled": result["unfilled"],
    }, indent=2))


if __name__ == "__main__":
    main()
