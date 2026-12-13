# Squad composition

Start with outcomes and workload before role names. This proposed design method applies the CIPD workforce planning and job design approaches and uses O*NET as an occupation vocabulary aid. The original Pro Staffino examples remain historical. [WP, JOB-DESIGN, ONET](sources.json) · [Original company rules](company-rules.md)

## Inputs and decisions

For each outcome, identify capability, minimum service quality, demand windows, available internal skills and hours, control separation, tooling and prerequisites. Mark client-required hires separately from proposed workstreams. Reuse a current role only after confirming skills, authority and usable hours. Select between developing a current owner, automating a repeatable activity, hiring, contracting and outsourcing. Use an accountable owner even when part of the execution is external or automated.

**Combine roles** when their work peaks are compatible, hours fit, skills can realistically coexist, and ownership or approval authority stays clear. **Specialize** when work is regulated, infrequent and high-risk, requires independence, or has sustained demand that consumes usable specialist time. Classify seniority by autonomy, decision authority, problem complexity and consequences. A lead can own an outcome without adding a management layer.

## Procedure

1. Map capabilities using [the starter taxonomy](capability-taxonomy.json) and customize it to measurable outputs. Inventory existing owners and validate whether current coverage is sufficient. Record gaps, duplicate owners and prerequisites.
2. Calculate weekly workload as volume × minutes per unit ÷ 60 plus coordination and exception time. Estimate usable hours after leave, meetings, handoffs, training and schedule restrictions. Calculate people with ceiling(workload ÷ usable hours). Use shared resource limits when one person works across several roles. Separately test peak and protected control coverage.
3. Populate workstream roles and [profiles](../schemas/role-requirement.schema.json). Include headcount, seniority, engagement model, compensation range, responsibilities, essential and preferred criteria, relevant evidence, business contribution, ownership, hiring priority, recruiting practice, measures, dependencies, implications if unfilled and practical alternatives.
4. Validate dependency and reporting graphs, then select only the relevant recruitment practices. Send workload, compensation and role choices to [team optimization](team-optimization.md). Maintain the separation between internal workforce and recruitment delivery providers.

**Edge cases.** A zero-hire plan is appropriate if verified existing coverage can absorb the work. An existing owner with unknown hours supports a provisional scenario. Avoid combining approval and disbursement for financial work. For fragmented shifts, compare time coverage rather than just weekly averages. Route contractor classification, clinical scope and licenses to approved local reviewers.

**Worked example.** A specialist reviews 40 items per week at 30 minutes each and spends eight hours on exceptions. Weekly work is 28 hours. One internal employee can absorb ten verified hours after routine duties. Compare redistributing the other 18 hours, part-time specialist cover and automation of repeatable checks. Do not count the same ten hours for a second workstream.

**Outputs and validation.** Deliver the capability matrix, reporting owner, measurable role mandates, coverage options and hiring implications. Confirm that every essential capability has an owner, a practical time allocation and required controls.
