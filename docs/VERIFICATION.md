# Verification record

## v3.7.0 Preview, 18 December 2026

The [paired trial record](../evals/reader-contrast/README.md) distinguishes the previous interrupted exercise from new, complete runs. The direct review is performed by the current assistant. A structural test checks that trial answers cover the eight case IDs in order and the illustrated inputs differ. It does not score scientific correctness or stand in for a live host test.

Separately, the review's binary transition bounds were checked by enumerating all feasible integer overlaps for each of 23,820 combinations of complete cohort size (1 through 40), previous passes and later passes. Both limits agreed with enumeration. This assumes identical units and complete observation. It is not a new CLI estimator.

## v3.6.0 Preview, 18 December 2026

The [first-reader trial](../evals/first-reader/README.md) includes a rendered synthetic proof, separate criteria, the observed response and limitations. CLI tests exercise explicit majority cues, adverse clauses, negations, denominators and rounding. They do not certify the assistant's interpretation, caption placement or speaker attribution. Software publication does not close any underlying research project.

## v3.5.0 Preview, 18 December 2026

The [synthetic host trial](../evals/host-review/README.md) records inputs, responses, checks, host and model for the current instructions. The previous spot check did not record enough metadata to reproduce it. No live manuscript, native Word or end-to-end ARS workflow was tested.
The graph suite tests stale references, self-support, old draft aliases and rejection of the retired import option. A diagnostic is not a semantic verdict.

## v3.4.0 Preview, 18 December 2026

[Current-session review](../skills/research-paper-craft/references/v3-model-review.md) is a skill instruction, not a Python inference step.
Regression tests check the audit option set, file and project checks with socket connections monitored, and rejection of a previous draft as independent evidence. A clean CLI report cannot establish that a host followed the instructions.

In one synthetic host exercise, the research question concerned learning but the only reported outcome was reading time (8 to 5 minutes). The reviewer requested both exclusions and removal of a causal inference. The AI distinguished the unanswered question, unavailable figure and remaining causal assertion from the completed exclusion edit. This is a spot check, not an accuracy estimate.

The 24 packaged regression pairs and a separate 322-case synthetic grid (150 count comparisons, 72 attachment cases and 100 denominator cases) had no misses or false alarms on these fixtures. Neither evaluates unrestricted prose.

## v3.3.0 Preview, 17 December 2026

The retired local reviewer was tested on synthetic claims, missing evidence and a Thai revision with changed numbers and citations. These observations apply only to the [archived version](https://github.com/LethimCookMyBro/research-humanizer/releases/tag/v3.3.0).

## v3.2.0 Preview, 17 December 2026

- The synthetic matrix checked 888 English and Thai statements about counts and proportions with unequal denominators (592 reversed or false ties, 296 consistent), 588 significance cases varying alpha and p-value bounds, and 48 difference/ratio interval cases. Expected outcomes matched in all 1,524 variants. This is targeted regression coverage, not independent accuracy across disciplines.
- One host reviewed [four synthetic evidence pairs](https://github.com/LethimCookMyBro/research-humanizer/tree/v3.2.0/skills/research-paper-craft/examples/v3/model-review). This historical run does not measure reviewer reliability or verify third-party model identity.
- The README screenshot is an actual local Chrome render with the NUMBER_MISMATCH filter. Run Quick Start in a clean copy to reproduce it. The publication checks are offline; no manuscript or real participant data was used.
- Repeat the packaged suites from the repository root: `python -B -m unittest discover -s tests` and `python -B -m unittest discover -s skills/research-paper-craft/tests`. See the [model review guide](../skills/research-paper-craft/references/v3-model-review.md) for the separate host step.

## v3.1.0 Preview, 17 December 2026

Synthetic, local comparison grid: 150 count conclusions (two languages × 5 × 5 count pairs × three directions); 72 group permutations (six phrasings × three value pairs × four moves); 100 unit checks (50 event datasets × two units). Before the fix, 100 contradictory answers were missed, 12 intact reorderings were flagged and 12 equal participant shares prompted review. After the fix, the expected flags matched across all 322 variants. They are regression cases selected after observing failures, not independent estimates of accuracy.

Run the packaged tests in `test_v3_story.py`, `test_v3_semantics.py`, `test_v3_consistency.py` and `test_v3_pipeline.py` for the bilingual count matrix, adversarial controls and CLI checks. No research manuscript is part of these tests.

## v3.0.0 Preview, 15 December 2026

The [24-capability guide](../skills/research-paper-craft/references/v3-guide.md) maps inputs to executable checks and outputs. All verification used synthetic material, including generated Office and PDF fixtures. No researcher manuscript or participant data was needed. The five earlier standalone scripts are unchanged from `724ec82`.

| Check | Observed result |
| --- | --- |
| Baseline v2.5.0 | 128 repository, 410 skill and 5 historical tests passed. |
| Windows, Python 3.11.9 | 132 repository tests passed, 658 skill tests passed and 1 skipped (no unprivileged symlink creation), 5 historical tests passed. PDF text extraction exercised with pypdf. |
| Packaging and lint | The skill validator accepted the skill. The manifest covers 171 payload files. Ruff 0.14.10 default lint and formatting checks passed on 45 new Python files. |
| Browser | The synthetic HTML report showed 80% reported vs 75% recomputed, an unresolved build difference and a separate internal note. Tested filtering, empty results, reset, English/Thai controls, the jump to evidence and narrow/wide layouts. The two local landing pages were also checked. |
| Output integrity | A new directory is required. Fixtures exercise rejected overwrites, protected quotes and numbers, scoped rule changes, missing evidence, altered charts and conflicting versions. |

An additional Ruff security scan flags the standard-library XML parser (S314). The readers have byte, depth and element limits, require UTF-8 and reject DTDs and user-defined entities. These checks do not make arbitrary documents trustworthy. Review the [input limits](../skills/research-paper-craft/references/v3-guide.md#input-limits--ขอบเขตไฟล์) first.

`python -B skills/research-paper-craft/scripts/publication_audit.py --demo` deliberately reports `blocked`. That is the expected outcome, not a build failure. With `--fail-on-findings` this example exits 1. Use `benchmark regression` instead of `--demo` to replay the 24 paired revisions. The v2.5 checker flagged 4 of 14 protected changes; v3 flagged 14. Neither flagged any of the ten controls. These are development fixtures, not held-out performance estimates.

The [separate masked editing pilot](../evals/v3-pilot/README.md) contains 36 model ratings across four examples. On prose, v3 had four wins, six ties and two losses against v2.5. It is not evidence of human preference or consistent superiority. No live Claude/Codex installation, ARS run, native Word rendering, acceptance prediction or scientific validation is claimed. See the workflow runs for the exact published commit and Linux test results.

## v2.5.0 verification scope, 14 December 2026

The revision, prose and DOCX scripts changed. Historical auditor hashes remain pinned alongside explicit current hashes. Synthetic tests exercise swaps with unchanged totals, intact moves, Thai negation, compact units, threshold comparisons, multiline citations, protected prose and a long unfinished numeric citation. Word tests use temporary XML packages. They cover list numbering, field results, bookmark destinations, focus mode, mixed languages, truncated scans and byte preservation.

Run the [three suites](../CONTRIBUTING.md#test-a-change) and the [bilingual demo](../skills/research-paper-craft/README.md#synthetic-demo). See the workflow runs for the published commit. Passing these checks does not demonstrate live host behavior, native Word rendering, semantic fidelity or model writing quality.

## 2.3.3 publication preparation, 17 November 2026

The maintainer authorized publishing the existing candidate. Its source archive has SHA256 `8792aabcfd2d8a029dee6cad4baa93d03e17df60c4011bf87ae8b42188fe3958`. The source base was reconstructed from that archive and its reverse patch and matched Git tree `1e7dd35abf8e52e3e53392b61841764b46f0416e` exactly.

Only publication wording, version labels, download links and their checksum were adjusted after the candidate. Scientific guidance, runtime code, legacy records and tests are unchanged from the candidate. All 82 repository checks, 355 skill tests and 5 historical regressions were rerun locally and passed. The publication workflow runs these suites again before releasing. Check that workflow's result, not this local record, to establish public CI and release status.

The candidate-stage report below and its JSON record retain the original Not Run entries. Live Claude/Codex/ARS execution, model-quality evaluation and native Word validation remain Not Run. Tests do not certify scientific validity.

## 2.3.3 unpublished candidate, 17 November 2026

The exact source tree of v2.3.2 was inspected before changes. Base commit `dc9819514ea24abea5e924d9545de6b3ebfbe709` has tree `1e7dd35abf8e52e3e53392b61841764b46f0416e`. The baseline suites were rerun and all 387 tests passed. No GitHub mutation, publication or public deployment was performed for this candidate.

| Executed candidate suite | Result |
| --- | --- |
| Repository, documentation and website contracts | 82 passed |
| Skill tools and contracts | 355 passed |
| Retained historical regressions | 5 passed |
| Total | 442 passed |

These are software tests and static instruction contracts with synthetic fixtures. Python 3.13.5 was used for the final working-copy checks. The 34 initial new record tests first produced 21 assertion failures on the baseline auditor. The 11 new static contracts produced 9 assertion failures before the guidance existed. Ten additional edge tests exposed four defects in the intermediate implementation. All 44 new record tests and 11 new static contracts now pass. Existing tests were not weakened or edited.

Checks cover unsupported novelty, missing gap literature, missing RQ evidence, incomplete metric declarations, causal and impact inflation, result/finding inconsistency, negative and replication contributions, qualitative/theoretical paths, scientific-change approval, optional-schema compatibility, malformed field types and input preservation. The lightweight and ARS tests inspect instructions and declared ownership only. They do not run agents or demonstrate coordination.

All pre-existing numbered rule bodies R00–R47 were compared with the pinned baseline and remain unchanged in both languages. The original Humanizer, four other scripts, Word guides, legacy CSVs, full-paper JSON template and release workflow were also checked byte-for-byte. Optional reasoning fields do not change legacy record outputs when absent. A consistent record never grants scientific or submission approval.

The [machine-readable record](verification/release-v2.3.3.json) includes actual commands, source hashes, changed files and explicit Not Run items. [Upgrade report](UPGRADE-v2.3.3.md) · [Architecture audit](plans/v2.3.3-architecture-audit.md) · [Candidate notes](releases/v2.3.3.md).

Live Claude/Codex/ARS runs, independent model/author evaluation, actual gap validity judgments, native Word rendering and public CI/publication are **Not Run** for this candidate. The 14 [agent scenarios](../evals/research-reasoning-scenarios.md) are an evaluation plan only. Tests do not prove scientific correctness or publication readiness.

## 2.3.2, 17 November 2026

Source preparation executed 71 repository/documentation tests, 311 skill tests and 5 historical regressions. All 387 passed. The 90 new tool tests first ran against the exact v2.3.1 linter and produced 38 assertion failures with no test errors. New documentation contracts also failed before the corresponding patch. After implementation the complete suites passed. The release workflow reruns them on the published commit.

The original 28-case public synthetic probe is retained byte-for-byte. All seven previously unflagged gap inputs now trigger their intended review diagnostics. Previously passing probe controls and existing detection expectations are preserved. Additional tests cover source positions, valid quotations across soft wraps, technical notation, multilingual controls, CLI return codes, unchanged input bytes and deterministic malformed-text cases. Test counts are not model-quality scores.

Only the selected syntax and patterns are covered. Unusual quotation conventions, arbitrary dotted identifiers, general grammar and rendered missing-font boxes still need review. No live host installation, ARS paper run, native Word check or independent model evaluation is claimed. Core evidence, figures, methods, full-paper guidance and the original Humanizer remain unchanged apart from the main routing sentence/version and the expanded punctuation guide.

[Executed record](verification/release-v2.3.2.json) · [Before/after probes](verification/punctuation-probes.v2.3.2.json) · [Patch notes](releases/v2.3.2.md)


## 2.3.1, 17 November 2026

The patch adds context-aware punctuation candidates and bilingual drafting guidance. It does not remove punctuation automatically or certify prose as human-written.

| Local suite against the supplied v2.3.0 archive plus this patch | Result |
| --- | --- |
| Repository contracts | 58 passed |
| Skill tools and contracts | 221 passed |
| Unchanged historical regressions | 5 passed |
| Total | 284 passed |

The local archive predates the ten discovery-website tests on current main. Source-preparation CI and the publication workflow run the complete current repository, including those website tests, before publication. Read their actual logs rather than treating this local count as a claim about remote execution.

The 87 new tool cases cover positive candidates, scientific/technical exclusions, wrapped sentences, source lines, severity, unchanged inputs and CLI exits. Before implementation the initial 72-case set had 33 failures. A subsequent 13-case edge set exposed eight failures, and two citation cases exposed two more. All are now passing. Seven of eight new instruction contracts failed before their implementation.

Common citation, quote, ratio, timestamp and numeric-range false positives were repaired. Approximate grammar, unrecognized notation, unsupported citation/quotation forms and Thai sentence segmentation remain outside the tool's certification scope. New punctuation findings are advisory. Existing hard house-style rules and incomplete-parse status remain distinct. Raw inputs are not modified.

Original rule bodies R00 to R46, Word-layout guides and the bundled Humanizer remain unchanged. The writing-guide preambles and core now load the separate R47 punctuation module. ARS handoff forwards it. New behavioral scenarios are proposed only. Independent model quality, host integration and native Word repair were not tested in this patch.

[Machine-readable record](verification/release-v2.3.1.json) · [Release notes](releases/v2.3.1.md) · [English guidance](../skills/research-paper-craft/references/punctuation.en.md) · [คู่มือภาษาไทย](../skills/research-paper-craft/references/punctuation.th.md)

## 2.3.0, 17 November 2026

| Suite | Local result |
| --- | --- |
| Repository contracts, packaging and release configuration | 50 passed |
| Skill tools and contracts | 134 passed |
| Retained historical regressions | 5 passed |
| Total | 189 passed |

All three suites were executed with Python 3.13.5. The 12 new full-paper instruction contracts failed before their implementation. The 29 new record-auditor tests failed before the script existed. The four release-configuration tests failed before its workflow and notes existed. The final local suites pass. Original R00 to R40 reference modules and the bundled original Humanizer remain byte-identical to 2.2.0. The new modules add R41 to R46 plus a separate integration guide. The prior rule-map remains a fingerprint of those unchanged historical rule bodies, not the runtime package version.

The ARS full command, orchestration contract, writing entry, license and relevant setup were inspected at the source pins in the integration record. The Aboudjem skill, README and MIT notice were inspected as a design reference. The Codex sibling's README was checked separately. ARS was not vendored, installed, or run. The general Humanizer CLI and its 55-pattern catalog were not copied into this package.

The record auditor reads synthetic JSON fixtures. It tests declared completeness and relationships, not the truth of declarations. Even a consistent report always returns submission_approved false. It does not retrieve papers, select a scientifically valid metric, invoke ARS, run code, authenticate photographs, check semantic equivalence or render Word.

Live Claude Code and Codex integration, independent model evaluation, real full-paper production and native Word inspection were not performed. The 12 added full-paper acceptance scenarios are an unexecuted evaluation plan. No private manuscript, user screenshot or original study asset is published.

[Machine-readable record](verification/release-v2.3.0.json) · [Integration contract](INTEGRATION.md) · [Proposed full-paper scenarios](../evals/full-paper-scenarios.md)

The release workflow reruns all suites on the published main commit before creating a preview release and source archive. Check that workflow's actual status. Local tests and the presence of a workflow do not establish that publication has succeeded.

## Reproduce the current revision

```bash
python3 -B -m unittest discover -s tests -v
python3 -B -m unittest discover -s skills/research-paper-craft/tests -v
python3 -B docs/audit-v2.0/audit_regressions.py skills/research-paper-craft
```

## Historical 2.2.0 record

## 2.2.0, 16 November 2026

| Suite | Result |
| --- | --- |
| Repository contracts and evaluation-record checks | 34 passed |
| Skill tools and contracts | 105 passed |
| Retained historical regressions | 5 passed, previously all failed |
| Total | 144 passed |

These are software tests and static instruction checks, not tests of human authorship or scientific quality. The five historical tests are retained unchanged. New tool tests were first run before implementation and 34 of 38 failed. Eight new instruction contracts failed before the guide changes. Additional malformed-JSON and symbol-context regressions were reproduced and repaired.

The supplied 2.1.0 archive was reconstructed as a Git tree matching upstream `be654c513ed5401f0c9eee00351a44807c65ac34` at commit `21dfaf56da1f59fbd48d5810d8b867ec9a667cc1`. The new current rule map records deliberate changes to 20 language-specific bodies. Its prior 62-body map is archived. Both Word-layout modules and the original Humanizer are unchanged.

The 24 synthetic evaluation cases were exported for baseline and skill conditions. No model was called by that exporter. Independent model trials were **not executed**. The connected read-only delegation attempt failed before yielding a model response. No fake response or benchmark score was substituted. Native Word repair, live host installation and rendered figure workflows remain unverified.

The current code was tested with Python 3.13.5. Figure tests use synthetic local files and records. Hashes prove byte identity, not image authenticity. Revision flags are lexical candidates, not proof of semantic equivalence. All study data and screenshots remain outside this public package.

[Machine-readable record](verification/release-v2.2.0.json) · [Gap closure and tool contracts](QUALITY.md) · [Evaluation protocol](../evals/README.md)

## Reproduce

```bash
python3 -B -m unittest discover -s tests -v
python3 -B -m unittest discover -s skills/research-paper-craft/tests -v
python3 -B docs/audit-v2.0/audit_regressions.py skills/research-paper-craft
```

All three commands should succeed for this revision. A new GitHub workflow runs them with read-only repository permissions. Local success is not a claim that the remote workflow has already run.

## Historical records

- [Word-layout 2.1.0](verification/word-layout-v2.1.0.json)
- [Plugin packaging 2.0.1](verification/plugin-packaging.json)
- [Original targeted audit](audit-v2.0/README.md)

Old logs describe old revisions. They are preserved rather than rewritten as if their failures had never occurred.

## Local v2.3.4 candidate verification, 23 November 2026

The candidate-stage record reports 111 repository checks, 355 skill tests and 5 historical regressions, totaling 471. The 29 added static contracts first exposed missing guidance on the prior baseline. All 102 old bilingual rule bodies and five runtime auditors were preserved. The 72-item instructional map is not independent verification of the underlying private source files or a model evaluation.

## v2.3.4 publication preparation, 24 November 2026

The maintainer authorized publishing the reviewed candidate. Its ZIP SHA-256 is `f887102b6602cfd00e6ef473a05966477f4f2d59457e34f264b8f3ce7362e5b7`. The published base is commit `664cf952cfa6854ccf4fcc67145e4b9492226207`. The candidate and the locally prepared payload passed all 471 tests again. Publication-only edits reconcile current version labels and release wording while retaining existing published history. The existing workflow independently tests the actual remote commit before issuing its preview release.

The historical [candidate verification](verification/release-v2.3.4.json) records the original Not Run items. Live ARS integration, independent model and reader evaluation, and native Word rendering remain Not Run. The release workflow result establishes publication status. These tests do not establish scientific correctness or publication readiness.

## v2.3.5 verification scope, 13 December 2026

The implementation extends the pinned v2.3.4 source at ecf1d828665d2f6c9c78ec78f4c2c680111b2b05. New publication-craft contract tests were added before the guidance and run on the verification branch. See the branch and release Actions runs for actual test outcomes. Existing runtime scripts and historical rules are intended to be unchanged; the release workflow reruns existing checksum, rule-fingerprint, static and runtime regressions. Authored scenarios are Not Run as model evaluations. Independent readers, live Claude/Codex/ARS coordination, native Word, rendered paper aesthetics and real study verification are not established by these checks.

## v2.4.0 verification scope, 13 December 2026

The full-paper and figure auditors changed intentionally. Tests retain the original v2.3.4 hash snapshot, pin the two revised scripts separately and compare the entire script set. Synthetic regressions cover mislabeled study images, renamed panels, conflicting encodings, mismatched linkage counts, missing endpoint references and a one-byte change under the same filename. The Windows boundary test uses a directory junction only if symlink creation raises error 1314. It still exercises a real path outside the test root.

See the release workflow for the executed checks. These checks do not establish live host integration, scientific correctness, permission to reuse an image, rendered layout, author approval or submission.

## v2.3.6 verification scope, 13 December 2026

R57 is intentionally extended in both languages. The remaining publication craft rules, existing numbered rules in other guides, and runtime scripts are unchanged. See the actual GitHub Actions checks and release run for test status. New authored scenarios remain Not Run as model evaluations. Static contracts cannot establish reader engagement, actual prose quality, scientific validity, live ARS coordination or native Word layout.
