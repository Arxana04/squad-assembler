#!/usr/bin/env python3
"""Offline command-line entry point for the Pro Staffino Agent Skill."""

import argparse
from pathlib import Path
import sys

from allocation import optimize
from categorization import categorize
from compensation import checked_estimate, display, price
from contracts import InputError, read_json, validate, write_json
from discovery import client_record, discover, merge_client
from master_plan import approve, approved_brief, master_plan
from matching import match
from planning import SCENARIOS, plan
from practices import PRACTICES, simulate_funnel, website_estimate
from reporting import write_candidates, write_master
from resumes import Importer


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    planning = commands.add_parser("plan", help="build the workforce plan, practice routes and interview outlines")
    planning.add_argument("brief", type=Path)
    discovery = commands.add_parser("discover", help="validate field states and decision readiness after semantic extraction")
    discovery.add_argument("client", type=Path)
    discovery.add_argument("--previous", type=Path, help="merge a partial update into an existing discovery or client brief")
    master = commands.add_parser("master-plan", help="compare workforce strategies and render a consulting report")
    master.add_argument("client", type=Path)
    master.add_argument("--format", choices=("json", "md", "csv", "html"), default="json")
    approval = commands.add_parser("approve", help="record a client's explicit approval of a current configuration")
    approval.add_argument("client", type=Path)
    approval.add_argument("--configuration", required=True)
    approval.add_argument("--reviewer", required=True)
    approval.add_argument("--date", required=True)
    approval.add_argument("--accept-conditions", action="store_true")
    category = commands.add_parser("categorize", help="organize authorized records against an approved configuration")
    category.add_argument("client", type=Path)
    category.add_argument("pool", type=Path)
    category.add_argument("--approval", required=True, type=Path)
    category.add_argument("--format", choices=("json", "zip"), default="json")
    compensation = commands.add_parser("compensation", help="extend a cost estimate or array of estimates")
    compensation.add_argument("estimates", type=Path)
    compensation.add_argument("--currency", required=True)
    compensation.add_argument("--headcount", type=int, required=True)
    compensation.add_argument("--mandate-months", type=float)
    intake = commands.add_parser("import", help="normalize files the client has authorized for this intake")
    intake.add_argument("files", nargs="+", type=Path)
    intake.add_argument("--authorized", action="store_true", required=True,
                        help="affirm permission to process these candidate files")

    for name, help_text in (("match", "compare evidence against approved role criteria"),
                            ("optimize", "allocate candidates across approved roles within constraints")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("brief", type=Path)
        command.add_argument("pool", type=Path)
        command.add_argument("--approval", type=Path, help="treat the brief as a client brief with this current approval")
        if name == "optimize":
            command.add_argument("--scenario", choices=SCENARIOS, default="balanced")
            command.add_argument("--max-nodes", type=int, default=100000)

    capacity = commands.add_parser("funnel", help="forecast cohort starts with a supplied capacity model")
    capacity.add_argument("config", type=Path)
    historical = commands.add_parser("calculator", help="show the documented historical website estimate")
    historical.add_argument("practice", choices=PRACTICES)
    historical.add_argument("--immediate", action="store_true")
    for command in commands.choices.values():
        command.add_argument("-o", "--output", required=True, type=Path, help="path for the local result")
    args = parser.parse_args(argv)

    try:
        input_paths = [*getattr(args, "files", [])]
        for field in ("brief", "pool", "config", "client", "previous", "approval", "estimates"):
            if path := getattr(args, field, None):
                input_paths.append(path)
        if args.output.resolve() in {path.resolve() for path in input_paths}:
            raise InputError("the output path must differ from every input path")
        if args.command == "plan":
            result = plan(read_json(args.brief))
        elif args.command == "discover":
            client = client_record(read_json(args.client))
            if args.previous:
                client = merge_client(read_json(args.previous), client)
            result = {"client": client, "readiness": discover(client)}
        elif args.command == "master-plan":
            write_master(master_plan(client_record(read_json(args.client))), args.output, args.format)
            return 0
        elif args.command == "approve":
            result = approve(client_record(read_json(args.client)), args.configuration, args.reviewer, args.date, args.accept_conditions)
        elif args.command == "categorize":
            result = categorize(client_record(read_json(args.client)), read_json(args.approval), read_json(args.pool))
            write_candidates(result, args.output, args.format)
            return 0
        elif args.command == "compensation":
            estimates = read_json(args.estimates)
            estimates = estimates if isinstance(estimates, list) else [estimates]
            if not 0 <= args.headcount <= 10000 or (args.mandate_months is not None and not 0.01 <= args.mandate_months <= 120):
                raise InputError("headcount or mandate duration outside the supported range")
            if len(args.currency) != 3 or not args.currency.isascii() or not args.currency.isalpha() or not args.currency.isupper():
                raise InputError("use an uppercase three-letter planning currency")
            for estimate in estimates:
                checked_estimate(estimate)
            total, direct, breakdown = price(estimates, args.headcount, args.currency, args.mandate_months, True)
            result = {"currency": args.currency, "cost": display(total), "direct_cost": display(direct),
                      "breakdown": [{"estimate": line["estimate"], "cost": display(line["cost"])} for line in breakdown]}
        elif args.command == "import":
            result = Importer().run(args.files)
            validate(result, "candidate-pool")
        elif args.command in {"match", "optimize"}:
            brief = read_json(args.brief)
            if args.approval:
                brief = approved_brief(client_record(brief), read_json(args.approval), for_allocation=args.command == "optimize")
            pool = read_json(args.pool)
            if args.command == "match":
                result = match(brief, pool)
            else:
                result = optimize(brief, pool, args.scenario, args.max_nodes)
                validate(result, "allocation")
        elif args.command == "funnel":
            result = simulate_funnel(read_json(args.config))
        else:
            result = website_estimate(args.practice, args.immediate)
        write_json(args.output, result)
        if args.command == "import":
            issues = result["issues"]
            print(f"Imported {len(result['candidates'])} records with {len(issues)} issue(s). Review the local output.",
                  file=sys.stderr)
            return 2 if not result["candidates"] or any(issue["status"] == "error" for issue in issues) else 0
    except (ValueError, OSError, RecursionError) as error:
        print(f"{args.command}: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
