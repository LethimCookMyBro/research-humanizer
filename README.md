<div align="center">

# Research Humanizer

Check the numbers behind a paper, then revise it in Claude Code or Codex.

[![Version](https://img.shields.io/badge/version-3.6.0-2563eb?style=flat-square)](CHANGELOG.md)
[![License](https://img.shields.io/badge/license-MIT-0f766e?style=flat-square)](LICENSE)
[![Languages](https://img.shields.io/badge/guides-English%20%2B%20Thai-475569?style=flat-square)](skills/research-paper-craft/SKILL.md)
[![Status](https://img.shields.io/badge/status-preview-b45309?style=flat-square)](docs/KNOWN_ISSUES.md)

<a href="README.md">English</a> · <a href="README%28TH%29.md">ภาษาไทย</a>

[Quick Start](#quick-start) · [Install](#install) · [Use](#use) · [Scope](#scope) · [Validation](#validation)

**[Project website](https://research-humanizer.vercel.app/)** · [Release v3.6.0](https://github.com/LethimCookMyBro/research-humanizer/releases/tag/v3.6.0)

</div>

**The abstract says 80%. The CSV shows 3 out of 4, or 75%.** Here's how the local report flags the mismatch in a sample paper.

![Offline demo report comparing the abstract’s 80% with the 75% computed from the CSV](docs/images/review-demo.png)

<a id="quick-start"></a>
## Quick Start

Run the demo from the repository root with Python 3.10+. No plugin or manuscript needed.

```bash
cd skills/research-paper-craft
python -B scripts/publication_audit.py --demo --report-dir ../../review-demo
```

Open `review-demo/index.html` at the repository root. The demo contains deliberate errors. Choose a new output directory for each run.

**v3.6.0 Preview** · [Release notes](docs/releases/v3.6.0.md) · [Audit guide](skills/research-paper-craft/references/v3-guide.md)

The AI in your chat [checks claims against evidence](skills/research-paper-craft/references/v3-model-review.md) directly. Paste an excerpt or designate a file. No second model or JSON exchange is needed. Python can check numbers and citations in files. The offline demo above tests the script, not the AI.

Try: “Audit each claim against its source. Check the study design and figures,
then tell me what the strongest alternative explanation is and which reviewer
requests remain open.” [First-reader examples](evals/first-reader/README.md) · [Evidence review trial](evals/host-review/README.md)

<a id="install"></a>
## Install

### Claude Code

Run inside Claude Code, one line at a time.

```text
/plugin marketplace add LethimCookMyBro/research-humanizer
/plugin install research-humanizer@research-humanizer
```

Then invoke the skill in the requested mode.

```text
/research-humanizer:research-paper-craft Audit draft.md without editing.
```

### Codex CLI

Run in your terminal, not the chat.

```bash
codex plugin marketplace add LethimCookMyBro/research-humanizer
codex plugin add research-humanizer@research-humanizer
```

Start a new session and use `/plugins` to check installation. Select `research-paper-craft` with `$` or ask Codex to use it. The plugin is named `research-humanizer`; its bundled skill is `research-paper-craft`. A compatible host with plugin support and Git is required. Only the local checks require Python 3.10+. No hooks or MCP servers are added.

<details>
<summary><strong>Update, migration and standalone installation</strong></summary>

Claude Code terminal update.

```bash
claude plugin marketplace update research-humanizer
claude plugin update research-humanizer@research-humanizer
claude plugin list
```

Codex marketplace refresh.

```bash
codex plugin marketplace upgrade research-humanizer
```

Check the installed version in `/plugins`. Restart the host session. A refreshed catalog, a GitHub push or a GitHub Release does not prove the installed cache changed. Releases identify downloadable revisions; plugin updates still depend on their configured source and version. If a desktop app still shows an older version, check that its installation and the CLI use the same account/configuration. Back up local customizations before reinstalling. Do not delete the entire host configuration directory.

For a standalone installation, copy the complete `skills/research-paper-craft` folder into `~/.claude/skills/` or `~/.agents/skills/`, or the corresponding project directory. Do not enable both standalone and plugin copies. Keep references, scripts and license notices together.

</details>

Commands follow the [Claude plugin guide](https://code.claude.com/docs/en/discover-plugins) and [Codex CLI reference](https://learn.chatgpt.com/docs/cli/reference).

<a id="use"></a>
## Use

After installation, replace `draft.md` with your filename and send this prompt:

```text
Use research-paper-craft to audit draft.md.
Flag unsupported claims with their locations. Do not edit the file.
```

<details>
<summary><strong>Full prompt for drafting a paper</strong></summary>

```text
Use research-paper-craft in full-paper mode.
Draft each applicable section from the supplied study materials.
Search primary studies and check the venue rules and metric definitions.
Use only author-approved context. Preserve established terminology.
Check each revised claim against its source, scope and uncertainty.
Use original evidence images and verified data for graphs.
Match every diagram component and arrow to the method.
Ask me for missing inputs instead of inventing substitutes.
Edit a copy of the Word document. Keep the original intact.
Return the manuscript and verification report separately.
```

</details>

For writing feedback, use [review mode](skills/research-paper-craft/references/v3-writing.md). Add `--genre proposal` for aims, dependencies and feasibility.

### Full paper with ARS

Install ARS separately in Claude Code. Its own license is **CC BY-NC 4.0**. Our MIT license does not relicense that dependency. This package does not copy or install ARS for you.

```text
/plugin marketplace add Imbad0202/academic-research-skills
/plugin install academic-research-skills
```

After both plugins are loaded, invoke the coordinator in Claude Code.

```text
/research-humanizer:research-full Draft from my sources. Ask if any are missing.
```

Alternatively, load `research-humanizer:research-paper-craft` first, then run `ars-full`.

```text
/academic-research-skills:ars-full Use research-paper-craft throughout.
```

The coordinator loads the actual installed ARS pipeline, not a copy of it. Missing ARS stops the ARS route. It is a **prompt-level adapter**, not an enforcement hook, and it preserves ARS's researcher confirmations. It does not submit a paper or fabricate a finished experiment from a topic.

For Codex, install the upstream [ARS-Codex distribution](https://github.com/Imbad0202/academic-research-skills-codex) and select its installed `academic-research-suite` skill alongside `research-paper-craft`. Ask for ARS full-paper orchestration and our contract in the same request. Claude slash commands and hooks do not transfer automatically. See the [integration guide](skills/research-paper-craft/references/ars-integration.en.md) for the exact source versions, permissions and known conflicts.

[ARS integration history](CHANGELOG.md#230-2026-11-17 "Full-paper support since v2.3.0")

<details>
<summary><strong>Without ARS or when revising only</strong></summary>

Use `research-paper-craft` with an explicit `full-paper` request for the standalone procedure. This must not be reported as an ARS run. Select `revise` for existing text and `audit` for a read-only report. Existing Word masters still require the Word-first path.

</details>

### What a useful edit looks like

*An authored teaching example, not a model benchmark.* The supplied note states only that the method combines sensor readings. No evaluation results are supplied.

| Draft | Source-bounded revision |
| --- | --- |
| Our groundbreaking framework seamlessly integrates sensor measurements and demonstrates robust real-world performance. | The method combines sensor readings. |

The performance claim is flagged as unsupported, not silently treated as true. A clear sentence such as “The logger records each action and the corresponding workpiece state” can stay unchanged.

<a id="scope"></a>
## Scope

| Area | Contract |
| --- | --- |
| Humanizing | Source-bound prose from the first draft, private author context, minimal changes during revision |
| Scientific meaning | Trace sources, compare before/after claims, preserve negation, scope and citation attachment |
| Whole papers | Draft all applicable sections with ARS or standalone. Link questions, literature, metrics, results and limitations |
| Mathematics | Editable equations, defined symbols and units, implementation mapping |
| Graphs | Reproducible plot data, independent units, calculated uncertainty and final-size review |
| Real images | Matching originals, capture context, consent and disclosed processing |
| Overview / infographic | Evidence-linked nodes and arrows, readable hierarchy, no decorative invented components |
| Word and submission | Preserve DOCX structure, inspect native Word pagination and every final page, audit anonymity |

Guidance is task-loaded in one language. An ordinary paragraph edit does not load all guides. Start with [SKILL.md](skills/research-paper-craft/SKILL.md), [writing](skills/research-paper-craft/references/writing.en.md), [visuals](skills/research-paper-craft/references/visuals.en.md) or [Word layout](skills/research-paper-craft/references/word-layout.en.md). Optional record templates are in [assets](skills/research-paper-craft/assets).

<a id="validation"></a>
## Validation and limits

See [VERIFICATION.md](docs/VERIFICATION.md) for test commands, results and coverage. The [evaluation cases](evals/README.md) use synthetic data. Passing these checks does not establish writing quality, live ARS integration, native Word repair or installation in your host.

| Tool | What it does not certify |
| --- | --- |
| Full-paper record audit | Whether sources were actually read, the study is valid, or the paper is ready |
| Text checker | Scientific truth, every syntax form, or AI authorship |
| Revision reviewer | Semantic equivalence or correct citation attachment |
| Figure audit | Photo authenticity, permissions, statistical recomputation or rendered quality |
| DOCX preflight | Native Word pagination or visual layout |

Python audits are local by default and do not modify research inputs. Only `--lookup-dois` sends designated public DOIs to Crossref. Host-led literature searches use the authorized network tools. [Tool usage and schemas](docs/QUALITY.md). A no-flags report is not submission approval. Follow the venue's AI-disclosure policy. This project does not promise detector evasion, paper acceptance or a particular number of stars.

## Contribute

[CONTRIBUTING.md](CONTRIBUTING.md) · [Known limits](docs/KNOWN_ISSUES.md) · [Changelog](CHANGELOG.md) · [Publishing](docs/PUBLISHING.md) · [Website and search setup](docs/DISCOVERY.md)

Useful contributions are reproducible edge cases, source-bounded bilingual examples and recorded host/model trials. Never submit private manuscripts, participant data or credentials without authorization.

## License and attribution

[MIT](LICENSE). The original Humanizer by [Siqi Chen](https://github.com/blader/humanizer) is retained with its [MIT notice](licenses/humanizer-MIT.txt) and [provenance](THIRD_PARTY_NOTICES.md). This is an independent project, not an endorsement by the providers of Claude Code or Codex.


ARS is separately installed under CC BY-NC 4.0. The inspected Aboudjem Humanizer informs a research-specific compatibility policy, not a bundled AI detector or an unrestricted rewrite pass. Its [MIT notice](skills/research-paper-craft/licenses/aboudjem-humanizer-MIT.txt) and [source record](skills/research-paper-craft/provenance/integrations.json) are retained.

## Research reasoning review

Use the same `research-paper-craft` skill. Request a Scientific Audit or Research Gap Review to inspect gap evidence, originality, impact, RQ alignment and finding support without editing the manuscript. In revise mode separate scientific proposals from language edits and obtain researcher approval for substantive changes. The optional extension of `audit_full_paper.py` checks declarations, not scientific truth. [Guide](skills/research-paper-craft/references/research-reasoning.en.md).
