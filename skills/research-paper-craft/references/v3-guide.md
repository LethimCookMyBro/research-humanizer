# Publication audit · คู่มือตรวจงานก่อนส่ง

The AI in the current session [reviews the evidence](v3-model-review.md) directly. Do not invoke another model. Python checks authorized files independently. Pasted text needs no setup or JSON exchange.

Use explicit paths only. Never search a private folder for a manuscript or upload it. Run with Python 3.10+ from the installed `research-paper-craft` directory. The examples are synthetic. The five earlier scripts remain independent and unchanged.

ระบุไฟล์ที่อนุญาตเท่านั้น ไม่ค้นโฟลเดอร์ส่วนตัวเอง เลือกโหมดตามที่ผู้ใช้ขอ งานปรับสำนวนอย่างเดียวไม่ต้องตรวจทั้งโครงการ ตัวอย่างทั้งหมดเป็นข้อมูลจำลอง

For the 24 workflows below, use [these decision rules](v3-model-review.md#where-a-match-is-not-an-answer) for interpretation. `located` and `lexical_link` identify passages, not resolved requests or supported conclusions. Chart recommendations, outlines, compression candidates and reply drafts require your review before use.

**Migration from 3.4 or earlier.** Remove the retired model review field from a copy of the project, keeping the evidence nodes. Unknown fields stop the audit (exit 2). Give sources directly to the current assistant. There is no reply file. A statement offered as its own evidence or a previous draft presented as a source triggers `EVIDENCE_SELF_SUPPORT`. Different hashes are not proof of independence.

**ย้ายงานเดิม** ทำสำเนาไฟล์โครงการแล้วนำช่องคำตัดสินจากโมเดลออก คงรายการหลักฐานและความเชื่อมโยงไว้ ให้ AI อ่านเนื้อหาในแชตได้เลย ไม่ต้องส่งไฟล์คำตอบกลับไปให้สคริปต์

## Start small / เริ่มใช้งาน

```bash
python -B scripts/publication_audit.py --demo
python -B scripts/publication_audit.py --demo --report-dir review-demo
python -B scripts/publication_audit.py examples/v3/paper.md --before examples/v3/before.md --json
python -B scripts/publication_audit.py examples/v3/project.json --fail-on-findings
python -B scripts/publication_audit.py benchmark regression
```

Open `review-demo/index.html` offline. Filter by severity, review lens and words. Choose ไทย for the Thai controls. The demo deliberately includes **3/4 reported as 80%**, inconsistent timing, a line that omits an important version issue, conflicting review requests and a caption saying **30** rather than **3**. The literature and policy checks use separate synthetic exhibits. A blocked demo is expected. The last audit command exits 1 by design.

เปิด `index.html` ในเครื่อง เลือกภาษาและกรองประเด็นได้ ผลจำลองต้องติดสถานะ `blocked` เช่น 3 จาก 4 คือ 75% ไม่ใช่ 80% ดูตัวเลขต้นทางใน `report.json` และข้อเสนอรายจุดใน `review.md` ห้ามนำไฟล์ตัวอย่างไปอ้างเป็นผลการวิจัย

- `0` produced a report, **not** clearance; `1` findings with `--fail-on-findings`; `2` invalid input, incomplete parsing or failed execution. Check both exit status and findings. `blocked` means a critical or major issue. `needs_review` includes review cues, minor flags or suggestions. `no_flags_in_checked_scope` is never approval.
- No writes in audit mode unless `--report-dir NEW_DIRECTORY` is requested. Its parent must exist. It can contain excerpts, derived data, SVGs, a response draft, a compression candidate and diffs. Keep the whole dossier private. Do not commit it or use the generated text as a verified source.
- A single document triggers text, consistency, outline, named-version and review checks. Before/after comparison requires `--before` with a designated file inside the current document's directory. For multiple documents, give the JSON project instead. `--json` includes findings, skipped modules, exact input hashes and module-specific limits.
- No network by default. `--lookup-dois` is separate affirmative permission to query Crossref for public DOIs explicitly listed in a literature register. Never use confidential IDs. It is disabled for `--demo`. A metadata match cannot verify a scientific assertion.

## Define the project / ระบุโครงการ

Minimal JSON below. See [complete example](../examples/v3/project.json). Each optional check accepts an object or the path of a JSON object. All paths are relative to the **project JSON directory**, even within a section file. Do not use absolute paths, parent traversal or external symlinks. IDs use ASCII letters and digits, optionally dots, underscores or hyphens. Use pseudonyms, not researcher emails or names.

```json
{
  "schema_version": 1,
  "scope": {"project": "sorting", "author": "demo", "language": "en"},
  "documents": [
    {"id": "paper", "role": "manuscript", "path": "paper.md", "before": "before.md"},
    {"id": "poster", "role": "poster", "path": "poster.txt"}
  ],
  "locked_terms": ["routing check"],
  "quant": "quant.json",
  "consistency": {"metrics": [
    {"id": "success", "aliases": ["success rate", "อัตราความสำเร็จ"],
     "where": ["batch A", "ชุด A"], "unit": "%", "check": "success",
     "required_in": ["paper", "poster"]}
  ]}
}
```

Each document has its own `id`, descriptive `role` and `path`. Add a cover letter, supplement, slides, response letter or alternate language only if designated. The first document supplies the default outline. `locked_terms` protects the named phrases during revision comparisons and candidate compression. Optional `scope` is mandatory for approved profiles or preferences. `learning` is off by default.

ใช้เอกสารแรกเป็นหลัก อาจเพิ่มโปสเตอร์ สไลด์ ภาคผนวก จดหมายตอบ หรือฉบับแปลด้วยรหัสที่ต่างกัน กำหนด `before` เมื่อมีฉบับเดิมที่ยืนยันแล้ว ชื่อไฟล์ในทุกโมดูลอ้างจากโฟลเดอร์ไฟล์โครงการเสมอ ไม่ต้องใส่โมดูลที่ไม่มีหลักฐาน

### Input limits / ขอบเขตไฟล์

- UTF-8 Markdown, text, TeX, RST, CSV, TSV, BibTeX. Text extraction is not typesetting or a table parser. Use `quant` for CSV computation.
- DOCX main-body paragraph runs, not deleted runs, plus the existing structural checker. PPTX slide and note XML part names, **not** inferred slide order. The reader limits selected Office XML to 24 MiB expanded per file, 400,000 elements and 512 levels per part, without DTDs. Text boxes, equations, generated fields, layouts and reading order require manual verification.
- PDF needs optional [pypdf](https://pypdf.readthedocs.io/en/stable/user/extract-text.html) in the selected interpreter. Provide a verified text export instead for encrypted, scanned, partially readable or over-300-page files. No OCR. Use only trusted documents; parsing compressed streams can consume substantial memory. Never reconstruct a formatted manuscript from extracted text.
- One project: at most 60 documents, 1,000 files, 32 MiB per file, 128 MiB total input, 8 MiB per JSON, 64 levels, 1 million characters per document. Shorter limits apply to individual analyses. Split very long exports into declared parts. Report an incomplete check, not a clean result, when extraction fails.

## 24 executable capabilities / เครื่องมือ 24 ด้าน

| # | Task / งาน | Entry point and returned evidence |
|---|---|---|
| 1 | Meaning / ตรวจความหมาย | `documents[].before` → clause transitions, counted units, uncertainty, direction, groups, citation placement |
| 2 | Numbers / คำนวณซ้ำ | [quant](v3-quant.md) → CSV and inline estimates, denominators, rounding, confidence intervals |
| 3 | Evidence / เส้นทางหลักฐาน | `evidence.nodes` → source hashes, ancestors and `lineage.dot`; [host model review](v3-model-review.md) → read-only claim checks |
| 4 | Contradictions / ข้อขัดแย้ง | `consistency.metrics` → matched assertions, converted units and conflicts |
| 5 | Review / มุมมองผู้ประเมิน | `review` → ten rule-based lenses, challenges, links to actual flags |
| 6 | Priority / ลำดับแก้ | `risk` → blocking IDs and count by severity, no invented rejection probability |
| 7 | Contribution / ความใหม่ | [literature.contribution](v3-literature.md) → closest supplied comparisons and differences |
| 8 | Reviewer replies / ตอบผู้ประเมิน | `rebuttal` → split requests, clusters, contradictions, plan, response and diff |
| 9 | Argument / ลำดับเรื่อง | [story](v3-story.md) → reverse outline, missing answers and bridges |
| 10 | Terms / นิยามศัพท์ | [story.glossary](v3-story.md) → acronym and definition inventory |
| 11 | Voice / สำนวนผู้เขียน | [voice.voice](v3-voice.md) → scoped, approved sample distributions |
| 12 | Length / ย่อบทความ | [voice.compression](v3-voice.md) → ranked cuts, budget, optional separate candidate and diff |
| 13 | Chart system / ธีมรูป | [visual.theme](v3-visual.md) → consistent series, markers, size and SVGs |
| 14 | Visual inspection / ตรวจภาพ | [visual.inspect](v3-visual.md) → supported SVG and PNG diagnostics |
| 15 | Chart choice / เลือกชนิดกราฟ | [visual.charts](v3-visual.md) → data-aware recommendation and reasons |
| 16 | Plot fidelity / เทียบกราฟกับข้อมูล | [visual.charts](v3-visual.md) → CSV/export and caption checks |
| 17 | Equations / ตรวจสมการ | [quant.equations](v3-quant.md) → dimensional, variable, implementation and test-vector checks |
| 18 | Citations / ตรวจอ้างอิง | [literature](v3-literature.md) → locators, references, evidence and optional public metadata |
| 19 | Venue / เกณฑ์แหล่งตีพิมพ์ | [literature.venue](v3-literature.md) → tests against a supplied policy snapshot |
| 20 | Deliverables / เทียบข้ามไฟล์ | `documents` + metric aliases → document roles, locations, values and discrepancies |
| 21 | Pipeline / ตรวจรวม | `--report-dir` → private HTML, Markdown, structured JSON and selected artifacts |
| 22 | Change impact / ผลของการเปลี่ยน | `evidence.previous` → changed dependencies and affected claims |
| 23 | Learning / ข้อตกลงรายโครงการ | `rules` → propose, approve, update, rerun and forget local rules |
| 24 | Comparison / ทดสอบเปรียบเทียบ | [benchmark](v3-benchmark.md) → blind packets, key checks and paired scores |

## Interpret changes / ทบทวนความเปลี่ยนแปลง

**Consistency.** Exact repeated scalar labels such as “Delay was 24 ms” are candidates for automatic matching. Add `metrics` to link translations or known synonyms. One `aliases` phrase plus any supplied `where` alternative must appear in the same clause. Keep one population and time window per metric. `documents` restricts the search; `required_in` flags missing mentions. Use either `expected` or `check` (the recomputed scalar rounded in `quant`, not the stated claim). `tolerance` is absolute in the selected unit. Use `auto: false` to compare only declared labels. A match is lexical, not semantic equivalence.

**Evidence.** Nodes use `id`, `kind` and optional `depends_on` parent IDs. Bind a `path` or a `document`, one-based `line` and optional exact `contains`. Optional `sha256` pins file bytes or the UTF-8 line without newline. Supply `method` on derived nodes. Sources are raw, observation, record, proof, protocol or literature. Other kinds are code, derived, figure, table, equation, claim, discussion, abstract, conclusion, slide, supplement and response. No supplied code executes. Edges are declared; a path cannot prove the computation ran.

After author review, keep `snapshot.json` from the prior dossier inside the project. Set `evidence.previous` to its relative path, then rerun to another directory. Byte, line, method, node or link changes propagate along old and new dependencies. `changed` is an optional list of additional IDs for manual invalidation. Never overwrite the baseline to silence a discrepancy.

ตั้งชื่อข้ออ้างหนึ่งรหัสต่อกลุ่มและช่วงเวลา ใช้คำเรียกทั้งสองภาษาได้ บันทึกแหล่งข้อมูลจริงกับบรรทัดและวิธีคำนวณ เมื่อต้นทางเปลี่ยน ให้นำ `snapshot.json` ที่ตรวจแล้วมาเทียบผ่าน `previous` ตัวอย่างเปลี่ยนค่าเฉลี่ยเป็นมัธยฐานต้องตรวจตาราง กราฟ และบทสรุปที่พึ่งค่านั้นอีกครั้ง

**Events and versions.** The automatic pass compares named version cues. Add `incidents.events` for substantive assessment. Each entry has `id`, `summary`, `kind` (version, procedure, interruption, instrument, exclusion, data_loss, withdrawal, editorial or other), optional `effect` and `response`. For version events add `tool` and distinct `versions` strings. Record each `assessment` aspect (protocol, sample, measurement, analysis, reproduction) as `none`, `unknown` or `material`.

- Only reviewed non-impact with matching `evidence` lines (path, line, contains) and complete assessment can route to `internal_note`. The log must cover the named versions.
- Unresolved impact needs a check, not a silent deletion. Exclusions, data loss, withdrawals and material changes need an accurate report. Link `reported` to document, line and exact excerpt via `contains`. The module checks the anchor, not disclosure adequacy. Draft wording stays private. Optional `language: "th"` supplies Thai prompts.
- No rough draft, checklist entry or hash proves that a claim is true. Resolve conflicts with the researcher.

เหตุขัดข้องทั่วไปที่ยืนยันแล้วว่าไม่กระทบงานให้เก็บในบันทึกภายใน หากกระทบตัวอย่าง การวัด วิธีวิเคราะห์ การทำซ้ำ หรือยังไม่ทราบผล ห้ามตัดทิ้งเพียงเพื่อให้บทความอ่านราบรื่น ยืนยันรุ่นที่ใช้แต่ละรอบและเขียนผลกระทบเท่าที่มีหลักฐาน

**Review.** Set `review.design` to observational, descriptive, experimental, theoretical, qualitative, review, mixed or unspecified. Use `anonymous: true` only where required. `terms_to_check` is a list of field-sensitive phrases. The ten lenses are code, not ten peer reviewers. Conditions can differ across papers, and the anonymity check is not a metadata scrubber.

**Rebuttal.** Supply `reviews` entries with `id` and `text` or UTF-8 `path`. Inspect `plan` after splitting lines, semicolons and separate questions. Link `decisions` by ID such as `A.1`. Allowed statuses are planned, clarify, declined (with reason) and changed. A changed response needs `document` with a before copy, `lines: [first, last]` inclusive and a new `contains` excerpt. Supply `reason` and optional proposed `response`. To group paraphrases set the same `topic` and a `request` of add, remove, explain or other. Check deletions manually. A located edit cannot prove reviewer satisfaction.

ตรวจรหัสข้อเสนอในแผนก่อนตอบ ระบุเหตุผลกรณีไม่แก้ พร้อมบรรทัดที่แก้จริงในกรณีรับข้อเสนอ ตรวจความเห็นที่ขัดกันกับผู้เขียนก่อนส่ง ร่างตอบเป็นเพียงไฟล์แยก ไม่ส่งให้บุคคลภายนอก

**Previous records.** Pass `figures` as the prior figure manifest or path. Pass `record` as an object with `path` to a full-paper record and optional `candidate` artifact. Word extraction calls the structural checker automatically; inspect the rendered result separately. [Legacy tools](../README.md) remain available.

## Private preferences / จำเฉพาะข้อตกลงที่อนุมัติ

Use a private working directory, not the plugin cache. Copy the [rule format](../examples/v3/rule.json) and supply `scope` plus `learning: true` in your project to rerun checks. Rules only flag passages. They cannot suppress warnings or edit research. A feedback JSON with `id`, short `before`, `after` and `reason` can propose one substitution without storing it.

```bash
python -B scripts/publication_audit.py rules propose project.json feedback.json
python -B scripts/publication_audit.py rules add project.json rule.json --approve
python -B scripts/publication_audit.py rules list project.json
python -B scripts/publication_audit.py rules update project.json rule.json --approve
python -B scripts/publication_audit.py rules forget project.json batch --approve
```

Only explicit mutations write `.research-humanizer/approved-rules.json` beside the project. Kinds: prefer (with replacement), avoid, require or preserve (compare literal counts to before). Keep it out of version control. Forgetting removes that rule from this store, not earlier backups. Do not treat a sample or an assistant draft as approval.

คำสั่ง `propose` ไม่บันทึกข้อมูล ต้องขออนุมัติเป็นรายข้อก่อนใช้ `--approve` ไฟล์เก็บกฎแยกตามงาน ผู้เขียน และภาษา ไม่เปลี่ยนค่าเริ่มต้นของโครงการอื่น ไม่ใช้กฎส่วนตัวเพื่อซ่อนข้อจำกัด

See [editing modes](v3-writing.md) and [remaining limits](../KNOWN_ISSUES.md).
