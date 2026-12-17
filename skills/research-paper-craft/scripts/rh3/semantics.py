"""Bilingual change alarms, including attachment shifts under light paraphrase."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
import re

import review_revision
from rh3.core import finding

# One canonical value per lexical alternative; keep order inside each clause.
CONCEPTS = {
    'DIRECTION': {
        'up': r'\b(?:increas(?:e[sd]?|ing)|ros[en]?|ris(?:e[sn]?|ing)|grew|higher|gained|improved)\b|เพิ่มขึ้น|สูงขึ้น|ดีขึ้น',
        'down': r'\b(?:decreas(?:e[sd]?|ing)|fell|fall(?:s|ing|en)?|lower|reduced|declined|dropped|worsened)\b|ลดลง|ต่ำลง|แย่ลง',
        'stable': r'\b(?:unchanged|stable|no change)\b|คงที่|ไม่เปลี่ยนแปลง',
    },
    'COUNTED_UNIT': {
        'person': r'\b(?:people|persons?|participants?|subjects?|individuals?|users?|patients?)\b|ผู้เข้าร่วม|ผู้ป่วย|(?<=\d)\s*คน',
        'attempt': r'\b(?:attempts?|trials?)\b|การทดลองซ้ำ',
        'event': r'\b(?:events?|occurrences?|incidents?|errors?)\b|(?<=\d)\s*ครั้ง|เหตุการณ์',
        'sample': r'\b(?:samples?|specimens?)\b|ตัวอย่าง',
        'session': r'\bsessions?\b|เซสชัน',
        'record': r'\b(?:records?|rows?|observations?)\b|ระเบียน',
    },
    'POPULATION': {
        'students': r'\bstudents?\b|นักเรียน|นักศึกษา|นิสิต',
        'professional': r'\b(?:professionals?|practitioners?)\b|ผู้ประกอบวิชาชีพ',
        'expert': r'\bexperts?\b|ผู้เชี่ยวชาญ',
        'novice': r'\b(?:novices?|beginners?)\b|มือใหม่',
        'adults': r'\badults?\b|ผู้ใหญ่',
        'children': r'\b(?:children|child)\b|เด็ก',
        'pilot': r'\bpilot\b|นำร่อง',
    },
    'INFERENCE': {
        'preference': r'\b(?:prefer(?:s|red|ring)?|preferences?)\b|ชื่นชอบ|(?<!รับผิด)ชอบ(?:ดู|ใช้|อ่าน|วิดีโอ|รูปภาพ|เอกสาร)',
        'proof': r'\b(?:proves?|proved|proven)\b|พิสูจน์ว่า',
        'association': r'\b(?:associat(?:ed|ion)|correlat(?:ed|ion)|linked|related)\b|สัมพันธ์|เกี่ยวข้อง',
        'causal': r'\b(?:caus(?:e[sd]?|al|ing)|led to|drives?|drove|produc(?:es?|ed)|resulted in|due to|because of)\b|ทำให้|เป็นผลจาก|ส่งผลให้|ก่อให้เกิด',
        'descriptive': r'\bdescriptive(?:ly)?\b|เชิงพรรณนา',
    },
    'WINDOW': {
        'baseline': r'\b(?:baseline|pre[- ]?test|before|prior to)\b|ก่อนการทดลอง|ก่อนเริ่ม',
        'after': r'\b(?:post[- ]?test|after|follow[- ]?up)\b|หลังการทดลอง|ติดตามผล',
        'during': r'\b(?:during|throughout)\b|ระหว่างการ',
        'daily': r'\b(?:daily|per day)\b|รายวัน|ต่อวัน',
        'weekly': r'\b(?:weekly|per week)\b|รายสัปดาห์|ต่อสัปดาห์',
        'monthly': r'\b(?:monthly|per month)\b|รายเดือน|ต่อเดือน',
        'annually': r'\b(?:annually|yearly|per year)\b|รายปี|ต่อปี',
    },
    'DESIGN': {
        'controlled': r'\bcontrolled (?:study|experiment|trial)\b|การทดลองแบบมีกลุ่มควบคุม',
        'random': r'\brandomi[sz]ed\b|สุ่มจัด',
        'observational': r'\bobservational\b|เชิงสังเกต',
        'simulated': r'\b(?:simulated|synthetic)\b|จำลอง',
        'real': r'\b(?:real[- ]world|in vivo|measured)\b|ภาคสนาม',
    },
    'CAVEAT': {
        'limitations': r'\b(?:limitations?|incomplete|confound\w*|underpowered|unclear)\b|ข้อจำกัด|ไม่ชัดเจน',
        'missing': r'\b(?:missing|omitted|excluded|discarded|attrition|dropouts?)\b|ขาดหาย|ตัดออก|ถอนตัว',
        'conditions': r'\b(?:unless|except|if|only|conditional)\b|เฉพาะ|เว้นแต่|หาก',
    },
}
PATTERNS = {
    key: re.compile('|'.join(f'(?P<{name}>{pat})' for name, pat in choices.items()), re.I)
    for key, choices in CONCEPTS.items()
}
UNITS = re.compile(
    r'(?<=\d)\s*(?P<unit>percentage points?|percent(?:age)?|จุดร้อยละ|ร้อยละ|จุดเปอร์เซ็นต์|เปอร์เซ็นต์|%|‰|'
    r'ppm|pp|[kMGmunµμ]?(?:[WVJAgmsLN]|Hz|Pa|B|Wh|bps)|hours?|minutes?|days?|weeks?|months?|years?|'
    r'°[CF]|วัน|สัปดาห์|เดือน|ปี|วินาที|นาที|ชั่วโมง)(?![A-Za-z])|(?<!จุด)ร้อยละ(?=\s*\d)'
)
GROUP = re.compile(r'\b(?:group|team|site|cohort)\s+[a-z][\w-]*|(?:กลุ่ม|ทีม|สาขา)\s*[ก-๙A-Za-z]+', re.I)
CITATION = re.compile(review_revision.PATTERNS['CITATION_CHANGED'])
NUMBER = re.compile(review_revision.PATTERNS['NUMBER_CHANGED'], re.I)
VERSION = re.compile(r'(?i)(?:\bv(?:er(?:sion)?)?\.?|เวอร์ชัน|เวอร์ชั่น|รุ่น)\s*(\d+(?:\.\d+)+(?:-[a-z0-9]+)?)')
QUALIFIERS = {
    name: re.compile(review_revision.PATTERNS[name + '_CHANGED'], re.I)
    for name in ('NEGATION', 'UNCERTAINTY', 'SCOPE', 'ESTIMAND', 'COMPARISON')
}
QUOTE = re.compile(r'“[^”]*”|‘[^’]*’|"[^"\n]*"|(?<!\w)\'[^\'\n]+\'(?!\w)')
END = re.compile(r'\b(?:figs?|eqs?|refs?|al|e\.g|i\.e|vs)\.|(?P<end>[.!?;])(?=\s|$)', re.I)
TOPIC = re.compile(r'[a-z]+|[\u0e00-\u0e7f]+')
STOP = set('a an the to of or on in and was were is it this by there as had from these for with'.split())
ACTIONS = {
    'COUNTED_UNIT': 'Check what was counted, not just the number.',
    'INFERENCE': 'Check whether the evidence supports preference, proof or causation rather than observation.',
    'MEASUREMENT': 'Check unit, scale and denominator against the source.',
    'CAVEAT': 'Restore any material boundary, exclusion or limitation.',
    'DIRECTION': 'Compare direction and reference group with the original estimate.',
    'POPULATION': 'Restore the sampled population or justify the new scope.',
}


def clauses(text):
    for line_no, line in enumerate(text.splitlines(), 1):
        if len(line) > 32_000:
            raise ValueError('split very long prose lines before comparison')
        pos = 0
        for match in END.finditer(line):
            if match.lastgroup and line[pos : match.end()].strip():
                yield line_no, line[pos : match.end()].strip()
                pos = match.end()
        if line[pos:].strip():
            yield line_no, line[pos:].strip()


def signature(text):
    fields = {key: [m.lastgroup for m in pat.finditer(text)] for key, pat in PATTERNS.items()}
    fields['CITATION'] = CITATION.findall(text)
    fields['VERSION'] = VERSION.findall(text)
    prose = CITATION.sub('', text)
    fields['NUMBER'] = NUMBER.findall(prose)
    fields['MEASUREMENT'] = []
    for m in UNITS.finditer(prose):
        unit = m['unit'] or m[0]
        if unit in ('จุดเปอร์เซ็นต์', 'จุดร้อยละ', 'percentage point', 'percentage points'):
            unit = 'pp'
        elif unit in ('เปอร์เซ็นต์', 'ร้อยละ', 'percent', 'percentage'):
            unit = '%'
        fields['MEASUREMENT'].append(unit)
    return {key: values for key, values in fields.items() if values}


@dataclass
class Clause:
    no: int
    line: int
    text: str
    topics: set[str]
    fields: dict


def _index(text):
    result = []
    for no, (line, clause) in enumerate(clauses(text), 1):
        if no > 10000:
            raise ValueError('compare at most 10000 clauses per document')
        words = set(TOPIC.findall(clause.casefold())) - STOP
        # Keep single-letter group labels even when they spell an article.
        words.update(re.findall(r'\b[A-Z]\b', clause))
        fields = signature(clause)
        if len(set(fields.get('NUMBER', ()))) > 1:
            labels = [label.casefold() for label in GROUP.findall(clause)]
            if len(labels) >= 2:
                fields['GROUP_ORDER'] = labels
        for name, regex in QUALIFIERS.items():
            values = [m.group().casefold() for m in regex.finditer(clause)]
            if values:
                fields[name] = values
        result.append(Clause(no, line, clause, words, fields))
    return result


def _group_pair(text):
    # Only commute complete observations, never a list of names followed by a list of values.
    parts = re.split(r' and | ส่วน', ' '.join(text.casefold().rstrip('.').split()))
    if len(parts) == 2 and all(
        GROUP.match(part) and len(GROUP.findall(part)) == len(NUMBER.findall(part)) == 1 for part in parts
    ):
        return sorted(parts)
    return None


def _changed(old, new):
    counts = Counter(c.text for c in new)
    for clause in old:
        if counts[clause.text]:
            counts[clause.text] -= 1
        else:
            yield clause


def _pairs(old, new):
    """Pair on topic words, never on the numbers or citations being checked."""
    left, right = list(_changed(old, new)), list(_changed(new, old))
    by_topic = defaultdict(list)
    for idx, clause in enumerate(right):
        for topic in clause.topics:
            by_topic[topic].append(idx)
    used = set()
    for i, original in enumerate(left):
        options = {j for word in original.topics if len(by_topic[word]) <= 50 for j in by_topic[word]} - used
        if options:

            def score(j, original=original, i=i):
                common = original.topics & right[j].topics
                return (sum(1 / len(by_topic[w]) for w in sorted(common)), -abs(j - i), -j)

            idx = max(options, key=score)
        elif i < len(right) and i not in used and len(left) == len(right):
            idx = i
        else:
            continue
        used.add(idx)
        yield original, right[idx]


def _counts(clauses_):
    return Counter((kind, val) for item in clauses_ for kind, values in item.fields.items() for val in values)


def _location(key, row, before, after):
    if 'after_line' in row:
        return f'{key}:line {row["after_line"]}'
    places = []
    for version, text, field in (('before', before, 'removed'), ('after', after, 'added')):
        terms = row.get(field) or [row.get('term')]
        token = next((term for term in terms if term and term in text), '')
        if token:
            line = 1 + text.count('\n', 0, text.index(token))
            places.append(f'{version} line {line}')
    return f'{key}: ' + ', '.join(places) if places else key


def compare(before, after, locked_terms=(), key='revision'):
    old, new = _index(before), _index(after)
    legacy = review_revision.review(before, after, locked_terms)
    alerts = []
    for prior in legacy['findings']:
        location = _location(key, prior, before, after)
        alerts.append(
            finding(
                prior['rule'],
                'major',
                location,
                'Protected content changed between versions.',
                'Compare this change with the approved source before accepting it.',
            )
        )
    if Counter(QUOTE.findall(before)) != Counter(QUOTE.findall(after)):
        alerts.append(
            finding(
                'QUOTE_CHANGED',
                'critical',
                key,
                'A quotation changed.',
                'Check the exact wording and attribution against the source.',
            )
        )
    a, b = _counts(old), _counts(new)
    for kind in [*CONCEPTS, 'MEASUREMENT', 'VERSION']:
        delta = [item for item in (a.keys() | b.keys()) if item[0] == kind and a[item] != b[item]]
        if not delta:
            continue
        spots = []
        for version, items, counts, other in (('before', old, a, b), ('after', new, b, a)):
            changed = {val for k, val in delta if counts[k, val] > other[k, val]}
            match = next((c for c in items if changed.intersection(c.fields.get(kind, []))), None)
            if match:
                spots.append(f'{version} line {match.line} clause {match.no}')
        alerts.append(
            finding(
                f'{kind}_CHANGED',
                'major',
                key + ': ' + ', '.join(spots),
                f'{kind.lower().replace("_", " ")} cues changed.',
                ACTIONS.get(kind, 'Compare the relevant conditions with the approved record.'),
            )
        )
    stable = {item for item in a if a[item] == b[item]}
    for previous, current in _pairs(old, new):

        def retained(clause):
            return {k: [v for v in values if (k, v) in stable] for k, values in clause.fields.items()}

        old_values, new_values = retained(previous), retained(current)
        shifts = sorted(
            k for k in old_values.keys() | new_values.keys() if old_values.get(k, []) != new_values.get(k, [])
        )
        if (
            'GROUP_ORDER' in shifts
            and (pair := _group_pair(previous.text))
            and pair == _group_pair(current.text)
        ):
            shifts = [k for k in shifts if k not in ('GROUP_ORDER', 'NUMBER')]
        if shifts:
            where = (
                f'{key}: before line {previous.line} clause {previous.no} → '
                f'after line {current.line} clause {current.no}'
            )
            alerts.append(
                finding(
                    'SEMANTIC_ATTACHMENT',
                    'major',
                    where,
                    'Stable items may have moved between claims: ' + ', '.join(shifts),
                    'Verify the pairing of groups, evidence and statements in both clauses.',
                )
            )
    return dict(
        findings=alerts,
        semantic_equivalence='not_established',
        unchanged=legacy['unchanged'],
        compared_clauses=[len(old), len(new)],
        before_sha256=legacy['before_sha256'],
        after_sha256=legacy['after_sha256'],
    )
