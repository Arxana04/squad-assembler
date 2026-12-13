# Master plan generation

Produce a useful client consulting report before optional candidate intake. This proposed format combines workload and operating decisions with the original practice catalog, which retains its own provenance. [WP, ORG-DESIGN](sources.json) · [Company rules](company-rules.md)

## Inputs and execution

1. Start after discovery has enough information for useful planning. Preserve the objective, approved client requirements, existing owners, alternative interpretations, and dated sourcing or compensation assumptions. If a blocker remains, show supported analysis and label the result provisional. Avoid soliciting candidate documents at this stage.
2. Build the capability matrix, role profiles and staffing options. Run `master-plan` to validate and calculate the report. Include staffing, costs, trade-offs, alternatives, reporting, ownership, dependencies, hiring sequencing, sourcing, operations, KPIs and phased roadmap where relevant. For a simple requisition, summarize the decision, evidence needed, approvals and next steps.
3. Provide a recommendation with the main limiting factor, cost/time/coverage differences and conditions that could change it. On a short engagement, use milestone-based scope, pilot and handoff instead of extending the plan into an artificial 90-day calendar. For a long program, include review and expansion gates.
4. Ask the client to select a configuration or revise the brief. Merge revisions through `discover --previous`; preserve role approvals only if the authoritative brief and choice still match. Use `choice_overrides` for a custom set of role options. Update affected analysis and re-run all constraints. Capture client approval explicitly using `approve`; accept provisional conditions only when the client explicitly accepts them. The receipt records the brief digest, configuration digest and reviewer. This is a local consistency control, with the reviewer identity supplied by the client.
5. Offer optional resume intake once the chosen roles and criteria are authorized. Keep the business plan and candidate reports separate.

Use structured JSON for continuity, Markdown or local HTML for human-readable reports and CSV for comparing configurations. Report which rows are known subtotals and how they were computed. The downloadable skill is independent of private engagement artifacts.

**Worked example.** For a six-week support transition, the client wants a balanced option but moves the deadline earlier. Re-run discovery and compare the feasible remaining options. Update the roadmap and budget implications and obtain a new approval before categorization.

**Expected output and validation.** Check a client can identify what to build, what to delegate, when to hire, what commitments to approve and where the numbers come from. Keep several views only where they clarify an actual decision.
