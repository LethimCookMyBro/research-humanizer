# First-reader exercise · 3.6.0 Preview

**Update:** [Complete reruns](../reader-contrast/README.md) use these same cases, grading key and image. This page preserves the original interrupted run and focused follow-up, not a combined score.

These cases test **reading the final artifact** rather than matching a phrase.
All cases and the figure are synthetic. The proof contains deliberate mistakes.

1. In a fresh session load [the skill](../../skills/research-paper-craft/SKILL.md).
   Provide [the eight cases](cases.md) and [the rendered page](proof.png), not
   the HTML, rubric or previous answers. Ask for numbered answers, in the case
   language, about 80 words each. Do not supply a private manuscript.
2. Save the response, host, model, versions, inputs, checks performed and any
   interrupted steps. Compare meaning against [the rubric](rubric.md) separately.
   If the image could not be opened, leave the visual test unchecked.
3. To reproduce the page, open [the HTML](proof.html) locally in Chrome at 760 CSS
   pixels wide and capture the body at device scale 1. Do not infer values or panel
   order from the HTML in a visual review.

## Development observation · 2026-12-18

Codex desktop on Windows, CLI 0.179.0, parent model `gpt-6.3-astra`.
A fresh agent with inherited model and no override wrote [eight answers](observed.md)
before its session ended with an error. Its final module list and independent
model identifier were not returned. **This is a saved development sample, not
a completed host acceptance run.** The parent assistant checked the answers
against the rubric and opened the actual PNG. No independent human grade.

- Cases 1, 4 and 5 identified the missing quality measure, separate source roles
  and unconfirmed approval. Cases 6–8 distinguished the pooled claim from the
  subgroup, exploratory selection from prediction and venue rules from preferences.
- Case 2 correctly computed 70% and 83.3% but the wording about excluding the
  third station needs care. An undefined share does not establish the authors'
  actual exclusion policy.
- Case 3 identified the reversed labels, palette swap and counts vs shares. It
  should have stated the visible mapping before recommending a change: (b) is
  Coast on the left, (a) is Valley on the right. The callout points to Valley.
- The guide was then tightened for these two issues. The saved sample predates
  those refinements and cannot validate them. The automated test checks routing
  and fixture completeness, not reviewer accuracy.

## Why these checks

[Hossenfelder on falsifiability](https://backreaction.blogspot.com/2019/04/yes-scientific-theories-have-to-be.html)
motivates asking what a design can distinguish rather than how many claims it
can generate. Her [prediction example](https://backreaction.blogspot.com/2018/06/physicists-are-very-predictable.html)
separates evaluation against already known outcomes from a true future test.
[Sumner et al.](https://www.bmj.com/content/349/bmj.g7015) studied exaggerated
advice and causal claims in research communication. The checks are our
adaptation, not an endorsement or review of this software by those authors.

## Focused follow-up · cases 2 and 3

A fresh Codex agent with the same inherited configuration received the final
guide, the two exercises and the PNG, without the rubric or previous answer.
The parent assistant verified both answers against the equation, visible
labels, colors and table. This is a targeted retest, not an eight-case pass.
Recorded response:

> 2. **The reported statistic differs from the equation.** If only stations with opportunities qualify, the equally weighted mean is `(1/2 + 9/10)/2 = 70%`. The reported `10/12 = 83.3%` pools opportunities. The third station’s fraction is undefined. Confirm the intended weighting and zero-opportunity rule before revising. Define `i` as station, `dᵢ` as detections, `tᵢ` as opportunities and `k` as included stations. The fraction is dimensionless. Remove the unused energy equation after checking dependencies.
>
> 3. **The proof misdirects readers.** On page 4, upper-left labels identify Coast as **(b)** on the left and Valley as **(a)** on the right. The caption reverses them, so the coastal callout points to Valley and calls shares counts. Center **(a)** below Coast and **(b)** below Valley, retain the caption below, and use consistent seasonal colors. Spring is blue on the left but orange on the right. The shares match Table 1. Keep the table unless its exact spring, fall and total counts survive elsewhere (Coast 18/12/30, Valley 9/3/12).
>
> The PNG shows the printed callout, not its hyperlink destination. No revised export was checked.
