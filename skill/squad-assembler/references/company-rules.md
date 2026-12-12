# Original Pro Staffino reference

The original public website repository was reviewed at revision `32513e4f68c9663340dae928da66bcc59632caec`. Its README, service catalog, Talent Calculator, “Better Together” examples, frontend styling and architecture notes informed this extraction. Its React/Vite/Tailwind web interface and separate backend are outside this skill's runtime boundary. The skill uses a Python CLI, data contracts and self-contained playbooks. [Original README](https://github.com/Arxana04/prostaffino/blob/32513e4f68c9663340dae928da66bcc59632caec/README.md) · [Architecture](https://github.com/Arxana04/prostaffino/blob/32513e4f68c9663340dae928da66bcc59632caec/ARCHITECTURE.md)

| Original practice | Original positioning, summarized |
| --- | --- |
| Permanent Recruitment | Full-lifecycle placement for sustained workforce needs |
| Contract Staffing | Project, seasonal and specialist staffing with a known engagement horizon |
| Executive Search | Discreet, retained search for strategic leaders and board roles |
| Volume Hiring & Rampups | Batch delivery for repeatable roles and sizable workforce expansion |
| Talent Pool Analysis | Market, geographic, compensation and capability research |
| Recruitment Process Outsourcing (RPO) | Embedded, end-to-end or modular recruitment operations |

[Original service catalog](https://github.com/Arxana04/prostaffino/blob/32513e4f68c9663340dae928da66bcc59632caec/src/data/servicesData.js)

## Talent Calculator display

| Practice | Website timeline | Website delivery assignment |
| --- | --- | --- |
| Permanent Recruitment | 14–21 days | 2 dedicated recruiters |
| Contract Staffing | 48–72 hours | Contract squad lead and sourcer |
| Executive Search | 21–35 days | 1 retained partner and 2 researchers |
| Volume Hiring & Rampups | 30–45 days, batch rollout | Sprint pod with 5–8 recruiters |
| Talent Pool Analysis | 14–21 days, inherited default | 2 dedicated recruiters, inherited default |
| RPO | Continuous on-demand pipeline | Embedded onsite or remote talent team |

The immediate sprint selector changes the displayed timeline to 7–12 days for every practice. Headcount, seniority and industry are displayed inputs with no influence on the calculation at the reviewed revision. The calculator branch did not define a separate Talent Pool Analysis estimate. The skill reproduces staffing and timelines as a historical display only. Website pool counts, cost savings, placement or retention figures, statutory claims and commercial warranties are excluded from operational outputs because their assumptions and applicability are unverified. The skill's funnel and practice-routing rules are separate proposed models. [Talent Calculator source](https://github.com/Arxana04/prostaffino/blob/32513e4f68c9663340dae928da66bcc59632caec/src/components/TalentCalculator.jsx)

## Brand and squad examples

Use the Pro Staffino name and a direct, evidence-oriented recruiting voice. The original site has a documented teal and mint system for the main experience, with navy, blue and lavender in its talent tools. The skill adopts the calculator's blue accent for agent metadata. The original SaaS, GenAI and GCC squads are website illustrations. Build role structures from the actual outcomes, existing ownership and constraints. [Website design notes](https://github.com/Arxana04/prostaffino/blob/32513e4f68c9663340dae928da66bcc59632caec/FEATURES.md) · [Squad examples](https://github.com/Arxana04/prostaffino/blob/32513e4f68c9663340dae928da66bcc59632caec/src/components/BetterTogetherSection.jsx)
