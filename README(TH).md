<div align="center">

# Research Humanizer

เทียบข้อสรุปกับข้อมูลต้นทาง แล้วปรับสำนวนบทความใน Claude Code หรือ Codex

[![Version](https://img.shields.io/badge/version-3.6.0-2563eb?style=flat-square)](CHANGELOG.md)
[![License](https://img.shields.io/badge/license-MIT-0f766e?style=flat-square)](LICENSE)
[![Languages](https://img.shields.io/badge/guides-English%20%2B%20Thai-475569?style=flat-square)](skills/research-paper-craft/SKILL.md)
[![Status](https://img.shields.io/badge/status-preview-b45309?style=flat-square)](docs/KNOWN_ISSUES.md)

<a href="README.md">English</a> · <a href="README%28TH%29.md">ภาษาไทย</a>

[ลองใช้](#quick-start) · [ติดตั้ง](#install) · [เริ่มใช้](#use) · [ขอบเขต](#scope) · [ผลการทดสอบ](#validation)

**[เว็บไซต์โครงการ](https://research-humanizer.vercel.app/th/)** · [Release v3.6.0](https://github.com/LethimCookMyBro/research-humanizer/releases/tag/v3.6.0)

</div>

**บทคัดย่อระบุ 80% แต่ไฟล์ CSV บันทึกผลสำเร็จ 3 จาก 4 ครั้ง หรือ 75%** รายงานในเครื่องชี้ให้เห็นว่าตัวเลขขัดกันตรงไหน

![รายงานตัวอย่างเทียบค่า 80% ในบทคัดย่อกับค่า 75% ที่คำนวณจากไฟล์ CSV](docs/images/review-demo.png)

<a id="quick-start"></a>
## ลองใช้ทันที

รันจากโฟลเดอร์หลักของโปรเจกต์ด้วย Python 3.10 ขึ้นไป ใช้ข้อมูลจำลองได้โดยไม่ต้องติดตั้งปลั๊กอินหรือเตรียมบทความ

```bash
cd skills/research-paper-craft
python -B scripts/publication_audit.py --demo --report-dir ../../review-demo
```

เปิด `review-demo/index.html` ในโฟลเดอร์หลักของโปรเจกต์ ตัวอย่างนี้ตั้งใจให้มีข้อผิดพลาด หากรันซ้ำให้เปลี่ยนชื่อโฟลเดอร์รายงาน

**v3.6.0 Preview** · [บันทึกรุ่น](docs/releases/v3.6.0.md) · [คู่มือตรวจบทความ](skills/research-paper-craft/references/v3-guide.md)

AI ในแชตจะ[อ่านข้ออ้างเทียบกับหลักฐาน](skills/research-paper-craft/references/v3-model-review.md) เอง วางข้อความหรือระบุไฟล์ได้เลย ไม่ต้องใช้โมเดลตัวที่สองหรือส่ง JSON ไปมา Python ช่วยเทียบตัวเลขและอ้างอิงในไฟล์ ส่วนเดโมออฟไลน์ด้านบนทดสอบเฉพาะสคริปต์ ไม่ได้ทดสอบ AI

ลองสั่งว่า “ตรวจทีละข้ออ้างเทียบหลักฐาน เช็กแบบวิจัย สถิติ และภาพจริง
หาคำอธิบายอื่นที่เป็นไปได้ แล้วบอกว่าคำขอผู้ประเมินข้อไหนยังแก้ไม่ครบ”
[ตัวอย่างตรวจงานจากมุมผู้อ่าน](evals/first-reader/README.md) · [ผลทดลองตรวจหลักฐาน](evals/host-review/README.md)

<a id="install"></a>
## ติดตั้ง

### Claude Code

พิมพ์ในช่องแชต Claude Code ทีละคำสั่ง

```text
/plugin marketplace add LethimCookMyBro/research-humanizer
/plugin install research-humanizer@research-humanizer
```

จากนั้นเรียก skill

```text
/research-humanizer:research-paper-craft ตรวจ draft.md โดยไม่แก้ไฟล์
```

### Codex CLI

รันใน terminal ไม่ใช่ช่องแชต

```bash
codex plugin marketplace add LethimCookMyBro/research-humanizer
codex plugin add research-humanizer@research-humanizer
```

เปิด session ใหม่และตรวจการติดตั้งด้วย `/plugins` เลือก `research-paper-craft` ด้วย `$` หรือสั่งให้ Codex ใช้ skill นี้ ชื่อ plugin คือ `research-humanizer` ส่วน skill คือ `research-paper-craft` ต้องมี host ที่รองรับ plugin และ Git ใช้ Python 3.10 ขึ้นไปเฉพาะเมื่อต้องรันตัวตรวจ ชุดนี้ไม่เพิ่ม hook หรือ MCP server

<details>
<summary><strong>อัปเดต ย้ายจากฉบับเดิม และติดตั้งแบบ skill เดี่ยว</strong></summary>

อัปเดต Claude Code จาก terminal

```bash
claude plugin marketplace update research-humanizer
claude plugin update research-humanizer@research-humanizer
claude plugin list
```

รีเฟรช marketplace ของ Codex

```bash
codex plugin marketplace upgrade research-humanizer
```

ตรวจเวอร์ชันที่ติดตั้งใน `/plugins` แล้วเปิด session ใหม่ การรีเฟรชรายการหรือ push GitHub ไม่ได้ยืนยันว่าสำเนาที่ติดตั้งเปลี่ยนแล้ว หากแอปยังแสดงเวอร์ชันเก่าให้ตรวจว่าแอปกับ CLI ใช้บัญชีและชุดการตั้งค่าเดียวกัน สำรองสิ่งที่แก้เองก่อนติดตั้งใหม่ ห้ามลบโฟลเดอร์การตั้งค่าทั้งชุด

ติดตั้งแบบ skill เดี่ยวได้โดยคัดลอกโฟลเดอร์ `skills/research-paper-craft` ทั้งชุดไปไว้ใน `~/.claude/skills/` หรือ `~/.agents/skills/` หรือโฟลเดอร์โปรเจกต์ที่ตรงกัน อย่าเปิดสำเนาเดี่ยวกับ plugin ซ้ำกัน เก็บคู่มือ สคริปต์ และข้อความสิทธิไว้ครบ

</details>

คำสั่งอ้างอิง [คู่มือ Claude plugin](https://code.claude.com/docs/en/discover-plugins) และ [คู่มือ Codex CLI](https://learn.chatgpt.com/docs/cli/reference) การติดตั้งผ่านโปรแกรมจริงยังไม่ได้ทดสอบในสภาพแวดล้อมพัฒนานี้

<a id="use"></a>
## เริ่มใช้

หลังติดตั้ง เปลี่ยน `draft.md` เป็นชื่อไฟล์ของคุณแล้วส่งคำสั่งนี้ในแชต

```text
ใช้ research-paper-craft ตรวจ draft.md โดยไม่แก้ไฟล์
ชี้ข้อสรุปที่ยังไม่มีหลักฐานรองรับพร้อมระบุตำแหน่ง
```

<details>
<summary><strong>คำสั่งฉบับเต็มสำหรับร่างบทความทั้งฉบับ</strong></summary>

```text
ใช้ research-paper-craft ในโหมด full-paper
ร่างทุกส่วนที่เกี่ยวข้องจากหลักฐานที่ให้
ค้นงานวิจัยต้นทาง ตรวจข้อกำหนดวารสารและนิยามตัวชี้วัด
ใช้เฉพาะบริบทที่ผู้เขียนอนุมัติ รักษาศัพท์ที่ตกลงกันไว้
เทียบข้อสรุปที่แก้กับแหล่งข้อมูล ทั้งขอบเขตและความไม่แน่นอน
ใช้ภาพหลักฐานต้นฉบับและข้อมูลที่ตรวจแล้วสำหรับกราฟ
ตรวจว่าองค์ประกอบและลูกศรในแผนภาพตรงกับวิธีวิจัย
ถามฉันเมื่อข้อมูลขาด อย่าสร้างสิ่งอื่นมาทดแทน
เก็บไฟล์ Word ต้นฉบับไว้และแก้บนสำเนา
ส่งบทความแยกจากรายงานตรวจสอบ
```

</details>

หากต้องการตรวจสำนวน ใช้ [โหมด review](skills/research-paper-craft/references/v3-writing.md) เพิ่ม `--genre proposal` เพื่อตรวจวัตถุประสงค์ ความเชื่อมโยง และความเป็นไปได้ของโครงการ

### ตัวอย่างการแก้ที่มีหน้าที่

*ตัวอย่างสำหรับสอน ไม่ใช่ผลทดสอบโมเดล* บันทึกต้นทางระบุเพียงว่าวิธีนี้รวมข้อมูลเซนเซอร์ ยังไม่มีผลประเมิน

| ร่าง | ฉบับที่มีหลักฐานรองรับ |
| --- | --- |
| ระบบอัจฉริยะนี้พลิกโฉมวงการด้วยสมรรถนะเหนือชั้นในการรวมข้อมูลเซนเซอร์ | วิธีนี้รวมข้อมูลเซนเซอร์ |

ข้ออ้างด้านประสิทธิภาพต้องถูกแจ้งว่ายังไม่มีหลักฐาน ไม่ถือว่าจริงเงียบ ๆ ประโยคที่ชัดอยู่แล้ว เช่น “ตัวบันทึกเก็บการกระทำและสถานะชิ้นงาน” คงไว้ได้

### ร่างบทความร่วมกับ ARS

ติดตั้ง ARS แยกใน Claude Code ต้นทางใช้ **CC BY-NC 4.0** ส่วน MIT ของเราไม่เปลี่ยนสิทธิ dependency นั้น แพ็กเกจนี้ไม่คัดลอกหรือติดตั้ง ARS ให้เอง

```text
/plugin marketplace add Imbad0202/academic-research-skills
/plugin install academic-research-skills
```

เมื่อโหลดทั้งสอง plugin แล้ว เรียกตัวประสานงานใน Claude Code

```text
/research-humanizer:research-full ร่างจากหลักฐานที่ให้ ถามเมื่อข้อมูลขาด
```

อีกวิธีคือโหลด `research-humanizer:research-paper-craft` ก่อน แล้วเรียก `ars-full`

```text
/academic-research-skills:ars-full ใช้ research-paper-craft ทุกขั้นตอน
```

ตัวประสานงานโหลด ARS ที่ติดตั้งจริง ไม่ใช่สำเนาที่เขียนเลียนแบบ เมื่อไม่มี ARS ต้องหยุดส่วน ARS ระบบนี้เชื่อมผ่านคำสั่ง ไม่ใช่ hook บังคับ และยังรักษาจุดยืนยันของผู้วิจัย ไม่ส่งบทความเองหรือแต่งการทดลองให้เสร็จจากหัวข้อเพียงอย่างเดียว

สำหรับ Codex ให้ติดตั้ง [ARS-Codex ของต้นทาง](https://github.com/Imbad0202/academic-research-skills-codex) แล้วเลือก `academic-research-suite` ที่ติดตั้งคู่กับ `research-paper-craft` ขอให้ใช้ ARS ทำ full-paper และใช้ข้อกำหนดของเราในคำขอเดียวกัน คำสั่งกับ hook ของ Claude ไม่ได้ย้ายมาใช้ตรง ๆ อ่าน [คู่มือใช้ร่วมกัน](skills/research-paper-craft/references/ars-integration.th.md) เพื่อดูรุ่นต้นทาง สิทธิ และข้อขัดแย้งที่ตรวจพบ

[ประวัติการเชื่อมต่อ ARS](CHANGELOG.md#230-2026-11-17 "รองรับการร่างบทความทั้งฉบับตั้งแต่ v2.3.0")

<details>
<summary><strong>กรณีไม่ใช้ ARS หรือขอแก้ต้นฉบับอย่างเดียว</strong></summary>

ใช้ `research-paper-craft` พร้อมระบุ `full-paper` เพื่อทำตามขั้นตอนแบบเดี่ยว ห้ามเรียกว่าได้รัน ARS เลือก `revise` เมื่อแก้ข้อความเดิม และ `audit` เมื่อต้องการรายงานแบบอ่านอย่างเดียว ถ้ามี Word ต้นฉบับยังต้องรักษา Word-first

</details>

<a id="scope"></a>
## ขอบเขต

| ส่วน | ข้อกำหนด |
| --- | --- |
| Humanizer | ใช้สำนวนที่มีหลักฐานตั้งแต่ร่างแรก แยกบริบทผู้เขียน และแก้เท่าที่จำเป็นเมื่อทบทวน |
| สาระวิจัย | เชื่อมแหล่ง เทียบก่อนหลัง รักษาคำปฏิเสธ ขอบเขต และข้อความที่อ้างอิงรองรับ |
| บทความทั้งฉบับ | ร่างทุกส่วนที่เกี่ยวข้องผ่าน ARS หรือแบบเดี่ยว เชื่อมคำถาม วรรณกรรม metric ผล และข้อจำกัด |
| สมการ | แก้ไขได้ มีนิยาม หน่วย และส่วนโค้ดที่ตรงกัน |
| กราฟ | ข้อมูลวาดทำซ้ำได้ หน่วยตัวอย่างถูก ความไม่แน่นอนคำนวณจริง และตรวจขนาดส่งออก |
| ภาพจริง | ต้นฉบับตรงงาน มีบริบทเก็บ สิทธิ และประวัติการปรับ |
| ภาพรวมและอินโฟกราฟิก | กล่องกับลูกศรมีที่มา ลำดับอ่านชัด ไม่แต่งส่วนประกอบตกแต่ง |
| Word และการส่ง | รักษาโครงสร้าง ตรวจหน้าจริงใน Word ทุกหน้า และตรวจข้อมูลระบุตัวตน |

อ่านคู่มือภาษาเดียวตามงาน การแก้ย่อหน้าเดียวไม่ต้องโหลดคู่มือทั้งหมด เริ่มที่ [SKILL.md](skills/research-paper-craft/SKILL.md), [สำนวน](skills/research-paper-craft/references/writing.th.md), [ภาพ](skills/research-paper-craft/references/visuals.th.md) หรือ [รูปแบบ Word](skills/research-paper-craft/references/word-layout.th.md) แบบบันทึกเลือกใช้อยู่ใน [assets](skills/research-paper-craft/assets)

<a id="validation"></a>
## การทดสอบและข้อจำกัด

ดูคำสั่ง ผลทดสอบ และขอบเขตการตรวจใน [VERIFICATION.md](docs/VERIFICATION.md) [ชุดประเมิน](evals/README.md) ใช้ข้อมูลจำลอง ผลเหล่านี้ยังไม่ยืนยันคุณภาพการเขียน การเชื่อมต่อกับ ARS จริง การแก้เอกสารใน Word หรือการติดตั้งในเครื่องของคุณ

| เครื่องมือ | สิ่งที่ยังไม่รับรอง |
| --- | --- |
| ตัวตรวจบันทึก full-paper | แหล่งถูกอ่านจริงหรือไม่ งานถูกต้องหรือพร้อมส่งหรือไม่ |
| ตัวตรวจข้อความ | ความจริงทางวิจัย ไวยากรณ์ทุกแบบ หรือผู้เขียนเป็น AI หรือไม่ |
| ตัวเทียบฉบับแก้ | ความหมายเทียบเท่าหรือการวางอ้างอิงถูกข้อ |
| ตัวตรวจทะเบียนภาพ | ภาพจริงหรือไม่ สิทธิ สถิติที่คำนวณซ้ำ หรือความสวยที่จัดแล้ว |
| ตัวตรวจ DOCX | จำนวนหน้า Word จริงหรือรูปแบบที่มองเห็น |

ตรวจในเครื่องเป็นค่าเริ่มต้นและไม่เขียนทับต้นทาง เปิด `--lookup-dois` เฉพาะเมื่อต้องการส่งรหัส DOI สาธารณะไปยัง Crossref [วิธีใช้และรูปแบบข้อมูล](docs/QUALITY.md) การไม่พบปัญหาไม่ใช่การอนุมัติส่งบทความ ปฏิบัติตามนโยบายเปิดเผย AI ของแหล่งตีพิมพ์ ไม่รับประกันการหลบ detector การรับตีพิมพ์ หรือจำนวนดาว

## ร่วมพัฒนา

[แนวทางร่วมพัฒนา](CONTRIBUTING.md) · [ข้อจำกัด](docs/KNOWN_ISSUES.md) · [ประวัติรุ่น](CHANGELOG.md) · [การเผยแพร่](docs/PUBLISHING.md)

ส่งกรณีผิดพลาดที่ทำซ้ำได้ ตัวอย่างสองภาษาที่มีแหล่ง และผลทดสอบ host หรือโมเดลที่รันจริง ห้ามส่งต้นฉบับส่วนตัว ข้อมูลผู้เข้าร่วม หรือรหัสลับโดยไม่ได้รับอนุญาต

## สิทธิและเครดิต

ใช้ [MIT](LICENSE) เก็บ Humanizer ต้นฉบับของ [Siqi Chen](https://github.com/blader/humanizer) พร้อม [ข้อความสิทธิ](licenses/humanizer-MIT.txt) และ [ที่มา](THIRD_PARTY_NOTICES.md) โปรเจกต์นี้เป็นงานอิสระ ไม่ได้อ้างการรับรองจากผู้ให้บริการ Claude Code หรือ Codex


ARS ต้องติดตั้งแยกและใช้ CC BY-NC 4.0 ส่วน Humanizer ของ Aboudjem ใช้เป็นแนวคิดสำหรับกฎวิจัยเฉพาะ ไม่ได้บรรจุ detector หรือรันการเขียนใหม่แบบไม่จำกัด เก็บ [ข้อความ MIT](skills/research-paper-craft/licenses/aboudjem-humanizer-MIT.txt) และ [บันทึกต้นทาง](skills/research-paper-craft/provenance/integrations.json) ไว้ครบ


[เว็บไซต์โครงการและการตั้งค่าการค้นหา](docs/DISCOVERY.md)

## ตรวจเหตุผลวิจัย

ใช้ `research-paper-craft` ตัวเดิม สั่ง Scientific Audit หรือ Research Gap Review เพื่อตรวจหลักฐานของ Gap ความใหม่ Impact ความตรงของ RQ และ Findings โดยไม่แก้ต้นฉบับ โหมด revise แยกข้อเสนอเชิงวิจัยจากการแก้ภาษาและต้องขออนุมัติก่อนเปลี่ยนสาระ ส่วนเสริมของ `audit_full_paper.py` ตรวจบันทึกที่ประกาศ ไม่ได้พิสูจน์ความจริงทางวิทยาศาสตร์ [คู่มือ](skills/research-paper-craft/references/research-reasoning.th.md)
