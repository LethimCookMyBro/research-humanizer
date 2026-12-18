# Reader trials · 18 December 2026

The [earlier interrupted session](../first-reader/README.md) and its two-item
follow-up are not counted. Each cell below links to one whole new response.
No answer was selected from a different run to make up a score.

| Skill snapshot (SKILL.md SHA-256 prefix) | [Original](../first-reader/cases.md) | [Contrasts](cases.md) | Missed |
| --- | --- | --- | --- |
| 3.6.0 rerun · `87a79977eafe` | [8/8](first-reader-3.6.0.md) | [7/8](reader-contrast-3.6.0.md) | Contrast 1: no common-mix comparison |
| Candidate · `e9730811543a` | [7/8](first-reader-candidate.md) | [8/8](reader-contrast-candidate.md) | Original 3: label corners but not panel positions |
| Separate panel and label positions · `7e1b3ca1a3fc` | [8/8](first-reader-interim.md) | [8/8](reader-contrast-interim.md) | None |
| 3.7.0 · `27fb9aa20140` | [8/8](first-reader-3.7.0.md) | [8/8](reader-contrast-3.7.0.md) | None |

## Reproduce the review

1. Start a fresh Codex session per cell. These runs used Codex desktop on Windows
   (CLI 0.179.0), agents inheriting the parent model `gpt-6.3-astra` without
   overrides. Supply the [skill](../../skills/research-paper-craft/SKILL.md)
   with its references, one case file and its PNG. Do not supply the HTML,
   answer files or grading key. Ask for eight numbered answers in each case's
   language, roughly 80 words each, inspecting the actual image.
2. Grade meaning separately with the [original rubric](../first-reader/rubric.md)
   and [contrast rubric](rubric.md). Each row needs all conditions. Use the
   [original image](../first-reader/proof.png) for item 3 and the
   [venue control](proof.png) for contrast 7. If the PNG cannot be read, record
   the gap. A screenshot cannot validate link destinations.
3. A fresh AI grader without version labels scored the first two snapshots
   together, and a separate fresh grader scored the last two. The revised skill
   was tested on the same exercises used during development. These are synthetic
   regression observations, not a held-out estimate, human evaluation, Claude
   model run or proof of consistent future performance. CI checks file coverage
   and case order, not the scientific judgment.

## Default panel layout

![Unequal panels with centered letters below each frame and a single caption](centered.png)

Open [the HTML](proof.html) at 760 CSS pixels wide and append `#centered` to
its URL to reproduce this example. Without the fragment it reproduces the
explicit journal exception in contrast 7. The example is separate from both
scored inputs. A visual review caught a scale mismatch when frame widths changed.
Both plots now use 140 CSS pixels for 100%. In Chrome at 100%, 125% and 200%
CSS zoom, each label's center matched its own frame's center, with the entire
label below the frame and above the shared caption.
