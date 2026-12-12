#!/usr/bin/env python3
"""Offline command-line entry point for the Pro Staffino Agent Skill."""

import argparse
from pathlib import Path
import sys

from allocation import optimize
from contracts import InputError, read_json, validate, write_json
from matching import match
from planning import SCENARIOS, plan
from practices import PRACTICES, simulate_funnel, website_estimate
from resumes import Importer


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    planning = commands.add_parser("plan", help="build the workforce plan, practice routes and interview outlines")
    planning.add_argument("brief", type=Path)
    intake = commands.add_parser("import", help="normalize files the client has authorized for this intake")
    intake.add_argument("files", nargs="+", type=Path)
    intake.add_argument("--authorized", action="store_true", required=True,
                        help="affirm permission to process these candidate files")

    for name, help_text in (("match", "compare evidence against approved role criteria"),
                            ("optimize", "allocate candidates across approved roles within constraints")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("brief", type=Path)
        command.add_argument("pool", type=Path)
        if name == "optimize":
            command.add_argument("--scenario", choices=SCENARIOS, default="balanced")
            command.add_argument("--max-nodes", type=int, default=100000)

    capacity = commands.add_parser("funnel", help="forecast cohort starts with a supplied capacity model")
    capacity.add_argument("config", type=Path)
    historical = commands.add_parser("calculator", help="show the documented historical website estimate")
    historical.add_argument("practice", choices=PRACTICES)
    historical.add_argument("--immediate", action="store_true")
    for command in commands.choices.values():
        command.add_argument("-o", "--output", required=True, type=Path, help="path for the local JSON result")
    args = parser.parse_args(argv)

    try:
        input_paths = [*getattr(args, "files", [])]
        for field in ("brief", "pool", "config"):
            if hasattr(args, field):
                input_paths.append(getattr(args, field))
        if args.output.resolve() in {path.resolve() for path in input_paths}:
            raise InputError("the output path must differ from every input path")
        if args.command == "plan":
            result = plan(read_json(args.brief))
        elif args.command == "import":
            result = Importer().run(args.files)
            validate(result, "candidate-pool")
        elif args.command == "match":
            result = match(read_json(args.brief), read_json(args.pool))
        elif args.command == "optimize":
            result = optimize(read_json(args.brief), read_json(args.pool), args.scenario, args.max_nodes)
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
