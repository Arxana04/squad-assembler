# Resume handling and review

Use files the client has authorized for this specific recruitment purpose. Check their permissions to download, process, retain and share the records, including any terms of the export platform. Keep input files and outputs in a private working directory. If an agent host would upload resume data to a remote service, use the CLI directly on an approved local machine or use an approved execution environment. Share evidence summaries only with authorized recipients. Apply the client's retention and deletion policy to inputs, outputs, backups and chat excerpts.

The CLI reads explicit local files and never executes macros, triggers outreach, opens links from files or extracts archive members to disk. The Poppler adapter uses a temporary private directory removed automatically. It limits file size, archive members, expanded ZIP data, PDF pages and evidence volume. Nested ZIPs, unsafe archive paths, links, encrypted files and unsupported members produce issue records. Treat untrusted file parsing as an isolated, least-privilege workload and maintain your local PDF parser. CLI limits on PDF pages and input size do not bound all parser memory or CPU.

Comparison IDs are opaque. Candidate names and email addresses supplied in structured inputs are used locally for possible duplicate detection and omitted from normalized output. Email patterns, common phone patterns and labeled personal fields are removed from excerpts. Names, contacts or sensitive details can still appear in filenames and unstructured prose, so review quotations and filenames before sharing. Identity, exact address, dates of birth, demographic data, photos, graduation years, school prestige and employer prestige are not scoring criteria. Use approved credentials, role scope and actual job-related evidence. Never infer a protected trait from a name, school, address, gap or employer.

## Intake statuses

- `error` identifies a failed file, ZIP member or export record. The importer continues with independent valid inputs and returns status 2 if any error occurred. Read the local JSON and state which inputs were affected. Repair or obtain authorized replacements.
- `duplicate_file` identifies an identical successful file. Check whether it entered the intake via more than one source.
- `possible_duplicate` is based on repeated supplied ID or an identity or strong text signal. Verify securely against authorized records. Exclude unresolved alternatives from automated allocation and have a reviewer retain the correct rows with a traceable correction before rematching.
- `incomplete` identifies missing usable text, truncation or ambiguous candidate constraints. Structured copies, heading cleanup and manual confirmation can resolve these issues.

Match statuses are evidence states. A supported phrase still needs human confirmation. Missing evidence is not a finding that the person lacks the ability. Unsupported mandatory attributes, candidate-provided constraints and potential skill gaps should become structured follow-up questions.
