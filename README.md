# Pro Staffino Squad Assembler

An offline Agent Skill and command-line toolkit for translating business objectives into hiring plans and comparing authorized candidate evidence across roles. The **Business Squad** delivers the client's objectives. The **Recruitment Delivery Squad** handles sourcing, assessment and onboarding.

The skill preserves Pro Staffino's six practices, pairs them with research-backed operating playbooks, and includes an executable cohort model and budget-aware allocator. It runs independently of the original website with local files and no paid API, candidate database, backend or hosted service. The original service catalog and calculator behavior were reviewed at a pinned [source revision](https://github.com/Arxana04/prostaffino/tree/32513e4f68c9663340dae928da66bcc59632caec).

## Install the Agent Skill

Download [dist/skill.zip](dist/skill.zip) from this repository or run `python3 build.py`. Extract the enclosed `squad-assembler/` directory to a location where your Agent Skills-compatible host discovers skills. For Codex workspace installation, place the entire directory under `.agents/skills/`. Invoke `$squad-assembler` with a founder brief, approved role requirements or a permitted resume export. Use a local execution and storage boundary approved for those candidate files.

## Run locally

Python 3.10+ is required. PDF resume imports use the optional free `pypdf` package or a local Poppler installation. Other workflows use the Python standard library. The example inputs below are synthetic.

```sh
mkdir -p runs
skill_dir=skill/squad-assembler
python3 "$skill_dir/scripts/squad.py" plan "$skill_dir/assets/demo-brief.json" -o runs/plan.json
python3 "$skill_dir/scripts/squad.py" import "$skill_dir/assets/demo-candidates.json" --authorized -o runs/pool.json
python3 "$skill_dir/scripts/squad.py" match "$skill_dir/assets/demo-brief.json" runs/pool.json -o runs/matches.json
python3 "$skill_dir/scripts/squad.py" optimize "$skill_dir/assets/demo-brief.json" runs/pool.json --scenario balanced -o runs/team.json
python3 "$skill_dir/scripts/squad.py" funnel "$skill_dir/assets/demo-funnel.json" -o runs/funnel.json
```

The sample balanced allocation fills two roles with distinct candidates for USD 124,500 against a fictional USD 125,000 budget. Its lean allocation fills the permanent lead and leaves reporting capability uncovered. View the comparisons and import diagnostics before sharing any candidate conclusions.

- [Skill entrypoint and six practice playbooks](skill/squad-assembler/SKILL.md)
- [CLI contracts, approval and cost math](skill/squad-assembler/references/workflow.md)
- [Resume preparation and sourcing channels](skill/squad-assembler/references/sourcing-and-evidence.md)
- [Operations, handling limits and verification](docs/operations.md)
- [Original rules and research provenance](research/README.md)

## Workforce consulting and approved resume groups

The expanded skill tracks decision readiness, compares Efficiency First, Budget First and Balanced staffing, and produces organizational, operational and recruiting plans without candidate data. Use `master-plan` with JSON, Markdown, HTML or CSV output. After the client chooses a configuration, `approve` creates a receipt tied to that exact brief and option. `categorize` uses the receipt and a local candidate pool to produce role evidence sheets, one cross-role index and sourcing gaps.

See the [extended CLI walkthrough](skill/squad-assembler/references/workflow.md#consulting-workflow) and [synthetic consulting brief](skill/squad-assembler/assets/demo-client.json).

## Test and build

```sh
python3 -m unittest discover -s tests -v
python3 benchmarks/run.py
python3 build.py
```

Install the PDF extra in a virtual environment to exercise the PDF test when Poppler is absent. [License](LICENSE)
