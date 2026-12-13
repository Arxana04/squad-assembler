# Compensation analysis

Estimate job pay and workforce expense using comparable, dated evidence. Keep estimates, verified quotes, statutory information and assumptions distinct. The original Talent Calculator has no applicable workforce pay model. [BLS, BLS-ECEC, PLFS, ILO-C181](sources.json)

## Research and decisions

Normalize occupation or task family, seniority and employer scope, location and work model, currency, date, engagement basis, full-time equivalence and included components. For US mandates, check suitable OEWS occupation and geography wage estimates, and use ECEC only for appropriately scoped aggregate cost context. For India, PLFS can provide labor context and broad earnings where comparable. Seek role-specific disclosed ranges, transparent salary surveys, public pay schedules or actual approved quotes. Use regulatory primary sources and a qualified reviewer for employer contributions. Record each benchmark's release date, geography, occupation, source, limitations and retrieval date.

Compare low, typical and high only from aligned observations. Document the handling of shortages, specialized industries, remote work and seniority. If a reliable typical value is absent, leave it blank. If evidence is poor, supply an explicit scenario range with its assumption or leave the role unpriced. Candidate-stated pay belongs in candidate records independently of market assumptions.

## Calculation and execution

Use [the cost contract](../schemas/compensation-estimate.schema.json) for salaries, variable pay, employer contributions, benefits, recruitment, tooling, equipment, training, contractor fees and outsourcing. Label recurring, finite mandate and setup expenses. Use per-person or team scope. For part-time work, enter the actual pro-rated monthly salary or contracted hours. Annual and monthly recurring rates use 12 months per year. Hourly, daily and fixed fees depend on explicit scoped units. Supply mandate months or explicit mandate quantities. Setup is itemized and included in a total-workforce mandate budget check. Monthly and annual views report attributable costs using their explicit units, with one-time setup shown separately.

Run `compensation` for a cost component or array. A client brief may separately state the approved budget's currency, period and included scope. Validate a like-for-like comparison. Quote the known subtotal when other components are missing, and block a confident budget conclusion. Use the low and high values as bounds; the high value over a budget is conditional if the low still fits. Document any buffered scope and explain the mitigation.

**Worked example.** Two part-time staff at USD 2,000–2,600 monthly each cost USD 4,000–5,200 monthly and USD 48,000–62,400 annually. USD 1,200 total equipment is a separate setup line. For a 12-month mandate budget including setup, known expense is USD 49,200–63,600 before any unknown benefits. When differences in monthly location or employment models cannot be compared, show separate ranges.

**Outputs and validation.** Provide role range and units, headcount, component totals by period, setup, exposure to a hard cap, evidence freshness and unpriced components. Confirm that quotes use the same currency, duration and contribution scope before approval.
