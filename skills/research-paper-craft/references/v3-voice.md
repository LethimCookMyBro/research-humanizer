# Voice comparison and writing budget / สำนวนและงบความยาว

Use `"voice": "voice.json"` or inline the [example section](../examples/v3/voice.json). Its `document` key selects a document ID already registered with the audit. Enable either or both nested checks:

- `voice`: compare the document with approved writing.
- `compression`: rank local cuts under a length budget. No sample is needed.

The [example paper](../examples/v3/paper.md) and [style sample](../examples/v3/voice-sample.txt) are synthetic. The example asks for a separate candidate. It removes one repeated sentence, not the conflicting rates, uncertainty or limitation. **Keep reports, diffs and sample paths private.** A candidate can still contain unresolved scientific errors.

ระบุ `voice` ในโครงการเป็นชื่อไฟล์หรือออบเจ็กต์ โดย `document` ต้องตรงกับ ID เอกสารที่กำหนดไว้ เลือกตรวจสำนวนหรือย่อความแยกกันได้ ตัวอย่างเป็นข้อมูลจำลอง จงใจให้ความขัดแย้งของตัวเลขยังอยู่หลังตัดประโยคซ้ำ การย่อไม่ใช่การรับรองงาน เก็บรายงาน พาธตัวอย่าง ร่างที่ย่อ และไฟล์ความต่างไว้ภายใน

## Approved comparison set / ตัวอย่างที่ได้รับอนุมัติ

Set `voice.scope` to exactly `{project, author, language}`. Use short project and author IDs, preferably pseudonyms, and `en` or `th`. Every sample needs its own identical `scope`, explicit `approved: true`, and `path` relative to the project. These entries **record** approval; they cannot establish who approved. Do not infer it from a draft, a previous model response or a compliment. Confirm the selected files with the author before listing them. [The optional author register](../assets/voice-profile.json) stays separate.

Only authorized UTF-8 `.txt`, `.md` and `.markdown` samples in the same scope are read. Pin exact approved file bytes with optional lowercase `sha256`. A changed pin, self-comparison or duplicate sample is excluded. Limit: 32 entries, 1 MiB per file, 4 MiB total. There is no stored profile or cross-project learning. The module returns descriptive aggregates, not sample text. The outer audit may include paths and file digests.

Set `voice.terms` to selected technical expressions. The two count arrays follow that order, using case-sensitive matching. The terms also block automatic cuts. Compare similar sections, not a whole methods chapter against one short abstract.

- `baseline` pools accepted examples. `document` uses the selected text. `delta` subtracts the baseline from the document.
- Sentence and paragraph summaries show counts, means, medians and ranges. Sentence boundaries are punctuation heuristics; Thai lines also delimit units. Thai lengths count non-space Unicode code points, **not** linguistic words. Dominant script is a rough mismatch check, not language detection.
- Rates count the percentage of sentences with a cue, not the number of occurrences. Passive patterns, hedging, transitions, first-person usage and informal wording are proxies. Rates can change simply because a section serves a different purpose. No author identification, imitation or style score follows from these numbers.

ใช้ตัวอย่างที่เจ้าของงานยืนยันแล้วเท่านั้น ระบุโครงการ ผู้เขียน และภาษาให้ตรงกันทุกไฟล์ ถ้าไม่อนุมัติหรือผิดขอบเขต ระบบจะข้ามโดยไม่อ่านตัวอย่างนั้น ใส่ค่า `sha256` เมื่อต้องการตรึงฉบับที่อนุมัติ ค่าที่เปลี่ยนไป การใช้ร่างปัจจุบันซ้ำ หรือข้อมูลซ้ำจะถูกตัดออกจากฐานเปรียบเทียบ

เปรียบเทียบส่วนที่มีหน้าที่ใกล้กัน เช่น วิธีการกับวิธีการ `delta` คือค่าของร่างปัจจุบันลบฐานตัวอย่าง อัตราเป็นสัดส่วนประโยคที่พบรูปคำ ไม่ใช่คะแนนคุณภาพหรือการระบุตัวผู้เขียน ค่าภาษาไทยนับจุดรหัสยูนิโคดที่ไม่ใช่ช่องว่าง ไม่ใช่จำนวนคำ รายการความถี่ศัพท์เรียงตาม `voice.terms`

## Shortening a draft / ย่อร่าง

1. Set `target_words` for English regex tokens, or `target_characters` for Thai non-space code points. The budget estimates the **whole selected text**, including headings and references. Venue counts may use different rules. `language` is optional. A mismatch with the dominant script suppresses the candidate.
2. A page budget requires `current_pages` from a real layout and `target_pages`. The provisional token allowance is the original count multiplied by the page ratio, rounded down. If both budgets exist the smaller allowance applies. Graphics, columns and breaks invalidate simple page predictions. Never shrink fonts, margins or spacing to force a fit.
3. Set `protected_terms` for local definitions and phrases that must stay. Conservative checks skip paragraphs with recognizable evidence, math, citations, limitations, quoted wording, incidents, disclosures or other risk markers. They are not exhaustive. Plain duplicate sentences rank first. The next options trim a narrow set of redundant preambles or shorten “In order to” to “To”. Selection stops at the target. Inspect `suggestions` for the rationale, rank, source line, selection and estimated savings.
4. Default: no revised text. To request review copies, explicitly set `emit_candidate: true` and use an output directory. The module offers `compressed.md` or `compressed.txt` plus `compression.diff` only for plain inputs with selected edits and no detected preservation conflicts. Hashes in the compression result cover extracted UTF-8 text, not original Office or PDF bytes. A patch is for review, **not** automatic application. Never reconstruct a formatted paper from a text export.
5. If the budget is missed, reconsider scope rather than suppressing negative findings or disclosures. Check the diff, compare claims against evidence and inspect the final rendered pages.

ภาษาอังกฤษใช้ `target_words` ภาษาไทยใช้ `target_characters` ถ้ากำหนดจำนวนหน้าให้ใช้ `current_pages` จากไฟล์จัดหน้าจริงร่วมกับ `target_pages` ค่าประมาณตามสัดส่วนไม่รับรองจำนวนหน้าหลังย่อ ใส่ศัพท์หรือวลีที่ต้องคงไว้ใน `protected_terms` ระบบแนะนำประโยคซ้ำก่อน แล้วจึงเสนอให้ลดคำนำที่ไม่จำเป็น

ค่าเริ่มต้นไม่สร้างร่างใหม่ หากเลือก `emit_candidate: true` และกำหนดโฟลเดอร์ส่งออก ระบบจะแยกร่างกับไฟล์แสดงความต่างเฉพาะข้อความธรรมดาหรือ Markdown หลังตรวจการเปลี่ยนความหมายเบื้องต้น ไม่แก้ไฟล์เดิม ไม่สร้างเอกสารจัดรูปแบบขึ้นใหม่ ตรวจหลักฐาน เงื่อนไข ผลที่ไม่เป็นไปตามคาด ข้อจำกัด และข้อมูลที่ต้องเปิดเผยอีกครั้งก่อนใช้ หากยังยาวเกินกำหนด ให้ทบทวนขอบเขตและตรวจหน้าจริง ไม่ลดขนาดอักษรหรือซ่อนปัญหาที่กระทบผล
