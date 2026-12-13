"""Render private reports with escaping and one canonical candidate index per archive."""

import csv
from html import escape
import io
import json
from pathlib import Path
from string import Template
from zipfile import ZIP_DEFLATED, ZipFile

from contracts import InputError, atomic_output, write_json


TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "master-report.html"
PLAN_SECTIONS = (
    ("Executive summary", ("executive_summary", "objective", "status", "recommendation", "provisional_squad_design")),
    ("Discovery and requirements", ("requirements", "timeline", "discovery")),
    ("Configuration comparison", ("strategies", "configurations", "configuration_search")),
    ("Business squad and management", ("roles", "hierarchy", "management")),
    ("Recruitment delivery and hiring sequence", ("recruitment", "hiring_sequence")),
    ("Implementation roadmap and risks", ("roadmap", "risks", "optional_resume_intake")),
)


def _safe_csv(value):
    if isinstance(value, str) and (value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@"))):
        return "'" + value
    return value


def _csv(rows, stream):
    writer = csv.writer(stream, lineterminator="\n")
    for row in rows:
        writer.writerow([_safe_csv(value) for value in row])


def _comparison_rows(plan):
    yield ("strategy", "configuration_id", "feasibility", "new_headcount", "currency", "monthly_low_known",
           "monthly_high_known", "annual_low_known", "annual_high_known", "setup_high_known", "mandate_high_known",
           "complete_cost_in_budget_period", "workstream_ready_days", "critical_gaps", "conditions")
    by_id = {entry["id"]: entry for entry in plan["configurations"]}
    for strategy, key in plan["strategies"].items():
        if key not in by_id:
            continue
        item = by_id[key]
        yield (strategy, key, item["feasibility"], item["new_headcount"], item["currency"],
               item["cost"]["monthly"]["low"], item["cost"]["monthly"]["high"], item["cost"]["annual"]["low"],
               item["cost"]["annual"]["high"], item["cost"]["setup"]["high"], item["cost"]["mandate"]["high"],
               item["budget_comparison"]["complete"], item["ready_days"], " | ".join(item["hard_failures"]),
               " | ".join(item["conditions"]))


def _markdown_text(value):
    value = escape(str(value).replace("\r", " ").replace("\n", " "), quote=False)
    return value.replace("\\", "\\\\").replace("|", "\\|").replace("[", "\\[").replace("]", "\\]").replace("`", "\\`")


def _markdown_tree(value, depth=0):
    indent = "  " * depth
    if isinstance(value, dict):
        for key, data in value.items():
            if data is None or data == [] or data == {}:
                continue
            label = _markdown_text(key.replace("_", " "))
            if isinstance(data, (list, dict)):
                yield indent + f"- **{label}**"
                yield from _markdown_tree(data, depth + 1)
            else:
                yield indent + f"- **{label}**  {_markdown_text(data)}"
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, dict):
                yield indent + "-"
                yield from _markdown_tree(item, depth + 1)
            else:
                yield indent + "- " + _markdown_text(item)


def _html_tree(value):
    if isinstance(value, dict):
        nodes = (f"<dt>{escape(key.replace('_', ' '))}</dt><dd>{_html_tree(item)}</dd>"
                 for key, item in value.items() if item is not None and item != [] and item != {})
        return "<dl>" + "".join(nodes) + "</dl>"
    if isinstance(value, list):
        return "<ul>" + "".join(f"<li>{_html_tree(item)}</li>" for item in value) + "</ul>"
    return escape(str(value))


def _sections(plan):
    for title, keys in PLAN_SECTIONS:
        values = {key: plan[key] for key in keys if plan.get(key) is not None and plan[key] != [] and plan[key] != {}}
        if title == "Recruitment delivery and hiring sequence" and "recruitment" in values:
            values["recruitment"] = {
                "delivery_squad": plan["recruitment"]["recruitment_delivery_squad"],
                "workstreams": plan["recruitment"]["business_squad"]["workstreams"],
            }
        if values:
            yield title, values


def write_master(report, path, form):
    if form == "json":
        write_json(path, report)
    elif form == "csv":
        atomic_output(path, lambda stream: _csv(_comparison_rows(report), stream))
    elif form == "md":
        lines = ["# Pro Staffino Workforce Master Plan", ""]
        table = list(_comparison_rows(report))
        if len(table) > 1:
            chosen = [0, 2, 3, 4, 6, 8, 9, 12]
            lines.extend(["| " + " | ".join(_markdown_text(table[0][key].replace("_", " ")) for key in chosen) + " |",
                          "| " + " | ".join("---" for _ in chosen) + " |",
                          *["| " + " | ".join(_markdown_text(row[key]) if row[key] is not None else "Unavailable"
                                              for key in chosen) + " |" for row in table[1:]], ""])
        for title, values in _sections(report):
            lines.extend([f"## {title}", "", *_markdown_tree(values), ""])
        atomic_output(path, lambda stream: stream.write("\n".join(lines)))
    elif form == "html":
        table = list(_comparison_rows(report))
        chosen = [0, 2, 3, 4, 6, 8, 9, 12]
        cells = "".join(f"<th scope=\"col\">{escape(table[0][key].replace('_', ' '))}</th>" for key in chosen)
        rows = "".join("<tr>" + "".join(f"<td>{escape(str(row[key])) if row[key] is not None else 'Unavailable'}</td>"
                                      for key in chosen) + "</tr>" for row in table[1:])
        comparison = f"<table><caption>Configuration overview</caption><thead><tr>{cells}</tr></thead><tbody>{rows}</tbody></table>" if rows else ""
        sections = "".join(f"<section><h2>{escape(title)}</h2>{_html_tree(values)}</section>"
                           for title, values in _sections(report))
        page = Template(TEMPLATE.read_text()).substitute(comparison=comparison, sections=sections)
        atomic_output(path, lambda stream: stream.write(page))
    else:
        raise InputError("unsupported report format")


def _candidate_rows(group):
    yield ("candidate_id", "criterion_id", "criterion_level", "evidence_status", "evidence_ids", "interview_follow_up")
    for row in group["qualification_comparisons"]:
        for check in row["criteria"]:
            yield (row["candidate_id"], check["criterion_id"], check["level"], check["status"],
                   " | ".join(item["evidence_id"] for item in check["evidence"]), check["verify"])


def write_candidates(report, path, form):
    if form == "json":
        write_json(path, report)
        return
    if form != "zip":
        raise InputError("unsupported candidate report format")
    def write(stream):
        def emit(archive, name, data):
            archive.writestr(name, json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
        with ZipFile(stream, "w", compression=ZIP_DEFLATED) as archive:
            principal = {key: value for key, value in report.items() if key not in {"candidate_index", "roles"}}
            emit(archive, "review-summary.json", principal)
            emit(archive, "candidate-index.json", report["candidate_index"])
            for role_id, group in report["roles"].items():
                emit(archive, f"roles/{role_id}/review.json", group)
                rows = io.StringIO()
                _csv(_candidate_rows(group), rows)
                archive.writestr(f"roles/{role_id}/qualifications.csv", rows.getvalue())
    atomic_output(path, write, binary=True)
