# Sourcing and evidence collection

Start from the role outcome and approved evidence requirements. Make one focused title-and-skill query, one broader synonym or adjacent-title query and platform-specific filters. For each query, inspect a small representative sample. Log the platform, authorized account owner, search date, location scope, filters, observed counts, limitations and calibration changes. Broaden one assumption at a time. Never use neutral-looking demographic proxies to narrow the pool.

| Manual channel | Approach |
| --- | --- |
| Naukri / Resdex | Use its Boolean and field filters. Try domain titles used by candidates and apply the permitted relevant work location and experience scope. |
| LinkedIn Recruiter | Test title families and keyword Boolean separately, with role-related skill and location filters. Use the account's allowed export and sharing path. |
| Zoho Recruit | Map authorized ATS fields to the CSV or JSON schema. Keep manually approved source locators and any documented consent or reuse limits. |
| Indeed | Use the employer tools available to the account. Calibrate job titles and location on the search interface or use a permitted applicant export. |
| Professional portfolios and domain communities | Verify the candidate's contribution and transferability through a relevant project or published work. Consider professional associations, campus career offices or specialist communities appropriate to the role, with permission before reuse. |

Links describe product interfaces, not rights to automate access or export. [Naukri](https://www.naukri.com/blog/recruiter-resdex/) · [LinkedIn](https://www.linkedin.com/help/linkedin/answer/a415399/search-in-linkedin-recruiter-and-recruiter-lite-faqs?lang=en) · [Zoho](https://help.zoho.com/portal/en/kb/recruit/faq/articles/zoho-recruit-faq?src=recruit-header) · [Indeed](https://www.indeed.com/candidates)

## Candidate and evidence formats

- PDF, DOCX and TXT use headings such as **Work Experience**, **Skills**, **Education**, **Certifications**, **Projects**, **Responsibilities** or **Achievements**. Experience evidence preserves relevant role, employer, work dates and responsibilities as reported in the source lines when they appear under recognized headings. The parser avoids extrapolating tenure or aggregating overlapping dates. PDF output includes page and line, DOCX includes paragraph, and TXT includes line. Layout-heavy, handwritten and scanned documents may need a corrected export.
- When explicitly supplied, use `Availability date: YYYY-MM-DD`, `Location preference: …`, `Employment type: permanent, contract` or `Salary expectation: USD 95000 annual`. The import parses only recognized formats. Use structured JSON for other rate or date formats after authorized normalization.
- A CSV uses a header row in UTF-8. Supported columns include `candidate_id,name,email,resume_text,skills,experience,responsibilities,education,certifications,projects,achievements,location_preference,availability_date,employment_types,compensation_amount,compensation_currency,compensation_basis`. Use pipes inside lists and regular CSV quoting for embedded commas or newlines. All three compensation columns are required when giving a rate. IDs should be opaque.
- [Candidate JSON](../schemas/candidate-export.schema.json) is an array. Use `claims` with category and quoted or accurately transcribed candidate evidence, with a locator. Keep dates and compensation in explicit fields. The original upload and validated pool record number provide provenance for structured evidence.
- ZIP accepts the five formats above. Every failed member receives an issue if the archive can be enumerated.

The matcher uses case-insensitive, token-bound phrase evidence across appropriate categories. It checks configured contextual terms in the same evidence fragment and flags common negation or incomplete credential wording. It does not perform identity inference, credential validation or semantic entailment. For meaningful comparisons, have the reviewer validate sample excerpts and use calibrated context terms or structured claims to handle highly variable vocabularies. Use `evidence_prompt` to record the human verification question. Preferred direct evidence earns twice the criterion weight, and approved transferable evidence earns the weight. Mandatory transferable evidence stays unsupported until a human approved a direct equivalent and verified it. [Assessment source registry](sources.json)
