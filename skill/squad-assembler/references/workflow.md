# Workflow and executable contracts

Run commands from the installed skill root or invoke the script with its full path. Python 3.10 or newer is required. The CLI performs no network requests. Text PDFs can use free [pypdf](https://pypdf.readthedocs.io/en/stable/) or Poppler's `pdftotext` installed on the local host. With neither available, PDF imports receive a per-file issue. Scanned PDFs need an authorized text copy or local OCR before ingestion.

```sh
mkdir -p runs
python3 scripts/squad.py plan assets/demo-brief.json -o runs/plan.json
python3 scripts/squad.py import assets/demo-candidates.json --authorized -o runs/pool.json
python3 scripts/squad.py match assets/demo-brief.json runs/pool.json -o runs/review.json
python3 scripts/squad.py optimize assets/demo-brief.json runs/pool.json --scenario balanced -o runs/allocation.json
python3 scripts/squad.py funnel assets/demo-funnel.json -o runs/funnel.json
python3 scripts/squad.py calculator executive-search --immediate -o runs/website-estimate.json
```

## Build the business squad

Capture objective, industry, stage, workforce, outcomes, budget, deadline, location, work setup, engagement preference and constraints. For a founder, break the goal into outcomes and workstreams. Inventory existing ownership. Model demand as work units over a defined interval, divide by realistic productive capacity and round up where demand is quantifiable. Keep accountability for each outcome and plan independent control where the domain requires it. Give each proposed role an outcome, responsibilities, seniority, employment type, hiring priority and dependencies. Record why responsibilities can share one role or need separate roles. In regulated work, use local owners to establish scope and qualification requirements.

Use `lean_headcount` for the minimum viable coverage, `headcount` for balanced, and `growth_headcount` for additional capacity with a trigger. An omitted variant defaults to the balanced role count. A zero lean count defers the role. The CLI detects cycles and reports dependencies omitted by scenario. Conditions such as opening a new region, new workload or staffing approval belong in documented assumptions. A sparse brief gets provisional role shapes and illustrative staffing counts to calibrate. The Agent Skill proposes and serializes custom roles before approval.

Calibrate seniority by autonomy, complexity, scale and impact. A preferred qualification never acts as a mandatory gate. Treat a candidate's degree or certificate as relevant only where the hiring owner established a genuine role requirement. `criteria` accept direct phrase synonyms, explicitly separate transferable phrases, and allow `context_terms` for job-related action and scope. For experience, responsibility, project and outcome criteria, supply contextual terms and an evidence prompt. `selection_approval` records the human owner and date of the approved rubric.

## Route and size the delivery squad

Executive mandates take precedence over cohort patterns. A repeatable workstream at the configured threshold can use Volume Hiring. Ongoing and finite roles route to Permanent and Contract. Talent Pool Analysis handles uncertain market feasibility and market-only mandates. RPO supports recruiting work when both recurring demand and delegated process ownership are explicit. Read the output's exclusion rationale for each inactive practice. The default volume threshold of 20 is a proposed configurable rule, informed by the original site's positioning, with no predictive guarantee.

The funnel has screening, interview, offer and onboarding. Conversions act on processed stage volume, with cumulative whole-person rounding. Each stage handoff takes one weekly boundary. Backlog stays queued. `offer` conversion is offer acceptance and `onboard` conversion accounts for accepted offers that fail to start. Optional attrition reduces expected retained headcount after start. Backward pass requirements divide by each conversion and round up. Staffing estimates divide expected stage volume by per-person weekly rate and weeks. They describe flat-load staffing. Check the forward simulation for lead time, queue capacity and shortfall. Use one input per distinct cohort when their workflows or yields differ. An empty funnel input produces a request for the missing capacity signals.

## Calculate cost and allocate

Define one explicit budget scope, for example first-year base cash compensation or a 90-day project including named cost categories. Each role's `budget_units` maps each applicable rate basis to the number of explicit units in that same scope. One annual salary over a year uses `{"annual":1}`. A 12-week contractor scheduled for 25 billed hours per week uses `{"hourly":300}`. Use the same scope when comparing plans and candidates. The CLI performs no currency conversion, tax or benefit calculation. Add those costs explicitly to your client budget model. Use one currency and a 0.01 planning increment. Rate extensions round up to that increment and the budget rounds down.

The optimizer first maximizes role slots filled, then assigned role priority, covered capability targets, and preferred evidence points. It then minimizes comparable committed cost. One candidate can fill one slot. Gaps in mandatory evidence or duplicate identity block allocation until a human resolves them. An explicit employment conflict or supplied availability after the role's target start blocks that role. Missing availability and employment preference remain verification items. Where a budget is used, incomplete or incomparable compensation blocks that pair. Confirm candidate-stated constraints before making any offers. Unfilled roles, unverified start timing and omitted dependencies remain in the handoff. A run marked `search_limit` reports the best feasible allocation explored within its bound. Narrow workstreams or raise the bound if exactness matters.

Evaluate role training needs and overlapping strengths using the pair comparisons and allocation capability report. Show uncovered approved capabilities and distinguish roles with no eligible records from roles with qualified records that weren't allocated. For interview execution, give panel members the same core questions and anchors, collect independent evidence ratings before debrief, and document unresolved gaps and human decisions.

## Consulting workflow

These commands use the expanded client-brief contract. Use the host to interpret natural language and complete only decision-relevant fields. The CLI validates facts and performs calculations locally.

```sh
mkdir -p runs
python3 scripts/squad.py discover assets/demo-client.json -o runs/discovery.json
python3 scripts/squad.py master-plan assets/demo-client.json --format html -o runs/workforce.html
python3 scripts/squad.py master-plan assets/demo-client.json -o runs/master.json
python3 scripts/squad.py approve assets/demo-client.json --configuration balanced \
  --reviewer "Synthetic client" --date 2026-12-13 -o runs/approval.json
python3 scripts/squad.py categorize assets/demo-client.json runs/pool.json \
  --approval runs/approval.json --format zip -o runs/private-review.zip
```

For a revision, call `discover PATCH --previous DISCOVERY_OR_CLIENT -o UPDATED.json`. The updated envelope can be passed to `master-plan` and `approve`. The `brief` and `discovery.fields` patches update specified keys; arrays and compensation objects replace prior values when supplied. Keep the actual client choice and approved role criteria together. `match` and `optimize` can use the approved configuration with `--approval`. If a total workforce budget is fully scoped, the allocator reserves the selected configuration's modeled noncandidate costs first. If the budget cannot be normalized, qualification review can continue while budgeted allocation waits for comparable inputs.

The planner uses feasible role options and explicit scope, volume, productive time, cost, dependencies and lead times. It compares at most the configured number of combinations. Use the reported search status and input quality when interpreting alternatives. `--format csv` returns a configuration comparison; the full canonical master plan is JSON. Use local HTML or Markdown to share a human-readable plan within the approved boundary.
