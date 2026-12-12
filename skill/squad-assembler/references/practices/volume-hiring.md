# Volume Hiring & Rampups

**Original company positioning** · Repeated cohort hiring for major ramps, campus recruitment or delivery centers. [Original delivery display](../company-rules.md)

**Research basis** · OPM's process roadmap breaks recruiting into timed activities with owners and feedback. CIPD workforce planning connects demand, supply and monitoring. Structured selection supports comparable ratings. Published government process timings are context-specific. [OPM-FLOW, WP, OPM-INT](../sources.json)

## Proposed operational playbook

**Intake and decision tree.** Capture starts by role, site and week, current funnel, conversion definitions and recent observations, recruiter throughput, source volume, assessment slots, offer approvals, onboarding seats, attrition and workforce demand. If roles share a rubric and cadence and meet the configured threshold, model a cohort. If roles are heterogeneous, separate families and route individually. Executive or safety-critical requirements retain their own evidence and governance. If process ownership is recurring, evaluate RPO alongside batch delivery.

1. **Plan.** Convert requested starts into launch cohorts and owners. Define screen, interview, offer and onboarding events. Baseline capacity from recent comparable observations. Label estimates without local data as assumptions and test low/base/high rates.
2. **Source.** Use approved job boards, campus channels, referrals and community partnerships. Track source yield and duplicate submissions. Spread outreach across channel and schedule constraints to prevent overload and identify availability gaps.
3. **Calibrate assessment.** Use common job simulations, panel anchors, accessibility arrangements and exception review. Pilot the workflow, measure scorer drift and review a sample of incomplete cases. Apply the same job-related criteria by role and accommodate equivalent evidence.
4. **Run cohorts.** Set batching windows and queues by stage. Publish weekly stage intake, pass, backlog, offer acceptance, confirmed starts and post-start retention. Reallocate capacity to the measured bottleneck. Confirm trainer seats and onsite dependencies before promising starts.
5. **Correct.** If throughput or acceptance falls, review elapsed feedback, pay and scheduling before widening filters. Pilot one change and measure the resulting stage flow. Keep verified withdrawal and no-show reasons separate.

**Delivery squad and model.** Use a volume lead, sourcers, screeners, trained assessors, offer/coordination support and onboarding seats. `squad.py funnel` back-solves integer demand using `ceil(next_needed / conversion)`, and simulates weekly queued throughput capped at people × per-person units. Offer acceptance and starts have separate conversion factors. Track expected retained headcount with a user-supplied attrition rate. Advantageous changes should improve starts without sacrificing job evidence or candidate accessibility.

**Risks, exceptions and dependencies.** Watch recruiter bottlenecks, panel saturation, inconsistent decisions, offer delays, attrition, duplicate submissions and missing start capacity. Use Contract or Permanent Recruitment for the actual engagement and Talent Pool Analysis for a fragile source or region.

**Deliverables and acceptance.** Produce start targets by cohort, capacity and staffing inputs, sensitivity runs, a stage scorecard and bottleneck interventions. Pass when events have denominators, stage owners and limits, candidates can progress under the rubric, and plans state shortfalls.

**Synthetic worked example.** A cohort of 30 starts with 90% onboarding yield needs 34 accepted offers. At 75% acceptance, it needs 46 offers. At 50% interview pass it needs 92 interviewees, and at 50% screen pass it needs 184 screens. An interviewer cap of 12 per week plus stage lag requires checking the forward model before agreeing an eight-week deadline.
