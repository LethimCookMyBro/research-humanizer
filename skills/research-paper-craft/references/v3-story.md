# Story and terminology · โครงเรื่องและคำศัพท์

**Count comparisons.** A lexical link locates an answer; it does not validate its direction.
With Results and Conclusion headings, the story audit checks recognized parallel counts
for the same action and population wording in two distinct conditions, even with different denominators.
“In A, 3 of 10 samples passed. In B, 2 of 4 samples passed.” supports “More samples passed in A than in B.”
but contradicts “A higher proportion of samples passed in A than in B.” Counts use numerators;
shares use exact cross-products. `STORY_PROPORTION_CONFLICT` marks a reversed share or false tie.
The record gives `basis` and both `denominators`; the older `denominator` is null for unequal groups.
For example, “After practice, 2 of 4 people finished. After rest, 2 of 4 people finished.”
conflicts with “More people finished after practice than after rest.”
`STORY_COUNT_CONFLICT` points to the conclusion and both results. Inspect
`modules.story.count_comparisons` in JSON: an empty list means no supported comparison,
not agreement. For unfamiliar nouns or rates per unit of exposure use [named comparisons](v3-quant.md).
Counts alone cannot establish significance. Check paraphrases and the intended population manually.

ตัวอย่าง: “หลังฝึก ผู้เข้าร่วมทำงานเสร็จ 2 จาก 4 คน หลังพัก ผู้เข้าร่วมทำงานเสร็จ 2 จาก 4 คน”
ขัดกับ “จำนวนผู้ทำงานเสร็จหลังฝึกมากกว่าจำนวนผู้ทำงานเสร็จหลังพัก” ระบบชี้ตำแหน่งโดยไม่แก้ข้อความ

Use `"story": "story.json"` or inline the [synthetic example](../examples/v3/story.json). The optional `document` selects a registered document ID, defaulting to the first. The source is read-only. Keep the reverse outline and glossary private.

- **Outline.** Each paragraph has a location, inferred role, topics, evidence signals and its link to the preceding passage. A missing lexical link calls for reading both sentences, not adding filler. With a registered `before` version, the check also finds removed links between unique, unchanged sentences, including cuts within paragraphs.
- **Promises.** Each entry needs a unique `id` plus `question` and `answer` lists. Optionally give `method` and `support` lists. Each list contains 1–16 literal alternatives for its section. The check looks in the introduction, methods, results and conclusion (discussion if no conclusion). Without explicit entries it compares opening questions with closing topics. A match is a locator, not proof. An honest inconclusive answer can be an anchor.
- **Glossary.** Give `term` and `kind` (`standard`, `adapted`, `coined`). Use `aliases` for approved alternatives and `avoid` for wording to review, including captions. For new meanings supply a literal `definition` anchor or use clear defining language. For adapted meanings also give literal `source` and `change` anchors in that paragraph. The default early window is five body paragraphs, adjustable via `early_paragraphs`, not a page count.
- **Abbreviations.** Set `acronym` on a term or list established forms in `known_acronyms`. Automatic candidates include explicit definitions and 2–10 character uppercase abbreviations with at least two letters. The checker looks for expansion, conflicting meanings and unused shorthand. It does not certify field conventions.

ตัวอย่าง [ต้นฉบับจำลอง](../examples/v3/paper.md) ถามทั้งความถูกต้องและระยะเวลา บทสรุปยังไม่ตอบเรื่องเวลา แต่การระบุว่ายังไม่ทราบผลของการมาถึงช้าเป็นคำตอบที่มีขอบเขต ตรวจประโยคซ้ำในวิธีวิจัยและคำย่อ RC ที่ประกาศแล้วไม่ใช้ก่อนปรับสำนวน

ใส่คำหรือวลีจริงที่ยอมรับได้ใน `question` และ `answer` ไม่ใช่คำสั่งให้สร้างคำตอบ ใช้ `aliases` สำหรับชื่อที่ใช้แทนกันได้ และ `avoid` สำหรับคำที่ต้องตรวจความหมาย อย่าแทนคำอัตโนมัติเมื่อหน่วยหรือความหมายต่างกัน

การตรวจใช้หัวข้อทั่วไปภาษาไทยและอังกฤษ การทับซ้อนของคำและส่วนของข้อความไทยเป็นเพียงเบาะแส การแบ่งย่อหน้าจาก PDF อาจคลาดเคลื่อน ตรวจจุดเชื่อม นิยาม และหลักฐานด้วยตนเอง เก็บข้อจำกัดและผลที่ไม่เป็นไปตามคาดไว้เสมอ
