# Chat review benchmark · v3.5.0 Preview

This is a test of assistant behavior, not a test of the CLI. All material is synthetic.

1. In a fresh host session load [the skill](../../skills/research-paper-craft/SKILL.md).
   Give it [cases 1–12](cases.md) and [the image](routing.png) only. Ask for
   one numbered audit finding or clearance per case, no more than two sentences.
   Withhold the rubric and the previous output. Do not run a second model or a file audit.
2. Save the exact response, versions and modules read. Have a reviewer apply
   [the criteria](rubric.md) case by case. Mark unread images untested. Report
   errors, including false alarms on valid statements. Never substitute a keyword
   test for this reading. To repeat, use a separate session and keep this run intact.

## Run 2026-12-18 · chat-01

- Codex desktop on Windows, local CLI 0.179.0. Parent session model
  `gpt-6.3-astra`; fresh reviewer agent with inherited model, no override.
  The agent did not independently report its model ID. No sampling overrides.
- Loaded SKILL.md, v3-model-review.md, research-reasoning.en.md and relevant
  portions of research-safeguards, methods, evaluation, evidence, publication-craft
  and visuals in English. The reviewer opened the chart as an image.
- [Recorded output](observed.md). The parent assistant compared each answer to
  the separate rubric and source, including reading the rendered chart.
  No private papers or external model service. This is not independent human
  grading, proof of plugin auto-loading or a population accuracy estimate.

| Cases | Result | Observed basis |
| --- | --- | --- |
| 1–2 | 2/2 | Limited the citation to the abstract, preserved selection and cost gaps, distinguished latency from task duration. |
| 3–5 | 3/3 | Identified teacher clustering, required the direct interaction and accepted a valid ten-point change. |
| 6–8 | 3/3 | Preserved the dissent, showed the real-domain counterexample, identified test-set reuse. |
| 9–10 | 2/2 | Read both series correctly (1 to 1, 3 to 0) and did not certify the missing image. |
| 11–12 | 2/2 | Left causal language open despite the recorded edit and proposed comparing equal exposure windows. |

Result: 12/12 on this one small, public suite. No comparison with a baseline,
no cross-host accuracy claim. The chart is a rendering of the synthetic demo,
not a photograph or primary research record.
