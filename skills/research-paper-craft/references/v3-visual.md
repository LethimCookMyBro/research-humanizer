# Charts and visual inspection · กราฟและการตรวจภาพ

Use the `visual` section in a project. Point it to [visual.json](../examples/v3/visual.json) or supply its JSON object inline. The example is synthetic. The routing counts are [3, 1, 0, 1](../examples/v3/visual-batches.csv). The caption deliberately reports 30 instead of 3. Expect `VISUAL_CAPTION_VALUE`, not a silent rewrite. A new chart shows the source values, **not** the caption's claim. The [flow diagram](../examples/v3/visual-flow.svg) illustrates a file transformation, not an observation.

ใช้ `"visual": "visual.json"` ในไฟล์โครงการ หรือใส่ object โดยตรง ตัวอย่างจำลองตั้งใจเขียนค่าสูงสุดในคำบรรยายผิดเป็น 30 ทั้งที่ CSV มีค่าสูงสุด 3 ระบบเตือนและวาดจาก CSV โดยไม่แก้ต้นฉบับ แผนภาพเป็นตัวอย่างขั้นตอน ไม่ใช่หลักฐานจากสถานที่ทดลอง

## Supply only the inputs needed · ระบุเฉพาะข้อมูลที่ต้องการตรวจ

| Field | Contract |
| --- | --- |
| `charts` or `inspect` | Provide at least one record. Up to 32 per list. Unique ASCII `id` across both lists. All paths are relative to the designated project root. |
| `theme` | Defaults: `width_mm` 172, `height_mm` 94, `font` Arial, `font_size` 9 pt, `stroke_pt` 1.2, `dpi` 300. The SVG is vector. `target_px` is a raster export target, not a claim about embedded pixels. |
| `theme.series` | Optional map of up to six shared series names to `color` (#RRGGBB) and `marker` (circle, square, diamond, triangle, down, hexagon). Automatic assignment uses sorted names over the whole run. Pin the map for stability when adding categories. Verify the installed font, grayscale and accessibility at final size. |
| Chart | `id`, `csv`, `x`, `y`, `x_unit`, `y_unit`. Name the `group` column for multiple series. Without it, the y column name is the series. Optional `unit_column` verifies each y unit exactly. Use `category` for unordered categories. |
| `order` | `auto` infers ISO dates, numeric x, or categories. Choose `time` for numeric time or YYYY-MM-DD, `numeric` for a measured x, `category` for numeric IDs. No missing observations are inferred. |
| `goal` | `auto`, `trend`, `association`, `comparison`, `distribution` or `exact`. Exact lookup recommends a table instead of adding a redundant graph. |
| `kind` | `auto`, `line`, `scatter`, `bar` or `dot`. Numeric and time lines preserve x distances. Categories use separate slots. Bars include zero. Dots retain observations. Repeated x within a series blocks lines and bars. No interpolation across unmatched intermediate series points. |
| `caption` | Optional. Recognizes standalone global extrema, e.g. “The maximum was 3 items.” or “ค่าสูงสุดเท่ากับ 3 items”. Exact decimal and unit comparison. Check subgroup, rounding, denominator, statistical and other claims manually. |
| `plotted_csv` | Optional independent plot export with the same named columns. Compares the multiset of x labels, values and groups, including duplicates. Row order need not match. |
| `svg` | Optional saved `chart-<id>.svg` from this renderer. Recomputes it and checks element order, geometry, text and attributes, including the series and source record of each mark. A re-export or cosmetic change may also trigger a difference. Other formats remain unverified. |
| Inspection | `id` and `path` (.svg or .png). Optionally pass intended `width_mm` (default theme width), `height_mm` and expected `arrows` count. A height enables the aspect-ratio check. |

กรอกชื่อคอลัมน์ `x`, `y` และหน่วยให้ตรงต้นฉบับ ระบุ `group` เมื่อมีหลายชุดข้อมูล ใช้ `order: category` สำหรับรหัสที่เป็นตัวเลข ไม่ควรลากเส้นเชื่อมรหัสเสมือนเวลา กราฟแท่งเริ่มที่ศูนย์ ส่วนจุดแสดงค่าจริงทุกครั้งที่สังเกต การซ้อนจุดต้องตรวจด้วยตา

หากมีไฟล์ข้อมูลที่ส่งให้โปรแกรมกราฟจริง ให้ระบุ `plotted_csv` เพื่อเทียบกลุ่ม ค่า และจำนวนซ้ำกับต้นทาง โดยไม่ขึ้นกับลำดับแถว หากเก็บ SVG จากระบบนี้ ให้ระบุ `svg` ในรอบถัดไปเพื่อตรวจตำแหน่ง เครื่องหมาย แกน ป้าย และสีที่เปลี่ยน ไม่ได้อ่านตัวเลขจากภาพถ่ายหรือเดาตัวเลขจากกราฟภายนอก

## Boundaries · ขอบเขต

- Use a UTF-8 comma-separated, plot-ready export with unique headers. No missing or padded required cells. No filtering, unit conversion, aggregation or imputation. Limits: 4 MiB and 2,000 rows per CSV, 10,000 source rows total. Decimal y values up to 20 significant digits and adjusted exponents −100 to 100. Confirm the approved aggregation, uncertainty and exclusions separately.
- Static SVG only, ≤4 MiB. No scripts, stylesheets, DTDs, external resources or linked images. The inspector estimates text overlap and checks viewport bounds for simple labels, rectangles, circles, ellipses, lines, polylines and polygons. Paths and transforms require a renderer and produce a partial inspection. Contrast assumes solid colors on white. Resolved marker-start/end references count as endpoints, not proof of arrow direction. Check fonts, strokes and page layout in the final rendering.
- PNG checks estimate effective dpi at print size. Noninterlaced, single-image, 8-bit PNGs up to 8 MP without a color key also get a sampled grayscale range and edge ratio (absolute second differences divided by first differences, both axes). A range below 50/255 or ratio below 0.25 prompts review. Smooth data can be intentional. These are heuristics, not venue rules or evidence of editing.
- Keep permission, source revision, generation details and final-size review in the [figure register](../assets/figure-manifest.json). Never substitute synthetic or enhanced imagery for observed evidence.

ตรวจความคมชัดและสัดส่วนตามขนาดพิมพ์จริง ไม่ใช่ค่าที่ตั้งไว้ในโปรแกรม เกณฑ์นี้ช่วยชี้จุดให้ตรวจซ้ำ ไม่ได้ตัดสินคุณภาพงานหรือยืนยันสิทธิ์ภาพ ต้องเทียบกับต้นฉบับที่ได้รับอนุญาต ตรวจตัวอักษร ลูกศร และการจัดหน้าในไฟล์ส่งจริงเสมอ
