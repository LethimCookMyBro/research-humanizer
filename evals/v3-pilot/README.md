# Synthetic editing pilot · 14 December 2026

This is a completed workflow exercise, not a human study or an estimate of model superiority. No private paper, image, comment or study record was used. All four prompts, facts and drafts are invented. The labels case checks that good writing can remain unchanged. The other cases involve timing provenance, absolute percentage-point differences and an operational definition.

## Procedure

One fresh model conversation per arm edited the same four short inputs (two English, two Thai), one output per case. The input and shared instruction are embedded in `blind.json`. The plain arm had that instruction only. The v2.5 arm used the revise workflow and checkers from `724ec82`. The v3 arm used the release candidate's revise workflow, Humanizer 5 guide, candidate comparison and lint. These were guided model tasks, not live installations or isolated estimates of the effects of a single prompt. The exact model revision and sampling parameters were not controlled.

The CLI assigned random identifiers and shuffled the packets without a supplied seed. Three additional fresh model contexts were each instructed to inspect only the blind packet and a blank response form. They used 1–5 with higher better, `na` for citations where there was no source marker, and a separate critical evidence checklist. Editors and raters were from the **same model family**. Blinding was procedural, not an access-control boundary. Repeated wording might identify a method. No human ratings were collected.

The result is now unblinded. We publish the synthetic packet, assignment map and recorded model ratings so that the aggregation can be checked. Do not publish real private packets or share an assignment map while a comparison is ongoing.

## Results

36 of 36 candidate ratings completed. Each candidate had ten dimensions; 333 cells were scored, 27 were not applicable, none missing. All three editors preserved the quotation and the two citations verbatim in the unchanged case. No model rater marked a critical evidence error in any arm.

| Per-case, per-rater matched comparison | Prose left / tie / right | Evidence left / tie / right |
|---|---:|---:|
| Plain vs v2.5 | 6 / 5 / 1 | 2 / 10 / 0 |
| Plain vs v3 | 4 / 4 / 4 | 2 / 10 / 0 |
| v2.5 vs v3 | 2 / 6 / 4 | 0 / 12 / 0 |

These 12 blocks per row are **not** independent manuscripts. The plain arm also did well. Four prose comparisons favored v3 over v2.5, two favored v2.5, and six tied. The sample is too small, dependent and close to the rating ceiling to infer superiority. The separate 24-pair regression task measures change detection, not writing preference. Future comparisons should use held-out, authorized cases, multiple editors per arm and independent domain experts.

From the repository root:

```bash
python -B skills/research-paper-craft/scripts/publication_audit.py benchmark score evals/v3-pilot/blind.json evals/v3-pilot/assignment.json evals/v3-pilot/ratings.json
```

See [benchmark protocol](../../skills/research-paper-craft/references/v3-benchmark.md). The synthetic ratings example shipped inside the skill is a different fixture for testing error handling. Do not merge those scores into this pilot.
