# Numerical and equation audit / ตรวจตัวเลขและสมการ

For CSV `percent` with `equals`, one unambiguous `participant` or `participant_id` header
and complete filtered IDs and outcomes enable a second check. `participants_any_match`
counts distinct IDs with at least one matching row, not first attempts or all attempts.
Only aggregate counts and exact share agreement are returned. Equal shares avoid a
denominator warning even when IDs repeat; they do not establish that the study intended
this definition. Missing IDs, incomplete outcomes or ambiguous headers leave the warning
in place. The original row calculation is unchanged.

เกณฑ์ตรวจซ้ำคือมีอย่างน้อยหนึ่งแถวที่ตรงเงื่อนไขต่อรหัสคน หากงานใช้ครั้งแรกหรือทุกครั้ง ให้คำนวณตามเกณฑ์ของงานแยกต่างหาก

For `percent` based on matching rows, confirm whether each row represents a different person. `FACT_DENOMINATOR` asks for that check, not an automatic conversion. For example, three failures in four events can involve one of two participants. The checker compares adjacent forms such as `3 of 4 (75%)` and `75% (3 of 4)`. `PROSE_MAJORITY` asks whether a nearby majority claim refers to the same subset. Scalar checks retain `rounded_decimal` for exact comparisons; `rounded` remains the numeric display value.

จำนวนครั้งไม่ใช่จำนวนคน ตรวจหน่วยนับก่อนรายงานสัดส่วน การตรวจสมการรองรับนิพจน์สเกลาร์ที่ระบุเท่านั้น ตรวจดัชนี ชนิดของตัวแปร ข้อสมมติ และเหตุผลของการตัดพจน์กับผู้เชี่ยวชาญต่างหาก

Use the [synthetic section](../examples/v3/quant.json) as the value of `quant`, with its [CSV](../examples/v3/quant-data.csv) in the same project directory. The intentional mismatch is `checks.success`. Batch A contains 3 successes in 4 rows, or 75%, not 80%. The file is an audit input, not manuscript evidence.

ตัวอย่างนี้เป็นข้อมูลจำลอง ใส่ไฟล์ JSON ในส่วน `quant` โดยวาง CSV ไว้ใต้รากโปรเจกต์เดียวกัน ผลที่ตั้งใจให้ตรวจพบคือกลุ่ม A สำเร็จ 3 จาก 4 ครั้ง คิดเป็น 75% ไม่ใช่ 80% ตัวตรวจอ่านเฉพาะข้อมูลที่ระบุและไม่แก้ต้นฉบับ

## Checks / รายการคำนวณ

Each `checks` entry needs a unique `id` and an `op`. Supply `reported` to compare or omit it to compute only. Use quoted decimal strings when digits must survive JSON float parsing. `decimals` (0–15) rounds the calculation half away from zero **before** comparing with the claim. `abs_tol` defaults to zero in report units. `computed`, `unrounded_decimal` and `rounded` distinguish the numeric result, working digits and display value. Working digits do not imply measurement precision.

แต่ละรายการใช้ `id` ไม่ซ้ำ ระบุสิ่งที่ตีพิมพ์ใน `reported` หากไม่ระบุจะคำนวณอย่างเดียว ไม่ถือว่าตรวจผ่าน ปัดผลตาม `decimals` ก่อนเปรียบเทียบด้วย `abs_tol` หน่วยเดียวกับค่าที่รายงาน เลือกวิธีและเกณฑ์จากแผนวิเคราะห์ ไม่ปรับเพื่อให้ผลผ่าน

| Operation | Input and interpretation / ข้อมูลและความหมาย |
| --- | --- |
| `count`, `distinct_count` | Nonmissing rows vs unique exact text IDs. จำนวนแถวต่างจากจำนวนรหัสไม่ซ้ำ |
| `sum`, `mean`, `median` | Total, arithmetic mean, median. ผลรวม ค่าเฉลี่ย มัธยฐาน |
| `sd`, `sd_population` | Standard deviation with divisor n−1 or n respectively. เลือกตัวอย่างหรือประชากรให้ถูกต้อง |
| `ci_normal` | Two-sided approximate interval for the mean. `reported: [lower, upper]`. At `confidence` (default 0.95), use mean ± z × sample SD / √n. ไม่ใช่ t interval ไม่ตรวจความเป็นอิสระหรือความเหมาะสมของแบบจำลอง |
| `percent_total` | Sum shares of a complete disjoint partition and compare with 100. ใช้เมื่อไม่มีหมวดซ้อนทับและครอบคลุมทั้งหมด |
| `ratio`, `percent` | `numerator / denominator`, or 100 times that fraction for a count percentage. ใช้จำนวนเต็มในกรณีร้อยละ หรือระบุ `equals` เพื่อให้ตัวตรวจนับแถวที่ตรงกับข้อความแล้วหารด้วยจำนวนแถวที่ใช้ |
| `change`, `pp_change`, `relative_change` | `after - before` in the original unit, percentage points (0–100 inputs), or `100 * (after - before) / before`. Do not use `change` with `%` or `pp`. จาก 60% เป็น 75% ให้ใช้ `pp_change` เมื่อรายงานว่าเพิ่ม 15 จุดร้อยละ หรือ `relative_change` เมื่อรายงานว่าเพิ่มขึ้นสัมพัทธ์ 25% ไม่หารด้วยฐานศูนย์ |

For row-based operations choose `values` or `csv` + `column`. Optional `where` matches all specified CSV cells as exact strings. Use a rectangular UTF-8 CSV with a unique header. Empty/blank cells and null block the calculation unless `missing: "omit"` was explicitly chosen. Inspect `n`, `missing_count` and any denominator. Maximum 128 checks, 100,000 rows per source, 8 MB per CSV. `unit` and `report_unit` are available for non-count, non-percentage aggregates and `change`. Supported units include `1 % pp count mm cm m km mg g kg us µs ms s min h Hz N J W Pa`. Combine with `*`, `/` and integer powers, e.g. `kg*m/s^2`.

ใช้ `values` หรือระบุไฟล์ `csv` กับชื่อคอลัมน์ `column` เลือกแถวด้วย `where` โดยทุกเงื่อนไขต้องตรงกัน ข้อมูลขาดจะหยุดเฉพาะรายการนั้น เว้นแต่กำหนด `missing: "omit"` ให้ตรวจจำนวนที่ตัดออกและตัวหารเสมอ การตรวจข้อความจับเฉพาะสัดส่วนที่ระบุชัด เช่น “8 จาก 20 คน คิดเป็น 60%” หรือ “8 of 20 (60%)” ไม่อนุมานตัวหารเอง

## Equations / สมการ

- `symbols` maps each identifier to its `definition` and `unit` (`"1"` for dimensionless). `equations` entries each need `id`, `number`, `lhs` (a symbol) and `rhs`. Put actual cited labels in `references`. The register reports use, missing definitions, duplicate numbers, unmatched references, unit conflicts and scale changes.
- Optional `implementation` accepts a transcribed scalar expression or `{"file":"model.py","function":"speed"}`. The latter reads UTF-8 source (≤64 KiB) without importing it. It extracts one top-level, undecorated function with required parameters and a single one-line return. The report records its line, parameters and file SHA-256. No globals, defaults, calls or assignments in the extracted expression.
- Both expressions use Latin or Greek identifiers, decimal literals, parentheses, `+ - * / **`. Exponents are nonzero integers from −8 to 8. Maximum 384 characters and 128 syntax nodes. No indexing, general LaTeX, matrices or automatic rescaling. The checker compares scalar mathematics, not Python floating-point behavior, runtime dispatch or the deployed build.
- Optional `vectors` require `inputs` for every operand. Add `expected` (numeric or `"undefined"` for a zero divisor), `boundary: true` for edge cases and equation-level `abs_tol` (default 1e−12). Provide `domain` as a note, not code. Optional `proof_steps` contain `claim` and `reason`. Missing reasons are flagged, not validated.
- The separate `comparison` checks exact polynomial coefficients within degree, term and size limits. Other results are identical syntax or unsupported. Passing vectors do not prove an identity, verify real source code or validate a derivation.

ลงทะเบียนคำจำกัดความและหน่วยของตัวแปร ระบุเลขอ้างอิงที่ใช้จริงและถอดนิพจน์จากโค้ดที่ตรงกับการทดลอง หรือระบุไฟล์ Python กับชื่อฟังก์ชันที่คืนค่าสเกลาร์ในบรรทัดเดียว ระบบจะอ่านนิพจน์และบันทึกตำแหน่งพร้อมแฮชโดยไม่รันโค้ด กำหนดกรณีปกติและขอบเขตพร้อมผลคาดหมาย การแทนค่าช่วยพบตัวอย่างขัดแย้ง ไม่ใช่ข้อพิสูจน์ ตัวตรวจไม่ตีความเงื่อนไขใน `domain` และไม่ตัดสินความถูกต้องของเหตุผลในบทพิสูจน์
