# Literature, contribution and venue checks / อ้างอิง จุดต่าง และข้อกำหนด

Use `"literature": "literature.json"` in the publication audit project or inline the same object. Paths are relative to the project root. [Synthetic example](../examples/v3/literature.json) intentionally reports **50%** against **5%**, claims priority and lacks a funding statement. Its DOI, venue, work and results are invented test inputs, never sources to cite.

ใส่ `literature` ในไฟล์โครงการเป็นชื่อไฟล์ JSON หรือออบเจ็กต์ ระบุพาธจากโฟลเดอร์โครงการ ตัวอย่างจำลองตั้งใจให้ตัวเลขผิด อ้างว่าเป็นงานแรก และขาดข้อมูลทุน ห้ามใช้อ้างอิงจริง ใช้ข้อความ UTF-8 ที่ส่งออกจากฉบับที่เลือกเท่านั้น ไม่ส่งต้นฉบับไปค้นหา

## Citation use / การใช้อ้างอิง

- `manuscript` and source `path` are text exports (≤4 MiB each). Lines are one-based, inclusive, and count blank lines. A marker and its `claim` must occur on the same body line. `lines: [3,4]` refers to the **source**, not the manuscript. Keep each evidence window within 100 lines. Supply a source `locator` such as a printed page or table, and the exact `quote`. Whitespace is folded for the excerpt. The printed locator is recorded by the researcher, not independently mapped to a PDF.
- Each source has `id`, `title`, integer `year` and `access`: `full_text`, `abstract_only`, `metadata_only` or `unavailable`. A `first_author` is a family or organization name. Sources alone run the register checks. For a claim, provide a locally accessible `path`; metadata cannot substitute for a passage. Abstract evidence needs review.
- Recognized markers include `[1, 3–4]`, `[@key; @key2]` and basic `\cite{key}`. For author-year style, supply the source's `first_author` and `year` and a literal citation `marker` containing both, e.g. `(Chen, 2024)`. Keep this marker outside the quoted `claim` on the same line.
- A reference heading such as `References` or `เอกสารอ้างอิง` starts the final bibliography. Use entries beginning `[1]`, `[@key]` or `\bibitem{key}`. Without parsed entries only the register and body can be compared. Bracketed numbers may be false positives. Recheck multiple claims or markers sharing a line.
- Read `citations[].status` as **textual evidence only**. A number, direction, negation or change from association to causation can trigger a conflict. Paraphrases, context, unit conversions and all scientific interpretations need human review. A literal match does not establish truth, permission to quote, or support.

ใส่เลขบรรทัดเริ่มที่ 1 นับบรรทัดว่างด้วย `line` อยู่ในต้นฉบับ ส่วน `lines` เป็นช่วงในไฟล์หลักฐาน ระบุหน้าหรือตารางใน `locator` และคัดช่วงสั้นตรงต้นฉบับใน `quote` ใช้ `marker` ระบุข้อความอ้างอิงแบบผู้แต่งและปี เครื่องมือตรวจความตรงกันของข้อความ ไม่ได้ยืนยันว่าตีความถูก ต้องเปิดฉบับจริงตรวจบริบทด้วย โดยเฉพาะเมื่อมีหลายข้ออ้างในบรรทัดเดียว

### Optional registry check / ตรวจทะเบียนเมื่ออนุญาต

Default: offline. `crossref` points to a saved [Crossref work response](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) for the supplied `doi`. Compare title, publication year (including online and print years), first author if supplied and notice direction. [Updates targeting a work](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/) differ from updates **issued by** a notice. `matched` refers to compared metadata only. Check notices and source editions manually, even after a match.

Only use `--lookup-dois` after reviewing the register and obtaining permission. It sends the canonical **DOIs** to `https://api.crossref.org/works/{doi}` over HTTPS. A DOI list can itself reveal research interests. No manuscript, quote, file, email or token is sent. No redirects. Up to 100 distinct IDs, one request at a time, spaced by at least 250 ms per [public limits](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/). An unavailable lookup is not a negative result. The batch stops on connection failure or HTTP errors other than 404. See `contacted_dois` (attempted) and each source's `online` status. Unsupported DOI characters or non-Crossref records require manual checking.

ค่าเริ่มต้นทำงานออฟไลน์ ใช้ไฟล์คำตอบ Crossref ใน `crossref` เพื่อตรวจข้อมูลบรรณานุกรมกับประกาศแก้ไขหรือถอนงาน หากอนุญาตให้ใช้ `--lookup-dois` จะส่งเฉพาะ DOI ไปที่ Crossref รายการ DOI อาจบอกหัวข้อที่กำลังศึกษาได้ ดูรายการที่พยายามตรวจใน `contacted_dois` การค้นหาไม่สำเร็จไม่แปลว่างานไม่มีอยู่จริง

## Contribution / จุดต่าง

`contribution.claim` is an exact sentence in the body. `features` names comparison axes and supplies literal values found in **that sentence**. Give each comparator a corresponding source, locator, designated source lines and feature values in those lines. Use null or omit an unreported comparator value. The matrix compares text (case-insensitive), not conceptual equivalence. Do not use case-sensitive unit symbols as comparison features. `closest` includes all ties with the largest positive number of shared features. Inspect the `same`, `different` and `unknown` lists, especially coverage differences. This is not a literature search or proof of priority.

ระบุจุดต่างที่ตรวจสอบได้ในประโยคเดียวและใช้ชื่อแกนเปรียบเทียบเดียวกันทุกงาน ข้อมูลที่ไม่รายงานไม่ใช่หลักฐานว่างานอื่นไม่ได้ทำ เครื่องมือจัดกลุ่มงานใกล้เคียงจากจำนวนแกนที่มีข้อความตรงกันเท่านั้น ต้องอ่านที่มาและตรวจความหมายอีกครั้ง

## Venue / เวทีเผยแพร่

Use the official `url`, the actual `checked_on` date (YYYY-MM-DD), a literal track or heading `locator`, and the local text `snapshot`. These are researcher-supplied records; the tool does not fetch, authenticate or date the instructions. Each rule needs a policy `line` and `value` on that line. The audit does not apply a rule whose value cannot be located. A matching phrase cannot establish exceptions, negations or the rule's scope. Check `rules_applied` and `not_applied`.

| Rule | Value and comparison |
| --- | --- |
| `max_pages`, `max_words` | Positive integer with page or word unit at the policy line. Provide `submission.pages` from the final layout. Use `submission.words` for official counts, especially Thai. Otherwise the count uses whitespace before the references heading, not a word processor. |
| `formats`, `topics` | Lists of accepted labels. Supply `submission.format` and `submission.topics`. Topic overlap must also occur in the body. No fit or acceptance score. |
| `anonymous` | Boolean. For blind review supply `submission.identity_markers`, e.g. author and affiliation strings. Email and ORCID patterns are also flagged. Inspect hidden metadata, images and supplementary files separately. |
| `required_sections`, `disclosures` | Lists of headings or disclosure labels as printed in the instructions. A disclosure needs text after its heading or colon. Check content, exemptions and any required submission form manually. |

ใช้ข้อกำหนดทางการของปีและประเภทบทความที่ถูกต้อง เก็บวันที่ตรวจ ลิงก์ หัวข้อ และบรรทัดที่รองรับแต่ละกฎ ตรวจจำนวนหน้าจากไฟล์จัดหน้าจริงและใช้จำนวนคำตามวิธีของเวที โดยเฉพาะภาษาไทย ตรวจข้อมูลระบุตัวตนในไฟล์แนบและเมทาดาทาแยกต่างหาก หากต้องรายงานทุน ผลประโยชน์ทับซ้อน หรือการใช้เครื่องมือ ให้รายงานตามจริงและตรวจแบบฟอร์มด้วย
