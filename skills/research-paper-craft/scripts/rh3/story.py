"""Reverse outline and local glossary checks. Lexical links are review aids, not proof."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
import re

from lint_manuscript import MASK, mask_inline
from rh3.core import finding, ident, index, integer, obj, rows, string, strings
from rh3.semantics import CITATION, NUMBER, clauses

HEADINGS = {
    "abstract": ("abstract", "บทคัดย่อ"),
    "introduction": (
        "introduction",
        "background",
        "objectives",
        "research questions",
        "บทนำ",
        "ความเป็นมา",
        "วัตถุประสงค์",
        "คำถามวิจัย",
    ),
    "methods": (
        "methods",
        "method",
        "materials and methods",
        "methodology",
        "procedure",
        "วิธีดำเนินการวิจัย",
        "วิธีวิจัย",
        "วิธีการ",
        "วิธีการทดลอง",
        "ระเบียบวิธีวิจัย",
    ),
    "results": (
        "results",
        "findings",
        "results and discussion",
        "evaluation",
        "analysis",
        "proof",
        "ผลการวิจัย",
        "ผลการทดลอง",
        "ผลการศึกษา",
        "ผลการวิเคราะห์",
    ),
    "discussion": ("discussion", "interpretation", "อภิปรายผล", "ข้ออภิปราย"),
    "conclusion": (
        "conclusion",
        "conclusions",
        "summary",
        "discussion and conclusions",
        "บทสรุป",
        "สรุปผล",
        "สรุปผลการวิจัย",
        "สรุป",
        "ข้อสรุป",
    ),
    "limitations": ("limitations", "ข้อจำกัด"),
    "references": ("references", "bibliography", "บรรณานุกรม", "เอกสารอ้างอิง"),
}
SECTIONS = {name: group for group, names in HEADINGS.items() for name in names}
CAPTION = re.compile(r"^(?:fig(?:ure)?\.?|table|ภาพที่|รูปที่|ตารางที่)\s*[A-Z]?\d+", re.I)
QUESTION = re.compile(
    r"\?|\b(?:we (?:also )?(?:ask|examine|investigate|aim|test)|whether|"
    r"our (?:aim|goal|objective)|this study (?:aims|examines))\b|"
    r"คำถาม|มีวัตถุประสงค์|เพื่อศึกษา|ศึกษาว่า|ต้องการทราบ|หรือไม่|อย่างไร",
    re.I,
)
LIMIT = re.compile(
    r"\b(?:limited to|only|too small|unknown|cannot|uncertain|limitation)\b|"
    r"ยังไม่ทราบ|ข้อจำกัด|เฉพาะ|ไม่สามารถ|เท่านั้น",
    re.I,
)
ACRONYM = re.compile(r"(?<![A-Za-z0-9_])([A-Z][A-Z0-9]{1,9})s?(?![A-Za-z0-9_])")
SHORT_NAME = re.compile(r"(?=[A-Z][A-Z0-9]{0,8}[A-Z])[A-Z][A-Z0-9]{1,9}")
DEFINES = re.compile(
    r'\bwe define (?:an? |the )?["“]?([A-Za-z-]+(?: [A-Za-z-]+){0,5}?)["”]?\s+as\b'
    r'|["“]([^"“”\n]{2,80})["”]\s*(?:means\b|denotes\b|is defined as\b|หมายถึง|คือ)',
    re.I,
)
STOP = set(
    """the for via from this that these those with were has had and its are have been when
    whether not into after before only their than there also then how can could does each based was
    between our what which such results study figure table method paper used using show showed
    found more many during asked ask may however""".split()
)
TH_STOP = re.compile(r"การศึกษา|งานวิจัยนี้|งานนี้|จากการ|เพื่อ|พบว่า|และ|โดย|ของ|หรือ|กับ|ว่า|ซึ่ง|ดังนั้น|แต่")


def _term(value, label="term"):
    s = string(value, label)
    if not s.isprintable() or s.strip() != s or len(s) > 160:
        raise ValueError(f"{label}: use printable text of at most 160 characters")
    return s


def _phrases(value, label):
    fields = strings(value, label)
    if not 1 <= len(fields) <= 16:
        raise ValueError(f"{label} needs 1 to 16 literal phrases")
    return [_term(s, label) for s in fields]


def _literal(text):
    left = r"(?<![A-Za-z0-9_])" if text[0].isascii() and text[0].isalnum() else ""
    right = r"(?![A-Za-z0-9_])" if text[-1].isascii() and text[-1].isalnum() else ""
    return left + r"\s+".join(map(re.escape, text.split())) + right


def _pattern(terms):
    return re.compile("|".join(_literal(s) for s in sorted(terms, key=len, reverse=True)), re.I)


def _heading(line):
    tagged = re.fullmatch(r"#{1,6}\s+(.+?)\s*#*|\\(?:sub)*section\*?\{(.+)\}", line)
    title = (tagged[1] or tagged[2]) if tagged else line
    title = re.sub(r"^(?:[ivxl]+\.|\d+(?:\.\d+)*\.?)\s+", "", title, flags=re.I)
    section = SECTIONS.get(title.rstrip(":. ").casefold())
    if section:
        return section
    return "heading" if tagged else None


def _role(section, text):
    if CAPTION.match(text):
        return "caption"
    if section in ("abstract", "conclusion"):
        return "summary" if section == "abstract" else "answer"
    if section == "introduction" and QUESTION.search(text):
        return "question"
    if section == "limitations" or LIMIT.search(text):
        return "limitation"
    if re.search(r"\b(?:remains unclear|little is known|unresolved|gap in)\b|ยังไม่ชัดเจน|ยังขาด", text, re.I):
        return "gap"
    return {"methods": "method", "results": "finding", "discussion": "interpretation"}.get(section, "context")


@dataclass
class Paragraph:
    start: int
    section: str
    role: str
    raw: str
    plain: str
    sentences: list[str]

    def line(self, offset=0):
        return self.start + self.raw.count("\n", 0, offset)


def _paragraphs(text, path):
    suffix = Path(path).suffix.lower()
    if suffix in (".csv", ".tsv", ".bib"):
        return []
    single = suffix in (".docx", ".pptx", ".pdf") or (suffix == ".txt" and not re.search(r"\n\s*\n", text))
    blocks, current = [], []
    section, fence, start = "body", "", 0

    def flush():
        if not current:
            return
        if sum(map(len, current)) + len(current) > 32000 or len(blocks) >= 3000:
            raise ValueError("story: review shorter passages (32,000 characters or 3,000 paragraphs)")
        raw = "\n".join(current)
        plain = "\n".join(mask_inline(s, protect_quotes=False) for s in current).replace(MASK, " ")
        parts = [s for _, s in clauses(plain.replace("\n", " "))]
        if parts:
            blocks.append(Paragraph(start, section, _role(section, plain), raw, plain, parts))
        current.clear()

    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if len(line) > 32000:
            raise ValueError("story: split long text lines before review")
        if fence:
            if line.startswith(fence):
                fence = ""
            continue
        if line.startswith(("```", "~~~")):
            flush()
            fence = line[:3]
            continue
        if not line or line.startswith(("%", "|")):
            flush()
            continue
        heading = _heading(line)
        if heading:
            flush()
            if heading == "references":
                break
            if heading != "heading":
                section = heading
            continue
        if CAPTION.match(line) or re.match(r"^(?:[-*+]|\d+\.)\s+", line):
            flush()
        if not current:
            start = number
        current.append(line)
        if single or CAPTION.match(line):
            flush()
    flush()
    return blocks


def _features(text, concepts):
    keywords = Counter()
    for token in re.findall(r"[a-z]{3,45}", text.lower()):
        if token not in STOP:
            keywords[token] += 1
    fragments = []
    for run in re.findall(r"[ก-๙]+", text):
        for fragment in TH_STOP.split(run):
            if len(fragment) >= 4:
                fragments.append(fragment)
                if len(fragment) <= 22:
                    keywords[fragment] += 1
    for name, pattern in concepts:
        if pattern.search(text):
            keywords[name] += 1
    grams = {part[i : i + 6] for part in fragments for i in range(len(part) - 5)}
    return keywords, grams


def _shared(left, right):
    lk, lt = left
    rk, rt = right
    return sorted(lk.keys() & rk.keys())[:4], not lt.isdisjoint(rt)


def _linked(a, b):
    return any(_shared(a, b))


def _cuts(doc, concepts):
    positions = defaultdict(list)
    gaps = []
    prior = None
    for p in _paragraphs(doc.before, doc.path) if doc.before else []:
        if p.role in ("caption", "summary"):
            continue
        for sentence in p.sentences:
            positions[sentence].append(len(gaps))
            current = _features(sentence, concepts)
            gaps.append(0 if not gaps else gaps[-1] + int(not _linked(prior, current)))
            prior = current

    def cut(left, right):
        a, b = positions.get(left, ()), positions.get(right, ())
        return len(a) == len(b) == 1 and b[0] > a[0] + 1 and gaps[b[0]] == gaps[a[0]]

    return cut


def _outline(doc, body, concepts, note):
    cut = _cuts(doc, concepts)
    result, seen, previous = [], {}, None

    for i, p in enumerate(body, 1):
        where = doc.locate(p.start)
        topics, _ = _features(p.plain, concepts)
        bridge = {"state": "not_scored", "shared": []}
        if p.role not in ("caption", "summary"):
            if previous:
                old = _features(previous.sentences[-1], concepts)
                new = _features(p.sentences[0], concepts)
                shared, thai = _shared(old, new)
                linked = bool(shared or thai)
                bridge.update(
                    previous=doc.locate(previous.start),
                    shared=shared,
                    thai_overlap=thai,
                    state="lexical_link" if linked else "no_shared_anchor",
                )
                if not linked and cut(previous.sentences[-1], p.sentences[0]):
                    bridge["state"] = "bridge_lost"
                    note(
                        "STORY_BRIDGE_LOST",
                        where,
                        "A formerly linked passage between these paragraphs is gone.",
                        "Compare both versions. Restore any necessary premise or limiting condition.",
                    )
                elif (
                    not linked
                    and min(len(old[0]) + len(old[1]), len(new[0]) + len(new[1])) >= 3
                    and not _linked(_features(previous.plain, concepts), _features(p.plain, concepts))
                ):
                    note(
                        "STORY_BRIDGE_REVIEW",
                        where,
                        "No shared topic detected across this transition.",
                        "Read the adjacent sentences. State the supported connection or reorder; do not invent one.",
                    )
            for left, right in zip(p.sentences, p.sentences[1:], strict=False):
                if cut(left, right) and not _linked(_features(left, concepts), _features(right, concepts)):
                    note(
                        "STORY_BRIDGE_LOST",
                        where,
                        "A linking sentence was removed inside this passage.",
                        "Check the omitted premise against the original evidence.",
                    )
            previous = p
        if p.role != "caption":
            for _, sentence in clauses(p.raw.replace("\n", " ")):
                key = p.section, " ".join(sentence.casefold().split())
                if len(key[1]) < 20:
                    continue
                if key in seen:
                    note(
                        "STORY_REPEAT",
                        where,
                        f"Repeated sentence in this section; first at {seen[key]}.",
                        "Keep any necessary repetition of scope or evidence; otherwise condense.",
                        "suggestion",
                    )
                seen.setdefault(key, where)
        signals = []
        if CITATION.search(p.raw):
            signals.append("citation")
        if NUMBER.search(p.plain) and p.role != "caption":
            signals.append("quantity")
        if p.role == "caption":
            signals.append("display")
        result.append(
            dict(
                paragraph=i,
                location=where,
                section=p.section,
                role=p.role,
                bridge=bridge,
                topics=[s for s, _ in topics.most_common() if not s.startswith("promise:")][:5],
                sentences=len(p.sentences),
                evidence_signals=signals,
            )
        )
    return result


_EN_COUNT = re.compile(
    r"((?:after|before|during|in|under) [^,.;!?]{1,80}), (\d{1,12}) (?:out )?of (\d{1,12}) "
    r"((?:people|participants|patients|users|respondents|students|workers|households|cases|"
    r"samples|seeds|plants|animals|sites|devices|items|records|requests|trials|tests|transactions) [^,.;!?]{1,120})"
)
_TH_COUNT = re.compile(
    r"((?:หลัง|ก่อน|ระหว่าง|ในกลุ่ม)\S{1,80}) "
    r"(ผู้เข้าร่วม|ผู้ใช้|ผู้ป่วย|นักเรียน|ตัวอย่าง|อุปกรณ์|เมล็ด|คำขอ|รายการ)(\S{1,100}) "
    r"(\d{1,12}) จาก (\d{1,12}) (คน|ราย|ชิ้น|ชุด|เครื่อง|เมล็ด|รายการ|ตัวอย่าง)(?: |$)"
)


def _count_claims(action, a, b, subject):
    if subject:
        names = [action]
        if subject[0].startswith("ผู้"):
            names.append(subject[0] + action.removeprefix("ผู้"))
        for prefix in ("จำนวน", "สัดส่วน", "ร้อยละ", "เปอร์เซ็นต์"):
            basis = "count" if prefix == "จำนวน" else "proportion"
            for name in names:
                phrase = prefix + name
                for word, sign in (("มากกว่า", 1), ("น้อยกว่า", -1), ("สูงกว่า", 1), ("ต่ำกว่า", -1), ("เท่ากับ", 0)):
                    yield phrase + a + word + phrase + b, sign, basis
        return
    for word, sign in (("more", 1), ("fewer", -1)):
        base = f"{word} {action} {a}"
        yield base + " than " + b, sign, "count"
        if a.split()[0] == b.split()[0]:
            yield base, sign, "count"
    for noun in ("number", "proportion", "percentage", "share"):
        basis = "count" if noun == "number" else "proportion"
        for word, sign in (("higher", 1), ("lower", -1)):
            yield f"a {word} {noun} of {action} {a} than {b}", sign, basis
        tie = f"the same {noun} of {action}"
        yield f"{tie} {a} and {b}", 0, basis
        if a.split()[0] == b.split()[0]:
            yield f"{tie} {a} and {b.split(' ', 1)[1]}", 0, basis
        # An unordered tie has just one reading, regardless of result order.
        if a.startswith("after ") and b.startswith("after ") and a < b:
            yield f"{tie} after either outcome", 0, basis


def _count_comparisons(body, doc, note):
    """Compare explicit count or share claims, not significance or exposure-adjusted rates."""
    observations = defaultdict(list)
    answers = defaultdict(list)
    for p in body:
        if p.role not in ("finding", "answer"):
            continue
        # A wrapped line is not a new assertion: keep negations and comparison targets.
        flat, end, line = p.plain.replace("\n", " "), 0, p.start
        for sentence in p.sentences:
            start = flat.index(sentence, end)
            line += p.plain.count("\n", end, start)
            where = doc.locate(line)
            end = start + len(sentence)
            line += p.plain.count("\n", start, end)
            text = " ".join(sentence.casefold().split()).rstrip(".;")
            if p.role == "answer":
                answers[text].append(where)
                continue
            if m := _EN_COUNT.fullmatch(text):
                observations[m[4]].append((m[1], int(m[2]), int(m[3]), where, None))
                continue
            pos, matches = 0, []
            while m := _TH_COUNT.match(text, pos):
                matches.append(m)
                pos = m.end()
            if pos != len(text):
                continue
            for m in matches:
                subject = "ผู้" if m[2].startswith("ผู้") else m[2]
                observations[subject + m[3]].append((m[1], int(m[4]), int(m[5]), where, (m[2], m[6])))

    checks = []
    for action, pair in observations.items():
        if len(pair) != 2 or pair[0][4] != pair[1][4]:
            continue
        for (a, x, total, first, subject), (b, y, other, second, _) in (pair, pair[::-1]):
            if a == b or not total or not other or x > total or y > other:
                continue
            for claim, sign, basis in _count_claims(action, a, b, subject):
                for location in answers.get(claim, ()):
                    # Cross-multiplication preserves exact ties without rounding reported percentages.
                    delta = x - y if basis == "count" else x * other - y * total
                    conflict = sign != (delta > 0) - (delta < 0)
                    checks.append(
                        dict(
                            answer=location,
                            support=[first, second],
                            counts=[x, y],
                            basis=basis,
                            denominators=[total, other],
                            denominator=total if total == other else None,
                            status="conflict" if conflict else "consistent",
                        )
                    )
                    if conflict:
                        direction = {-1: "lower", 0: "equal", 1: "higher"}[sign]
                        note(
                            f"STORY_{basis.upper()}_CONFLICT",
                            location,
                            f"The stated {basis} comparison ({direction}) conflicts with "
                            f"{a}: {x}/{total} ({first}); {b}: {y}/{other} ({second}).",
                            "Check what was counted, the denominators and comparison order.",
                            "major",
                        )
    return checks


def _promises(spec, body, doc, concepts, note):
    main = [p for p in body if p.role not in ("caption", "summary")]
    introduction = [p for p in main if p.section == "introduction"]
    conclusion = [p for p in main if p.section == "conclusion"]
    if not conclusion:
        conclusion = [p for p in main if p.section == "discussion"]
    if not introduction and not conclusion and len(main) >= 2:
        introduction, conclusion = main[:1], main[-1:]
    support = [p for p in main if p.section == "results"]
    if all(p.section == "body" for p in main):
        support = main[1:-1]
    zones = dict(
        question=introduction,
        method=[p for p in main if p.section == "methods"],
        support=support,
        answer=conclusion,
    )
    answers = {
        p.start: " ".join(
            s
            for s in p.sentences
            if not s.rstrip().endswith("?") and not re.search(r"\bwe (?:also )?ask\b|คำถามคือ", s, re.I)
        )
        for p in conclusion
    }
    result = []
    for key, item in index(spec.get("promises", []), "promises", 60).items():
        obj(item, "promise", {"id", *zones})
        record = dict(id=key, source="declared")
        anchors = []
        for field, zone in zones.items():
            if field not in item and field not in ("question", "answer"):
                continue
            choices = _phrases(item.get(field), f"promise.{field}")
            anchors.extend(choices)
            pattern = _pattern(choices)
            record[field] = [
                doc.locate(p.start)
                for p in zone
                if pattern.search(answers[p.start] if field == "answer" else p.plain)
            ]
            if not record[field]:
                at = doc.locate(zone[0].start) if zone else doc.id
                note(
                    "STORY_" + field.upper() + "_MISSING",
                    at,
                    f"No {field} anchor for {key} in the expected section.",
                    "Check wording and scope. Restore supported links or state the unresolved question.",
                )
        concepts.append((f"promise:{key}", _pattern(anchors)))
        record["status"] = "located" if all(record.values()) else "missing_anchor"
        result.append(record)
    if not result:
        closing = [(doc.locate(line), _features(text, concepts)) for line, text in answers.items()]
        for i, q in enumerate(introduction, 1):
            questions = [s for s in q.sentences if QUESTION.search(s)]
            if not questions:
                continue
            opening = _features(" ".join(questions), concepts)
            matches = [location for location, final in closing if _linked(opening, final)]
            status = "lexical_link" if matches else "review" if closing else "not_checked"
            result.append(
                dict(
                    id=f"opening-{i}",
                    source="lexical",
                    question=[doc.locate(q.start)],
                    answer=matches,
                    status=status,
                )
            )
            if status == "review":
                note(
                    "STORY_PROMISE_REVIEW",
                    doc.locate(q.start),
                    "Opening question has no lexical link to a closing answer.",
                    "Check the conclusion or discussion, including any inconclusive result. Use aliases for paraphrases.",
                )
    return result


def _glossary(spec, body):
    names, abbreviations, glossary = set(), {}, []
    for row in rows(spec.get("glossary", []), "glossary", 80):
        obj(
            row, "glossary", {"term", "kind", "definition", "source", "change", "acronym", "aliases", "avoid"}
        )
        term = _term(row.get("term"))
        if row.get("kind") not in ("standard", "adapted", "coined"):
            raise ValueError("glossary.kind: standard, adapted or coined")
        for field in ("definition", "source", "change"):
            if field in row:
                _term(row[field], field)
        variants = [term] + (_phrases(row["aliases"], "aliases") if "aliases" in row else [])
        avoid = _phrases(row["avoid"], "avoid") if "avoid" in row else []
        normalized = {s.casefold() for s in variants + avoid}
        if len(normalized) != len(variants) + len(avoid) or names & normalized:
            raise ValueError("overlapping terms or variants; use a single glossary entry")
        names.update(normalized)
        if "acronym" in row:
            short = _term(row["acronym"], "acronym")
            if not SHORT_NAME.fullmatch(short) or short in abbreviations:
                raise ValueError("supply a unique uppercase acronym per concept")
            abbreviations[short] = variants
        glossary.append((row, _pattern(variants), _pattern(avoid) if avoid else None))
    known = strings(spec.get("known_acronyms", []), "known_acronyms")
    if any(not SHORT_NAME.fullmatch(s) for s in known):
        raise ValueError("known_acronyms requires uppercase abbreviations")
    for row, _, _ in glossary:
        if row["kind"] == "standard" and SHORT_NAME.fullmatch(row["term"]):
            known.append(row["term"])
    for p in body:
        for match in DEFINES.finditer(p.plain):
            term = (match[1] or match[2]).strip()
            if term and term.casefold() not in names and term.isprintable():
                if len(glossary) >= 120:
                    raise ValueError("too many definition candidates; review shorter passages")
                glossary.append((dict(term=term, kind="candidate"), _pattern([term]), None))
                names.add(term.casefold())
    return glossary, abbreviations, set(known)


def _definition(p, mention):
    prev = p.plain[max(0, mention.start() - 120) : mention.start()]
    tail = p.plain[mention.end() : mention.end() + 100].lstrip('”"')
    before = r"(?:\bwe (?:define|call|term)\b[^.!?]*|นิยาม|เรียกว่า|กำหนดให้)[\s'“”]*$"
    after = (
        r"^\s*(?:\([A-Z0-9]{2,10}\)\s*)?(?:means\b|denotes\b|refers to\b|is defined as\b|หมายถึง|คือ|นิยามว่า)"
    )
    if re.search(before, prev, re.I) or re.search(after, tail, re.I):
        return mention
    return None


def _declared(entry, body, doc, early, note):
    row, pattern, avoided = entry
    term, kind = row["term"], row["kind"]
    record = dict(term=term, kind=kind, count=0, first_use=None, definition_at=None)
    definition, first_pos = None, None
    anchor = _pattern([row["definition"]]) if "definition" in row else None
    for i, p in enumerate(body):
        if avoided and avoided.search(p.plain):
            code = "TERM_CAPTION_CONFLICT" if p.role == "caption" else "TERM_VARIANT"
            note(
                code,
                doc.locate(p.start),
                f"Listed alternative to {term} found.",
                "Use the field's preferred term only if the constructs really coincide.",
            )
        defined_here = anchor.search(p.plain) if anchor and not definition else None
        for hit in pattern.finditer(p.plain):
            record["count"] += 1
            if first_pos is None:
                first_pos = (i, hit.start())
                record["first_use"] = doc.locate(p.line(hit.start()))
            if definition is None:
                match = defined_here if anchor else _definition(p, hit)
                if match:
                    definition = (i, match.start())
                    record["definition_at"] = doc.locate(p.line(match.start()))
    if not first_pos:
        note(
            "TERM_UNUSED",
            doc.id,
            f"Glossary entry {term} not found.",
            "Check the preferred term and aliases. Do not add unused material.",
            "suggestion",
        )
        return record
    if kind == "standard" and "definition" not in row:
        return record
    if not definition:
        note(
            "TERM_DEFINITION_MISSING",
            record["first_use"],
            f"No definition located for {term}.",
            "State the operational meaning near first use or specify the exact defining phrase.",
        )
        return record
    i, pos = definition
    if first_pos[0] < i or re.search(r"[.!?](?:\s|$)", body[i].plain[first_pos[1] : pos]):
        note(
            "TERM_DEFINITION_LATE",
            record["first_use"],
            f"{term} precedes its definition.",
            "Move the definition to the earliest point the reader needs it.",
        )
    if sum(p.role not in ("caption", "summary") for p in body[: i + 1]) > early:
        note(
            "TERM_EARLY_REVIEW",
            record["definition_at"],
            f"{term} is defined outside the opening budget.",
            "Check its first substantive use on the actual pages; avoid a premature glossary.",
        )
    if kind == "adapted":
        missing = [
            field
            for field in ("source", "change")
            if field not in row or not _pattern([row[field]]).search(body[i].raw)
        ]
        if missing:
            note(
                "TERM_ADAPTATION_MISSING",
                record["definition_at"],
                f"Adaptation lacks a local anchor: {', '.join(missing)}.",
                "Identify both the source definition and what this study changed.",
            )
    if record["count"] == 1 and "acronym" not in row:
        note(
            "TERM_NOT_REUSED",
            record["definition_at"],
            f"Only one occurrence of {term}.",
            "Check its role in the argument before keeping a special label.",
            "suggestion",
        )
    return record


def _expansion(text, match, approved):
    short = match[1]
    left = text[max(0, match.start() - 180) : match.start()].rstrip()
    right = text[match.end() : match.end() + 180].lstrip()
    reverse = re.match(r"^\(([^()]{2,160})\)", right)
    if left.endswith("(") and right.startswith(")"):
        phrase = left[:-1].rstrip()
        for term in approved:
            if phrase.casefold().endswith(term.casefold()):
                return term
        words = re.findall(r"[A-Za-z0-9]+", re.split(r"[.!?;()]", phrase)[-1])[-14:]
    elif reverse:
        phrase = reverse[1].strip()
        if phrase.casefold() in {a.casefold() for a in approved}:
            return phrase
        words = re.findall(r"[A-Za-z0-9]+", phrase)
    else:
        return None
    for start in range(len(words) - 1, -1, -1) if not reverse else [0]:
        part = words[start:]
        if len(part) < 2:
            continue
        initials = "".join(w[0] for w in part).upper()
        reduced = "".join(w[0] for w in part if w.lower() not in ("of", "the", "and", "for")).upper()
        if short in (initials, reduced):
            return " ".join(part)
    return None


def _acronyms(body, doc, abbreviations, known, records, note):
    occurrences = defaultdict(list)
    by_name = {term.casefold(): row for term, row in records.items()}
    count = 0
    for p in body:
        for hit in ACRONYM.finditer(p.plain):
            short = hit[1]
            if (
                not SHORT_NAME.fullmatch(short)
                or short in ("FIG", "FIGS", "TABLE", "EQ", "DOI")
                or re.fullmatch(r"RQ\d*", short)
            ):
                continue
            count += 1
            if count > 20000 or len(occurrences) >= 500:
                raise ValueError("too many acronym candidates; review shorter passages")
            full = _expansion(p.plain, hit, abbreviations.get(short, []))
            occurrences[short].append((doc.locate(p.line(hit.start())), full, p.role == "caption"))
    for short, uses in occurrences.items():
        first = uses[0][0]
        expansions = [(loc, phrase, cap) for loc, phrase, cap in uses if phrase]
        expected = abbreviations.get(short, [])
        if not expansions and short not in known:
            note(
                "TERM_ACRONYM_UNDEFINED",
                first,
                f"No expansion detected for {short}.",
                "Expand at first use, or designate it as established for this audience.",
            )
        elif expansions:
            if not uses[0][1] and short not in known:
                note(
                    "TERM_ACRONYM_LATE",
                    first,
                    f"{short} is used before its expansion.",
                    "Move the spelling-out to the first occurrence.",
                )
            accepted = {s.casefold() for s in expected or [expansions[0][1]]}
            for loc, phrase, caption in expansions:
                if phrase.casefold() not in accepted:
                    note(
                        "TERM_ACRONYM_CONFLICT",
                        loc,
                        f"Competing expansion for {short}.",
                        "Check whether two constructs share one abbreviation.",
                        "major",
                    )
                    if caption or expansions[0][2]:
                        note(
                            "TERM_CAPTION_CONFLICT",
                            loc if caption else expansions[0][0],
                            f"Caption disagrees with another expansion of {short}.",
                            "Match the term to the correct panel and body text.",
                        )
            if len(expansions) == len(uses):
                note(
                    "TERM_ACRONYM_UNUSED",
                    first,
                    f"{short} appears only in expansions.",
                    "Prefer the full term if no abbreviation is needed.",
                    "suggestion",
                )
        if expected:
            row = records[expected[0]]
        elif short in records:
            row = records[short]
        elif expansions and expansions[0][1].casefold() in by_name:
            row = by_name[expansions[0][1].casefold()]
        else:
            row = dict(
                term=expansions[0][1] if expansions else short,
                kind="candidate",
                count=len(uses),
                first_use=first,
            )
            records[("acronym", short)] = row
        row.update(
            acronym=short, acronym_count=len(uses), expansion_at=expansions[0][0] if expansions else None
        )


def audit(spec, docs):
    obj(spec, "story", {"document", "glossary", "known_acronyms", "early_paragraphs", "promises"})
    key = ident(spec.get("document", next(iter(docs), None)), "story.document")
    if key not in docs:
        raise ValueError("story.document must designate a supplied document")
    doc = docs[key]
    early = integer(spec.get("early_paragraphs", 5), "early_paragraphs", 1, 3000)
    body = _paragraphs(doc.text, doc.path)
    glossary, abbreviations, known = _glossary(spec, body)
    findings = []

    def note(code, location, message, action, severity="review"):
        if len(findings) < 200:
            findings.append(finding(code, severity, location, message, action))
        elif len(findings) == 200:
            findings.append(
                finding(
                    "STORY_TRUNCATED",
                    "review",
                    key,
                    "More than 200 findings.",
                    "Check each section separately.",
                )
            )

    if not body:
        note("STORY_NO_PROSE", key, "No prose paragraphs recognized.", "Supply a checked text export.")
    concepts = [(row["term"], pattern) for row, pattern, _ in glossary]
    records = {entry[0]["term"]: _declared(entry, body, doc, early, note) for entry in glossary}
    _acronyms(body, doc, abbreviations, known, records, note)
    promises = _promises(spec, body, doc, concepts, note)
    comparisons = _count_comparisons(body, doc, note)
    outline = _outline(doc, body, concepts, note)
    return dict(
        document=key,
        outline=outline,
        promises=promises,
        count_comparisons=comparisons,
        terms=list(records.values()),
        findings=findings,
        limits=[
            "Literal anchors and shared words do not verify causality, premise or answer.",
            "Only explicit counts and proportions in recognized pairs are compared. No match means unchecked.",
            "Paragraph boundaries and Thai fragments are approximate. Inspect transitions in context.",
            "Uppercase candidates, not a field dictionary. Early paragraphs are not page numbers.",
        ],
    )
