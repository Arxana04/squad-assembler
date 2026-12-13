# Running the skill

## Deliver a recruitment mandate

Create a private case directory outside the skill source. Record the intended business outcome or requisitions in the [brief contract](../skill/squad-assembler/schemas/brief.schema.json). Use the plan to verify which business roles are needed, the delivery responsibilities, sourcing and evaluation questions. Give leaders three structures with their scope, hiring order, capacity trade-offs, cost coverage and explicit growth triggers. Ask for approval of job-related screening criteria before evaluating profiles.

Use run-specific local output paths. Keep each file as the record for that run and retain reviewer approvals separately. For a market-only mandate, complete the playbook's evidence ledger and document outstanding questions with no applicant intake.

For candidate work, confirm processing authority and run the import. Review diagnostics before covering the available records. A status of 2 can include a usable output when a subset failed. Resolve duplicate claims at the authorized source and rerun. Prepare a redacted comparison with role evidence locators, missing claims needing follow-up, budget scope, unavailable constraints and validation questions. Use allocation to explore staffing options. Archive or delete case files per client retention policy.

## Runtime and known limits

- The standard CLI and builder use Python 3.10+ and the standard library. Optional text-layer PDF extraction requires `pypdf` or Poppler. Install the pinned extra via `python3 -m pip install -r skill/squad-assembler/scripts/requirements-pdf.txt` in a virtual environment.
- Files are restricted to 16 MiB and ZIP intake to 128 MiB expanded and on disk, up to 1,000 file items. The PDF adapter supports up to 100 pages. The import caps evidence records at 24 MiB serialized and the diagnostic log at 4 MiB. Use smaller batches for oversized inputs. If diagnostic records are truncated, the CLI requires a smaller reimport before candidate comparison.
- The evidence matcher uses configured phrases and source sections. It lacks OCR, credential verification and semantic interpretation. Validate representative documents and criterion vocabulary before making conclusions.
- The allocator accepts up to 50,000 pair comparisons and 450 fillable slots. Search is bounded by a configurable node count and worst-case work grows with role and candidate overlap. Recheck scarce assignments across any split batches.
- The local cost model compares only approved quantities in one currency. The funnel is a planning simulation with fixed weekly stages and rates, and the case owner supplies capacity and validation.

## Verify a release

Run the unit and integration suite, the synthetic benchmark and `python3 build.py`. Confirm that an independently extracted archive can run the demo. The build uses a fixed allowlist so private case data and test artifacts cannot enter the ZIP through directory enumeration. Audit changes to the allowlist and review synthetic assets before distribution.

## Extended consulting case

The [incremental checklist](development-checklist.md) tracks the extension. Use [the synthetic client](../skill/squad-assembler/assets/demo-client.json) to demonstrate `discover`, `master-plan`, `approve` and `categorize`. The [CLI workflow](../skill/squad-assembler/references/workflow.md) explains the local commands and report formats. The six practice playbooks and older requisition commands retain their entry points.

Draft and revise the structured brief with the host. Keep compensation sources and assumptions current, and request a fresh approval after any authoritative brief change. Approval receipts verify the relationship to the exact plan and names supplied by the case operator. They do not verify a reviewer's identity. Store receipts and reports in the client case directory. The candidate ZIP contains one pseudonymous index, role qualification sheets and diagnostic references. It remains personal data wherever source passages or filenames can identify a person. Avoid committing any real case files and verify the recipient and retention scope before sharing.

The workforce optimizer compares finite documented staffing options. It does not create evidence, search compensation sources by itself or automatically extract free-text briefs. The host performs semantic extraction and source research when allowed, then invokes the local CLI for reproducible calculations. Full report data is available in JSON. For a short case, present only the sections relevant to the decision. An explicitly limited search yields the best options it evaluated rather than a claim of global optimality.
