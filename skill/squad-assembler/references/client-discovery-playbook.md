# Client discovery

Use discovery to determine what changed in the business, who owns the work today and which decisions require the client. The host interprets all supplied material before using `discover`. This proposed discovery method uses the workforce gap approach described by CIPD and task-based occupational analysis from O*NET. [WP, ONET, ORG-DESIGN](sources.json)

| Internal field | Evidence to look for | Decision affected |
| --- | --- | --- |
| Business context | Sector, business model, products, customers, operating setup, regulatory context | Capabilities, process controls and delivery model |
| Business objective | Outcome, problem, measure, priority and time horizon | Scope and proof that staffing is needed |
| Business stage | Idea, prelaunch, operating, expansion, restructuring or transformation | Specialization and governance depth |
| Existing workforce | People or teams, skills, ownership, working capacity, suppliers and dependencies | Reallocation, reuse and uncovered workload |
| Role requirements | Named mandates, essential and preferred job evidence, required counts and delegated role design | What must be staffed and what can be redesigned |
| Budget | Ceiling, currency, period, included cost components, flexibility and separate vendor or recruitment budgets | Comparable costs and permissible commitments |
| Timeline | Planning start, hiring deadline, business launch, duration, phased starts and milestones | Hiring window, critical path and fallback |
| Employment model | Permanent, contract, freelance, consultant, part-time, outsource and mixes | Control, continuity and execution method |
| Geography | Business location, customer market, sourcing regions, onsite duties and time-zone coverage | Labor market evidence and operational coverage |
| Constraints | Required qualifications, technology, approvals, compliance, staffing cap and negotiable preferences | Hard exclusion tests and scenario bounds |

## Execution

1. Read the full client message and any authorized brief or job description. Record each actionable statement at its supporting turn, document page or section. Add dates and budgets to their dedicated typed fields. Keep facts reported by the client separate from host inference and external verification.
2. Use `provided`, `inferred`, `missing`, `ambiguous`, `conflicting`, `delegated` or `not_applicable`. An explicit “you decide” assigns planning responsibility. It does not make a hard financial or regulatory check disappear. Record competing claims with their locations and ask which governs only if the difference changes the outcome.
3. Identify the decisions in scope. Tag only their material fields and blockers in the [brief contract](../schemas/client-brief.schema.json). Run `discover`. Read the routed playbooks and surfaced unresolved decisions. Join questions only if one answer can resolve them, and narrow any default prompt that touches an already supplied item.
4. Record the IDs actually asked. Merge clarification with the previous brief. Preserve earlier facts unless the client corrects them. If an issue is already asked or genuinely delegated, progress through alternatives and unresolved assumptions where possible. If a material blocker remains, show the provisional work and the exact condition needed before committing.

For an executive mandate, resolve decision rights and confidentiality. For a recurring delegated operation, identify scope and ATS ownership. For a contractor, clarify the project acceptance owner, duration and rate units. For market-only work, ask about comparable role families and sourcing regions. Use the [six practice routes](../SKILL.md#choose-relevant-playbooks) to find scope-specific decisions.

**Worked example.** “We want Saturday service in two clinics. We have two weekday coordinators. Suggest the engagement model.” Weekend capability and team context are supplied, the engagement model is delegated, and Saturday hours and coverage requirements may be one question. Avoid asking for geography again if the role work sites were supplied in an attachment. Prepare an existing-team rota and part-time alternative pending validated hours and governance.

**Outputs and validation.** Keep a versioned brief, field status, source, unresolved decision list and relevant playbook paths. A detailed brief can require zero questions. A sparse brief can still get conditional options. Validate that each question could change a recommendation and that each hard blocker is either resolved or visible.
