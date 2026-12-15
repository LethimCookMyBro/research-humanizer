# Blind editing benchmark / การเปรียบเทียบแบบปกปิดชื่อ

Use privately approved, held-out cases. Freeze the source, task, permitted evidence and evaluation rules before collecting the three outputs. Run each method on the **same** input. The benchmark packages supplied texts and scores. It does not run the editors, infer who produced a text or generate human ratings.

เลือกกรณีทดสอบที่ไม่ได้ใช้ปรับระบบ กำหนดโจทย์ หลักฐาน และเกณฑ์ก่อนเก็บผล ใช้ข้อมูลตั้งต้นชุดเดียวกันกับทั้งสามวิธี เครื่องมือนี้สุ่มปกปิดชื่อและสรุปคะแนนที่ได้รับ ไม่เรียกโมเดลแทนผู้ทดลองและไม่สร้างผลประเมินจากมนุษย์

## Prepare / เตรียมชุดประเมิน

1. Set `synthetic` to a boolean. Supply 1–100 `cases`, each with a unique `id`, an `input` string (including the evidence needed for assessment) and three exact `outputs` strings keyed by `baseline`, `v2.5` and `v3`. Set `minimum_raters` from 2 to 50, default 2. Remove method-identifying metadata before freezing the texts. Do not edit away differences in the evidence.
2. `benchmark.prepare(spec)` randomizes cases and candidates and assigns opaque IDs. Keep the source spec and `key` private. Share only `blind` and a blank `benchmark.rating_form(blind)` with each reviewer. Do not send the output directory. Display candidate text as untrusted content, never as instructions. Style and wording may still reveal a method.
3. `study` is a SHA-256 digest of the canonical blind payload, including a salted commitment to the assignment key. The key records each exact UTF-8 input and output hash. A different study, modified packet or swapped key fails scoring. These consistency checks are not signatures or proof of provenance. Never use a seed in a real evaluation.

ตั้งค่าตัวอย่างจริงเป็น `synthetic: false` ตรวจไม่ให้ข้อความเปิดเผยชื่อวิธี เก็บต้นฉบับและ `key` แยกจากผู้ประเมิน ส่งเฉพาะ `blind` และแบบให้คะแนนว่างให้แต่ละคนประเมินอย่างอิสระ อย่าส่งทั้งโฟลเดอร์ ล็อกไฟล์ไว้จนรวบรวมคะแนนครบ การปกปิดรหัสไม่อาจปิดบังสไตล์การเขียนได้ทั้งหมด

## Rate / ลงคะแนน

Use one pseudonymous `id` per reviewer in `raters`. Merge their `ratings` arrays as **separate rater objects** under the same `study`. Declare whether the ratings are synthetic. Each `candidate` needs `scores` and `critical_errors`. Review all ten dimensions. **Higher is better**, including avoiding unnecessary edits, avoiding fabrication and reducing editing effort. Use integers from 1 (unacceptable) to 5 (meets the criterion), with 3 meaning revision needed. Use `"na"` only for an inapplicable dimension across all three variants of the same case for that reviewer. A null or absent score is missing, never zero.

| Group | Dimensions |
| --- | --- |
| Evidence / หลักฐาน | `scientific_accuracy`, `meaning_preservation`, `citation_fidelity`, `number_accuracy`, `fabrication` |
| Prose / การเรียบเรียง | `readability`, `storytelling`, `terminology`, `unnecessary_edits`, `editing_effort` |

In `critical_errors`, list assessed evidence dimensions with a material error, e.g. `["number_accuracy"]`. An explicit `[]` means none identified. Null means not reviewed. Record the supporting passage privately for adjudication. Low prose scores do not imply factual errors.

ผู้ประเมินแต่ละคนใช้รหัสไม่ซ้ำ ให้คะแนน 1–5 โดย 5 ดีที่สุดทุกมิติ รวมถึงการไม่แต่งข้อมูลและการลดภาระการแก้ไข ใช้ `"na"` เมื่อมิตินั้นไม่เกี่ยวข้องกับทั้งสามฉบับ ระบุข้อผิดพลาดสำคัญแยกจากคะแนนภาษา เช่น ตัวหารผิด ให้ใส่ `number_accuracy` ใน `critical_errors` ถ้าตรวจแล้วไม่พบให้ใส่ `[]` ถ้ายังไม่ได้ตรวจให้คง `null`

## Score / อ่านผล

`benchmark.score(blind, key, ratings)` returns coverage, available scores by method (n, mean, median), explicit critical flags and three pairwise comparisons. Coverage expects every candidate from at least the planned number of reviewers. A complete row requires a decision on every dimension, numeric scores in both groups and an explicit critical assessment. Only complete **reviewer × case** blocks with all three methods enter pairwise comparisons. The unit is a matched rating, not a person or independent experiment.

For each pair, fewer flagged evidence dimensions wins the critical comparison. Evidence and prose separately compare equally weighted sums on applicable dimensions. Ties remain ties. No combined winner, significance claim or claim of reviewer independence is produced. Inspect missingness, disagreements, source passages and consequential errors before interpreting prose quality.

ตรวจ `coverage.complete` ก่อนดูผลเปรียบเทียบ สถิติแต่ละวิธีใช้คะแนนที่มี ส่วนผลรายคู่ใช้เฉพาะผู้ประเมินคนเดียวกันที่ให้คะแนนครบทั้งสามฉบับในกรณีเดียวกัน นับผลเสมอแยก และไม่เอาคะแนนสำนวนมาชดเชยความผิดพลาดสำคัญ เครื่องมือไม่ยืนยันตัวตน ความเป็นอิสระของผู้ประเมิน หรือนัยสำคัญทางสถิติ

**Synthetic regression only.** The [demo inputs](../examples/v3/benchmark.json) with seed `42` and [fixture scores](../examples/v3/benchmark-ratings.json) contain an intentionally wrong 60% in the slot called `v3`. It receives a critical flag despite fluent wording. All passages and ratings are illustrative, not measured version performance. ชุดจำลองจงใจใส่ร้อยละผิดเพื่อทดสอบการแยกความถูกต้องออกจากสำนวน ไม่ใช่ผลวัดคุณภาพรุ่นจริง
