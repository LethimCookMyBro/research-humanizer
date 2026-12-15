# Quality contract and gap closure

## v3.0.0 · publication checks

Start with the [24-capability index and schemas](../skills/research-paper-craft/references/v3-guide.md). The new runner composes bounded checks with the five pinned tools. Invalid configurations and input failures cannot grant clearance. Critical and major issues block the review queue; no numerical rejection probability or authorship verdict is produced. Inputs stay local by default, and public DOI lookup is explicit. Reports, samples and rule stores are private outputs.

The regression pairs measure **which changes raise a flag**, not whether the rewrite is better. The [separate synthetic model pilot](../evals/v3-pilot/README.md) records blinded ratings and all matched outcomes, including ties and cases favoring the plain arm. Four cases cannot establish general quality. [Known limits](KNOWN_ISSUES.md) apply.

Version 2.3.0 adds whole-paper drafting and ARS coordination to the 2.2.0 quality work. It does not claim every possible failure is eliminated.

## Whole-paper additions

| Requirement | Implementation | Evidence boundary |
| --- | --- | --- |
| Draft a whole paper, not only polish | Explicit modes, first-draft style and complete applicable deliverables | Static guide contracts, not a successful real manuscript run |
| Pair with ars-full | Dedicated Claude coordinator and host-specific adapter | Source interface inspected. No enforcement hook or live compatibility claim |
| Read related papers before drafting | Actual-study search, source access/locators, official venue and exemplar matrix | Procedure and blank records. Agent still needs real retrieval tools |
| Select relevant metrics | Definition, independent unit, input/code mapping and author decision | Suggestions are not measured outcomes. Auditor checks declarations only |
| Serve many researchers | Scoped accessible memory and approved context outside the plugin | No automatic access to other chats, no inferred personal identity |
| Adapt general humanizing to research | Compatibility matrix for uncertainty, terms, notation, Unicode and scores | No classifier or publication guarantee |
| Publish a versioned download | Main-only tested preview-release workflow | GitHub Release does not refresh an installed host cache |

The older revision-quality changes below remain available. Use minimal editing for existing text, not as a restriction on writing missing sections in full-paper mode.

| Gap | Change | Evidence boundary |
| --- | --- | --- |
| G01 Real-model quality | Public bilingual evaluation cases, prompt exporter and execution-record validator | Infrastructure delivered. Independent model and author evaluation not executed |
| G02 Author voice | Optional approved-sample profile and locked terminology in R07 | Guidance and blank contract, not learned author identity |
| G03 Semantic drift | Before/after claim ledger and lexical review tool | Detects selected candidates, not semantic equivalence |
| G04 Overediting | Minimal-edit default, unchanged controls and stopping rule | Examples and explicit contract, not a model quality score |
| G05 Whole-paper coherence | Reverse outline linking questions, methods, results and scope | Source-level review still required |
| G06 Weak examples | Source-bound English/Thai examples and 24 synthetic cases | Authored teaching fixtures, not recorded benchmark wins |
| G07 Checker defects | All five retained regressions pass; explicit severity and incomplete status | Supported syntax only, no universal parser |
| G08 Frozen instructions | Archived baseline, current fingerprints and explicit changed-rule manifest | Intentional changes are visible, not silently skipped |
| Real images and overview | Real-first selection, capture request, panel provenance and node/edge mapping | Hash identity is not study authenticity |
| Graphs | Independent units, uncertainty, data-to-export reconciliation and final-size review | No automatic certification of statistics or appearance |

## Working loop

```text
Study snapshot → literature / metric / author context → source-bound drafting or revision
        → before-after and source checks → actual-size / saved-artifact inspection
        → author decisions and explicit delivery status
```

Keep records proportional. A one-sentence edit needs no folder of empty CSVs. A full paper needs inspectable evidence for each material claim and visual. Missing originals trigger a researcher question, not a substitute.

## Tool contracts

Run from the repository root. All tools are local and read-only with respect to research inputs. The bundled Python auditors make no API calls and do not upload sources. The full-paper workflow separately requires authorized web or scholarly retrieval by the host; it is not an offline-only writing service.

```bash
python3 skills/research-paper-craft/scripts/lint_manuscript.py manuscript.md --json --fail-on-errors
python3 skills/research-paper-craft/scripts/review_revision.py before.md after.md --terms terms.json
python3 skills/research-paper-craft/scripts/audit_figures.py figure-manifest.json --root /path/to/project
python3 skills/research-paper-craft/scripts/audit_docx.py manuscript.docx --json
python3 skills/research-paper-craft/scripts/audit_full_paper.py full-paper-run.json --json
```

terms.json is a JSON list of exact protected phrases. It is not the entire voice-profile object. Text exports are analysis inputs only, never a reason to recreate a formatted DOCX. Reports can reveal filenames or draft details. Keep them outside public submission packages unless disclosure is authorized.

The text checker keeps the v2 lint_text list API and existing report keys. JSON schema_version is now 2, with status, severity and checked/not_checked scope. Exit 2 means a parse was incomplete or input could not be read. Exit 1 is selected by the failure flags. A zero exit never means scientific or authorship approval. Figure audit exits 1 for contract errors and can exit 0 with human-review candidates. Revision review reports findings without approving semantics.

## v2.5.0 manuscript checks

Start with the [synthetic demo](../skills/research-paper-craft/README.md#synthetic-demo). Use designated files only for actual manuscript work. Development and regression tests use invented inputs.

**Revision.** The original document-wide comparisons remain. The additional check groups clauses by the words left after extracting recognized tokens and ignoring whitespace. It cancels identical occurrences before comparing token positions. A token with unchanged frequency can move between groups even if another number was added elsewhere. Line and clause locations are one-based. Unmatched wording, ambiguous repeated frames, unrecognized notation and changes across hard line breaks need manual comparison. The tool does not know which version is correct.

**Questions.** `RQ_LABEL_REVIEW` is advisory. Keep labels in working records and when required by the venue or protocol. Review a real identifier in context. The text checker masks supported quotes, references, code and math. It does not read DOCX.

**Word references.** The [focused command](../skills/research-paper-craft/README.md#word-references) scans the main WordprocessingML document for selected English and Thai figure and table references. It distinguishes figure and table numbers, accepts Thai digits and checks short ascending ranges (at most 50 increments). It can associate a lettered panel with a parent caption, not establish that a panel exists. A reference to an external work may legitimately have no local caption.

Simple literal labels, cached SEQ results and selected level-zero list counters are supported. The counter path requires an explicit figure or table label with one placeholder, a directly applied list or linked paragraph style, and decimal or uppercase Roman format (I–C). See Microsoft's [paragraph numbering](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.numberingproperties?view=openxml-3.0.1) and [level text](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.leveltext?view=openxml-3.0.1) descriptions. Inferred labels are review aids, not rendered values.

Within a paragraph, inspect simple and split [complex fields](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.fieldchar?view=openxml-3.0.1) for explicit REF and PAGEREF bookmark names. Compare a cached REF only when its full visible result is a recognized label and the target starts in a recognized caption. The tool does not evaluate instructions or follow links. The existing field-error-text check also covers other Word XML parts. The reference scan stops at 4,096 recognized entries, sets `truncated` and returns exit 2 rather than reporting an unverified match.

## Figure manifest

Use schema_version 1 and a nonempty figures array. Every figure has id, kind, purpose, caption, evidence_status, claim_refs, pending_inputs, sources and review. Sources have id, relative path, sha256, role and origin. Paths are confined to the selected project root. The tool does not execute generation scripts or read outside that root. The current per-source limit is 64 MiB.

For cross-figure checks see the [display record and image source fields](../skills/research-paper-craft/README.md#display-record). Adding one display record enables comparison across the manifest. Omitting all of them leaves display checks unperformed. The reviewer still checks final pages, disclosures, permissions, and claim support.

Graph records need plot_data and generation_script sources, x/y labels, units and scales, chart_type, aggregation, independent_unit, missing_values, exclusions, transformations, numeric_columns and uncertainty. Declare none with a reason or name the actual interval method and unit_of_replication. Photo/screenshot records need original_image, capture_context and permissions. Overview nodes and edges map to source_id and locator. Conceptual figures need an explicit illustration_approval. Each mixed panel should be its own record.

Review source_verified_by and final_size_checked_by only after the corresponding review. Empty fields remain pending. A named reviewer is a declaration to inspect, not executable proof. Research outputs made by a generative model are a separate provenance case requiring manual review, not a loophole for replacing absent photographs.

## External sources

Checked 16 November 2026. These motivate source preservation and reporting checks; they do not certify this software or impose one journal's format on every paper. Recheck the selected venue before submission.

- [Nature image integrity](https://www.nature.com/nature/editorial-policies/image-integrity) describes original-data retention and constraints on image manipulation.
- [PLOS Biology submission guidance](https://journals.plos.org/plosbiology/s/submission-guidelines) gives journal-specific figure and data-presentation requirements.
- [Nature AI policy](https://www.nature.com/nature/editorial-policies/ai) distinguishes assistive use, accountability and unverifiable outputs.
- [Agent Skills specification](https://agentskills.io/specification) describes metadata and progressive disclosure.


## v2.3.3 research-reasoning extension

The [architecture audit](plans/v2.3.3-architecture-audit.md) identifies overlapping existing rules before additions. R48–R50 add scoped gap/contribution/impact decisions, feedback validation and an audit output contract. They extend research-paper-craft; they do not replace its Humanizer or add a second workflow.

### What the layers establish

| Layer | Responsibility | Does not establish |
| --- | --- | --- |
| Humanizing | Readable prose that retains source claims and approved voice | A defensible research gap merely because the wording is persuasive |
| Reasoning procedure | Read actual literature, methods and results; trace gap/RQ/evidence and record scoped decisions | Universal novelty, causality or demonstrated impact without sufficient evidence |
| Optional record audit | Check declared statuses, required references and inconsistent assertions | That any referenced source is true, has been opened, or supports the assertion |
| Software/static tests | Regressions, old APIs, routes, bilingual rule IDs and protected file integrity | Agent compliance, model-quality gains, live ARS coordination or native Word layout |

Use Verified, Partially Supported, Unverified, Proposed, Contradicted and Not Applicable for scoped support judgments. Keep Passed, Failed and Not Run for operations. A complete record does not close a research gap. A consistent script result leaves scientific_verification as not_performed_by_this_tool and submission_approved false.

The optional [record contract](../skills/research-paper-craft/references/research-reasoning-records.md) references the existing ledgers. Old CSV headers, the full-paper JSON template and archived rule fingerprints remain unchanged. No extension means the previous script checks only. A lightweight language edit must not be turned into an unsolicited literature audit.

[Research-reasoning scenarios](../evals/research-reasoning-scenarios.md) describe future agent evaluation. They are not reported as executed model trials. See [the upgrade report](UPGRADE-v2.3.3.md) and [verification](VERIFICATION.md) for actual results and remaining limits.

## v2.3.4 safeguards evidence boundary

Version 2.3.4 adds R51–R56 and the earlier opening/concision amendment. The 72-item map establishes instructional coverage only. The supplied guide is a synthesis, not an inspected transcript of each advisor comment. Referenced private sources were not fetched, copied or published. Scoped measurement checks do not prescribe the same experiment to every discipline.

Runtime auditors are byte-identical to v2.3.3. There is no automatic image-mark interpretation, event-log analysis, online-file read-back, privacy certification or rendered-layout validation added by these instructions. Authored scenarios are not model responses. Local test results and integrity checks appear in the new verification record. Live ARS, independent model/reader evaluation and native Word rendering remain Not Run.

## v2.3.5 publication craft

R57–R61 extend existing task-loaded guides rather than create a second skill. The additional review checks reader progression, natural prose research questions with retained internal IDs, early author-defined terminology, actual equation dependency, paper-wide visual semantics, numbering/captions and panel-level provenance. Venue, accessibility, rights, reporting and scientific evidence override layout and brevity preferences. The guide distinguishes externally licensed illustrative product assets from study evidence. A missing required original still triggers a researcher question. The active English reference set was inspected for explicit VR/XR, device and conference-specific mandates; no named VR-only mandate was found. Existing conditional empirical examples remain examples, not required methods. Added synthetic scenarios cover other disciplines. Tests inspect instructions and packaging; they cannot certify reader engagement, publication acceptance or scientific truth.

## v2.4.0 linked findings and reviewed exports

Use the [optional linkage record](../skills/research-paper-craft/references/research-reasoning-records.md#finding-linkage) when an argument joins units across displays. Confirm that the underlying key and window actually match. Reconciled counts do not prove identity. The [reviewed export check](../skills/research-paper-craft/README.md#reviewed-export) hashes only the file passed on the command line, not paths suggested by a record. Never update the evidence hash to make a different candidate pass.

## v2.3.6 narrative continuity

R57 checks the incoming premise and outgoing implication of each paragraph using the existing paper map. It requires a supported bridge or reordering at abrupt transitions, a whole-paper read in actual reader order after compression, and a conclusion returning to the opening question. An interesting insight is earned by evidence; no fabricated drama, hidden results or mandatory positive outcome. These are editorial review instructions, not an automatic story-quality score.
