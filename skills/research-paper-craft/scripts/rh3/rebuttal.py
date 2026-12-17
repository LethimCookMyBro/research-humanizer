"""Break reviewer notes into addressable requests and check proposed replies."""

from __future__ import annotations

from collections import defaultdict
from difflib import SequenceMatcher, unified_diff
import re

from rh3.core import finding, ident, index, integer, obj, string

BULLET = re.compile(r'^\s*(?:[-*•]|\(?\d+[.)])\s*')
REQUESTS = {
    'add': r'^(?:add|include|retain|keep|expand)\b|^(?:เพิ่ม|ใส่|ขยาย|เก็บ)',
    'remove': r'^(?:remove|delete|cut|omit|shorten)\b|^(?:ลบ|ตัด|เอาออก|ย่อ)',
    'explain': r'^(?:clarify|explain|justify|describe)\b|^(?:อธิบาย|ชี้แจง)',
}
DONE = re.compile(
    r'\b(?:added|revised|fixed|removed|addressed|done|completed|implemented|changed)\b|'
    r'(?:แก้ไข|เพิ่ม|ดำเนินการ|ปรับ).*แล้ว',
    re.I,
)
DECISION = {'id', 'status', 'document', 'lines', 'contains', 'topic', 'request', 'reason', 'response'}


def _comments(spec, read_bytes):
    items = {}
    for key, review in index(spec.get('reviews'), 'reviews', 100).items():
        obj(review, 'review', {'id', 'text', 'path'})
        if ('text' in review) == ('path' in review):
            raise ValueError('supply review text or path')
        text = (
            read_bytes(string(review['path'], 'review.path')).decode('utf-8-sig')
            if 'path' in review
            else string(review['text'], 'review.text')
        )
        if len(text) > 100000:
            raise ValueError('review too long')
        count = 0
        for line, sentence in enumerate(text.splitlines(), 1):
            for fragment in re.split(r'\s*;\s*|(?<=\?)\s+', sentence):
                fragment = BULLET.sub('', fragment).strip()
                if fragment:
                    count += 1
                    items[ident(f'{key}.{count}')] = (key, line, fragment)
        if not count or len(items) > 1000:
            raise ValueError('empty review or too many requests')
    if not items:
        raise ValueError('at least one reviewer note required')
    return items


def _classify(text):
    normal = re.sub(r'^(?:please|kindly|could you|กรุณา|โปรด)\s*', '', text.strip().casefold())
    kind = 'other'
    for name, pattern in REQUESTS.items():
        if re.search(pattern, normal):
            kind = name
            normal = re.sub(pattern, '', normal)
            break
    topic = re.sub(r'\b(?:the|a|an|this|that)\b|[.,!?]', ' ', normal)
    return kind, ' '.join(topic.split()) or normal or 'unspecified'


def _changes(doc):
    a = (doc.before or '').splitlines()
    b = doc.text.splitlines()
    if len(a) + len(b) > 20000:
        raise ValueError('supply a shorter text comparison (max 20000 lines)')
    added = {}
    for tag, old_start, old_end, first, last in SequenceMatcher(None, a, b).get_opcodes():
        if tag in ('replace', 'insert'):
            for n in range(first, last):
                prior = old_start + (n - first)
                added[n + 1] = a[prior] if prior < old_end else ''
    patch = '\n'.join(unified_diff(a, b, f'{doc.id}-before', f'{doc.id}-after', lineterm=''))
    return b, added, patch, set(a)


def _location(decision, docs, diffs):
    key = ident(decision.get('document'), 'decision.document')
    if key not in docs:
        raise ValueError(f'unknown document {key}')
    span = decision.get('lines')
    if not isinstance(span, list) or len(span) != 2:
        raise ValueError('lines must be [first,last]')
    start = integer(span[0], 'first')
    stop = integer(span[1], 'last', low=start)
    excerpt = string(decision.get('contains'), 'contains')
    if docs[key].before is None:
        return None
    if key not in diffs:
        diffs[key] = _changes(docs[key])
    lines, changed, _, previous = diffs[key]
    if stop <= len(lines):
        for line in range(start, stop + 1):
            if (
                line in changed
                and excerpt in lines[line - 1]
                and lines[line - 1] not in previous
                and excerpt not in changed[line]
            ):
                return docs[key].locate(line)
    return None


def audit(spec, read_bytes, docs):
    obj(spec, 'rebuttal', {'reviews', 'decisions', 'language'})
    if spec.get('language', 'en') not in ('en', 'th'):
        raise ValueError('rebuttal language must be th or en')
    thai = spec.get('language') == 'th'
    comments = _comments(spec, read_bytes)
    decisions = index(spec.get('decisions', []), 'decisions')
    if decisions.keys() - comments.keys():
        raise ValueError('decision without matching request ID')
    topics, similar = defaultdict(lambda: defaultdict(list)), defaultdict(list)
    diffs, plan, findings = {}, [], []
    draft = ['ร่างตอบผู้ประเมิน ต้องตรวจทานก่อนส่ง' if thai else 'Response draft for author review']
    located = 0
    for key, (review, line, text) in comments.items():
        row = obj(decisions.get(key, {}), 'decision', DECISION)
        status = row.get('status', 'planned')
        if status not in ('changed', 'declined', 'planned', 'clarify'):
            raise ValueError('unknown decision status')
        action, topic = _classify(text)
        action = string(row.get('request', action), 'request')
        topic = string(row.get('topic', topic), 'topic').casefold().strip()
        if action not in {*REQUESTS, 'other'}:
            raise ValueError('unknown request type')
        topics[topic][action].append(key)
        similar[topic, action].append(key)
        reason = string(row['reason'], 'reason') if 'reason' in row else None
        response = string(row['response'], 'response') if 'response' in row else ''
        loc = _location(row, docs, diffs) if status == 'changed' else None
        where = f'{key} (review {review}, line {line})'
        if status == 'changed' and not loc:
            findings.append(
                finding(
                    'REBUTTAL_NO_CHANGE',
                    'major',
                    where,
                    'No matching new text in the declared diff.',
                    'Check the before copy and cite exact changed lines. Verify deletions manually.',
                )
            )
        claimed = reason and any(
            re.search(
                r'\b(?:we|i|have|has|was|were|already)\s*$', reason[max(0, m.start() - 32) : m.start()], re.I
            )
            or m[0].endswith('แล้ว')
            for m in DONE.finditer(reason)
        )
        if not loc and (DONE.search(response) or claimed):
            if claimed:
                reason = None
            findings.append(
                finding(
                    'REBUTTAL_OVERCLAIM',
                    'major',
                    where,
                    'A completion statement lacks a matching edit.',
                    'Replace the promise of completion with an accurate disposition.',
                )
            )
        if loc:
            located += 1
            reply = f'ข้อแก้ไขอยู่ที่ {loc}.' if thai else f'The revision appears at {loc}.'
            if reason:
                reply += ' ' + reason
            state = 'located'
        elif status == 'declined' and reason:
            reply = ('คงข้อความเดิมเพราะ ' if thai else 'We retained the original treatment. ') + reason
            state = 'declined'
        else:
            reply = 'รอข้อสรุปจากผู้เขียน' if thai else 'Pending author decision.'
            state = 'pending'
            findings.append(
                finding(
                    'REBUTTAL_PENDING',
                    'review',
                    where,
                    'Request without a verified disposition.',
                    'Decide, give a reason, and link any changed wording.',
                )
            )
        plan.append(dict(id=key, reviewer=review, line=line, request=action, state=state, location=loc))
        draft.extend(['', f'{key} — {text}', reply])
    for actions in topics.values():
        if 'add' in actions and 'remove' in actions:
            findings.append(
                finding(
                    'REBUTTAL_CONFLICT',
                    'major',
                    ', '.join(actions['add'] + actions['remove']),
                    'Opposing requests on a shared topic.',
                    'Resolve the trade-off with the editor and explain the same decision in each reply.',
                )
            )
    return dict(
        findings=findings,
        plan=plan,
        duplicates=[v for v in similar.values() if len(v) > 1],
        coverage=dict(
            requests=len(comments),
            decisions=len(decisions),
            located_changes=located,
            pending=sum(row['state'] == 'pending' for row in plan),
        ),
        draft='\n'.join(draft) + '\n',
        patch='\n'.join(value[2] for value in diffs.values()),
        limits=[
            'Segmentation and clustering use text cues and supplied overrides. '
            'A matching changed line cannot establish that a request was satisfied.'
        ],
    )
