# Changelog

## 3.7.0 Preview, 2026-12-18

- The current assistant separates pooled and within-group results, checks transitions against linked records, distinguishes rates from counts, and tests whether repeated citations are actually independent.
- Check endpoint changes against dated evidence and limit approvals to the version and decision they cover. Give a finding, clearance or explicit gap for every requested item.
- Put each panel letter directly below its own image, centered even when widths differ. Check the exported page against the caption and venue rules. [Example](evals/reader-contrast/centered.png).
- [Fresh runs of the original eight cases plus eight contrast cases](evals/reader-contrast/README.md). No old answers were carried into the new runs. [Release notes](docs/releases/v3.7.0.md).

## 3.6.0 Preview, 2026-12-18

- Apply the relevant publication craft checks in final reading order. Recheck the opening, terminology, math, display references and visual provenance after changes.
- Distinguish feedback, verified changes and actual acceptance. Challenge a strong conclusion with the observation that could change it.
- Check additional English and Thai majority expressions against exact counts without carrying the cue into a different clause. [Release notes](docs/releases/v3.6.0.md).

## 3.5.0 Preview, 2026-12-18

- Review claims and citations in chat. Check study design, statistics, competing explanations, figures, cross-section agreement and reviewer closure. [Host trial](evals/host-review/README.md).
- Retire the verdict import/export loop. File checks flag the same statement or previous draft offered as evidence. [Migration](docs/releases/v3.5.0.md).

## 3.4.0 Preview, 2026-12-18

- The AI in the current session reads claims and evidence directly, even for pasted text without Python. Check argument, novelty, statistics, visuals, wording and reviewer requests against the actual material.
- Removed the separate inference client, its three CLI options and its report panels. Use plain file checks for reproducible diagnostics. No model setup or JSON exchange is needed. [Migration and release notes](docs/releases/v3.4.0.md).

## 3.3.0 Preview, 2026-12-17

- Combine Python and a local reviewer in one skill-led evidence review. Check source excerpts and changed inputs without a reply file. Support designated drafts and existing evidence graphs.
- Preserve deterministic flags, reject self-evidence and partial numeric quotes, and report model coverage, missing evidence and failures separately. [Release notes](docs/releases/v3.3.0.md).

## 3.2.0 Preview, 2026-12-17

- Separate counts and shares for unequal denominators. Compare named rates on common exposures and check declared significance against p-values and matched confidence intervals.
- Pair local evidence checks with a host LLM review packet. Bind replies to the evidence snapshot, exact claim text and source IDs. Reject stale replies or proposed edits.
- Move historical summaries out of both README introductions. Add a screenshot of the actual offline demo, a two-line Quick Start and expandable prompts. [Release notes](docs/releases/v3.2.0.md).

## 3.1.0 Preview, 2026-12-17

- Compare supported English and Thai count conclusions with the two cited conditions, including ties and reversed order. Report both result locations without rewriting the source.
- Avoid attachment alarms for intact group–value pairs changing order. Cross-check row shares against distinct participants with any matching outcome when complete IDs are available.
- Add four academic writing review cues and three proposal-specific cues, preserve quoted passages, and tighten evidence, meaning and rebuttal checks. See the [release notes](docs/releases/v3.1.0.md).

## 3.0.0 Preview, 2026-12-15

- Add an offline-first publication audit, ten review lenses, local HTML and Markdown reports, and [24 executable capabilities](skills/research-paper-craft/references/v3-guide.md). The five existing scripts are unchanged.
- Check meaning and numbers across designated documents, track source dependencies and changed results, and distinguish harmless housekeeping from material or unresolved study deviations.
- Recompute CSV results, compare restricted equation implementations, generate themed SVG charts, inspect PNG and SVG properties, and compare plotted evidence.
- Check citation passages, contribution comparisons and supplied venue requirements. Public DOI lookup is separate and opt-in. Draft reviewer responses against actual changes.
- Add [Humanizer 5 modes](skills/research-paper-craft/references/v3-writing.md), reverse outlines, definitions, approved voice samples, conservative compression and project-scoped preferences.
- Include randomized comparison packets, the [synthetic model pilot](evals/v3-pilot/README.md), regression pairs and bilingual examples. No human evaluation or publication approval is implied.

## 2.5.0, 2026-12-14

- Compare where evidence occurs in otherwise unchanged clauses. Review swaps in values, units, formulas, citations and qualifiers without flagging intact sentence moves. Recognize compact measurements, Thai-adjacent numbers and selected threshold operators.
- Flag printed question labels for review outside supported protected text. A protocol or venue may require the label.
- Check figure and table callouts against captions in a selected DOCX. Report missing bookmarks or cached labels that disagree with a recognized target. Use `--references-only` for a focused result.
- Provide a bilingual synthetic demo. Keep plugin tests separate from private research. Fix an excessive delay when reviewing a long unclosed numeric citation.

## 2.4.0, 2026-12-13

- Route drafting, revision and audit work directly to the bilingual publication guide. Keep question IDs in working notes by default, define used terms early and trace equations to their use.
- Compare figure numbers, caption references, component labels and category styles across declared display records. Separate original study captures from licensed illustrations.
- Check optional cross-result linkage and compare a selected file against its recorded review hash. A byte match never implies submission or acceptance.
- Exercise the path escape check with a real directory junction when Windows denies symlink creation.

## 2.3.6, 2026-12-13

- Extend bilingual R57 with evidence-grounded reader progression, paragraph and section boundary checks, concise logical bridges and continuity after compression.
- Make the supported insight and return to the opening question the narrative payoff. Preserve early abstract disclosure, negative results, limitations and article-specific structure.
- Add authored cross-disciplinary scenarios and static contracts. No new pipeline or runtime script changes.

## 2.3.5, 2026-12-13

- Add task-loaded bilingual R57–R61 publication craft guidance across disciplines.
- Connect narrative, natural question phrasing, field terminology and early definitions to existing paper and claim maps.
- Require meaningful and explained mathematics, consistent visual encodings, checked caption/number/panel references, selective figures and tables, and preferred early/top placement when suitable.
- Distinguish original research images from rights-checked external illustrative assets, with source and processing records.
- Retain venue-specific exceptions, material limitations, scientific reporting and existing approval boundaries. No universal VR, hardware, quantitative or numbered-RQ requirement.
- Add static contracts and authored cross-disciplinary scenarios. Retain existing runtime tools, rule bodies and ARS state ownership. Live model, ARS and native Word evaluation are not claimed.

## 2.3.4, 2026-11-24

- Merge the prior grounded-opening and information-preserving concision amendment.
- Add bilingual R51–R56 safeguards mapped to 72 user-supplied lessons. Reuse existing records and preserve all R00–R50 bodies.
- Cover feedback origin and mark targets, actual study versions, event and clock definitions, denominators, cross-artifact dependencies and authorized recipient-specific delivery.
- Add 25 authored pressure scenarios and 29 static contract tests. The five runtime auditors are unchanged.
- Keep private linked source records out of the package. Their underlying events were not independently inspected.
- Publish the maintainer-authorized Preview using the existing tested release workflow. Live model/ARS behavior and native Word checks remain Not Run.

## 2.3.3, 2026-11-17

- Add a bilingual research-reasoning module for scoped gaps, contribution, impact, RQ/evidence alignment and limits.
- Reuse the existing QA, decision, paper-map, literature and metric records. Separate six support states from execution status and gap existence from closure.
- Extend the existing full-paper record auditor with an optional, backward-compatible reasoning_review member. No new skill, pipeline or scientific certification.
- Add feedback classification, validation and approval rules. Preserve language-only humanizing and scientific-change approval.
- Route ARS checks through its existing stages and handoff. No live integration or model-quality result is claimed.
- Publish the maintainer-approved Preview after rerunning all suites. The earlier candidate verification remains a dated pre-publication record.


## 2.3.2, 2026-11-17

- Close seven retained punctuation-probe misses with contextual tests and preserve the original probe unchanged.
- Add selected lowercase dot-spacing, fullwidth/small stop, multiword fragment, quotation-balance and source-character diagnostics.
- Protect complete soft-wrapped quotes and common dotted technical forms. Expose invisible controls in reports without rewriting research inputs.
- Keep source-bound writing, real-image requirements, ARS integration and Word-first safeguards. Expand bilingual review guidance and synchronize package/site versions.
- Retain explicit grammar, rendered-glyph and live-model limitations.

## 2.3.1, 2026-11-17

- Added context-aware punctuation candidates to the read-only text checker, including sentence-level comma load across soft wraps.
- Added safe handling of common citations, quoted strings, numeric ratios/times and technical punctuation.
- Added bilingual R47 punctuation guidance and required section-level review during drafting, revision and ARS handoff.
- Preserved scientific notation, complete sentences and all original evidence/Word/full-paper guards. Thresholds are advisory, not authorship scores or quotas.
- Added synthetic positive, protection and CLI regression tests. Live model and Word quality remain unverified.

## 2.3.0, 2026-11-17

- Added explicit full-paper, revision and read-only audit modes while retaining R00 to R40.
- Added a prompt-level ARS adapter and research-full Claude command. ARS remains a separate CC BY-NC dependency, with its confirmations and integrity checks intact.
- Added bilingual guidance for current primary-source search, exemplar analysis, official venue rules and metric-to-data decisions before drafting.
- Added scoped private author context, source-bound drafting and complete artifact handoffs to writers, reviewers and formatters.
- Added a research-specific policy for Aboudjem Humanizer concepts without importing its score, personality injection or aggressive rewriting defaults.
- Added a read-only full-paper record auditor and synthetic tests. These do not verify source truth or model quality.
- Added release notes and a version-gated preview release workflow. A release does not itself refresh installed Claude caches.

## 2.2.0, 2026-11-16

- Added an author-approved voice profile, minimal-edit/stop rules and source-level before/after claim review in the existing writing guides.
- Replaced source-free substitution examples with source-bounded English/Thai teaching fixtures and whole-paper coherence checks.
- Fixed all five retained text-checker regressions. Added explicit severity, checked scope, incomplete status and conservative wording candidates.
- Added read-only revision and figure audits, including local hash checks, CSV sanity checks and evidence-linked overview nodes/edges.
- Strengthened real-first photo/screenshot provenance, researcher requests, graph independent units and final-size review.
- Added a 24-case public synthetic evaluation bank, prompt export and execution-record checks. Independent model quality is not established.
- Retained Word-first safeguards, upstream Humanizer and licenses. Archived baseline fingerprints and documented intentional rule revisions.

## 2.1.0, 2026-11-16

- Added Word-first preservation guards and task-loaded English/Thai layout guidance under R31 to R40.
- Covered character and word spacing, line and paragraph spacing, Thai combining marks, table density, equation rendering and code correspondence, column gaps, fields, and final saved-file review.
- Added a read-only DOCX structural preflight with synthetic-fixture tests. It does not fix or render manuscripts.
- Added unfilled layout QA and equation-to-code records plus 20 unexecuted Word acceptance scenarios.
- Bumped both plugin manifests and the core skill to 2.1.0. Preserved all original R00 to R30 bodies, Humanizer source, and text-checker code.
- Native Word repairs and model compliance remain unverified. The five existing text-checker audit failures remain open.

## Plugin packaging 2.0.1, 2026-11-15

- Added native Claude Code and Codex plugin manifests and repository marketplace catalogs.
- Made plugin-manager installation the recommended route in both READMEs.
- Replaced installation URL placeholders with `LethimCookMyBro/research-humanizer`.
- Documented Claude Code namespacing, Codex CLI commands, migration, and management.
- Added offline packaging regression tests. Live host installation remains unverified.
- Kept the core skill at `2.0.0` and preserved all bundled skill files. The five known checker failures remain open.

## Documentation and licensing edition, 2026-11-15

- Added the Research Humanizer repository identity and English and Thai GitHub READMEs.
- Added local installation guidance for Claude Code and Codex, with safe copy commands and project-scope alternatives.
- Kept the installed skill identifier `research-paper-craft` and the core skill version `2.0.0` unchanged.
- Preserved all existing guidance modules, the original Humanizer file, and the checker implementation.
- Added an MIT license, verified upstream notices, known-issue documentation, publishing guidance, and contribution instructions.
- Retained the previous audit as history and recorded current documentation verification separately.

Historical note for the documentation edition only. At that point the five targeted v2.0 regressions were still open. They were fixed in 2.2.0. Independent model and native Word workflows remain unverified.
