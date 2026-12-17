"""Keep operational notes separate without erasing material study changes."""

from __future__ import annotations

from collections import defaultdict
import re

from rh3.core import finding, ident, index, integer, obj, rows, sha, string, strings
from rh3.literature_text import contains

ASPECTS = ('protocol', 'sample', 'measurement', 'analysis', 'reproduction')
KINDS = {
    'editorial',
    'version',
    'procedure',
    'interruption',
    'instrument',
    'exclusion',
    'data_loss',
    'withdrawal',
    'other',
}
PREFIX = r'(?:v(?:er(?:sions?)?\.?)?|builds?|รุ่น|เวอร์ชัน|เวอร์ชั่น)\s*'
RELEASE = r'\d+(?:\.\d+){0,5}(?:-[a-z0-9]+(?:\.[a-z0-9]+)*)?(?![\w-]|\.\d)'
VERSION = re.compile(
    r'(?<![A-Za-z0-9.+_-])(?P<tool>[A-Za-z][A-Za-z0-9_.+-]{0,50})\s+' + PREFIX + '(?P<num>' + RELEASE + ')',
    re.I,
)
NEXT_VERSION = re.compile(
    r'\s*(?:,\s*(?:and\s+)?|and\s+|to\s+|/|และ|กับ|ถึง)\s*(?:' + PREFIX + ')?(' + RELEASE + ')', re.I
)
QUESTION = re.compile(
    r'\b(?:excluded|dropped|lost|discarded|missing (?:data|records?|values?)|'
    r'withdrew|withdrawn|confound\w*|different (?:clock|time source|threshold|instrument)s?|'
    r'(?:timing|sampling|measurement|outcome|analysis|protocol|calibration) (?:changed|differed))\b'
    r'|สูญหาย|ถูกตัดออก|ข้อมูลหาย|ถอนตัว|ต่างวิธี|เปลี่ยนวิธีวัด|คัดออก',
    re.I,
)


def _series(line, match):
    yield match['num'].casefold()
    while match := NEXT_VERSION.match(line, match.end()):
        yield match[1].casefold()


def _bound_versions(tool, lines):
    start = re.compile(
        r'(?<![\w.+-])' + re.escape(tool) + r'\s+(?:' + PREFIX + r')?(?P<num>' + RELEASE + ')', re.I
    )
    return {v for line in lines for m in start.finditer(line) for v in _series(line, m)}


def _versions(documents):
    groups = defaultdict(lambda: defaultdict(set))
    for doc in documents.values():
        for prefix, text in (('before ', doc.before), ('', doc.text)):
            for i, line in enumerate((text or '').splitlines(), 1):
                for m in VERSION.finditer(line):
                    where = f'before {doc.id}:line {i}' if prefix else doc.locate(i)
                    tool = m['tool'].casefold()
                    if tool not in ('and', 'to', 'from', 'or'):
                        for version in _series(line, m):
                            groups[tool][version].add(where)
    return {tool: {v: sorted(places) for v, places in versions.items()} for tool, versions in groups.items()}


def _evidence(items, read_bytes):
    matched, digests = [], []
    for ref in rows(items, 'event.evidence', 100):
        obj(ref, 'evidence locator', {'path', 'line', 'contains'})
        data = read_bytes(string(ref.get('path'), 'evidence.path'))
        lines = data.decode('utf-8-sig').splitlines()
        n = integer(ref.get('line'), 'evidence.line')
        excerpt = string(ref.get('contains'), 'evidence.contains')
        if n <= len(lines) and len(re.findall(r'\w', excerpt)) >= 3 and contains(lines[n - 1], excerpt):
            matched.append(lines[n - 1])
            digests.append(sha(data))
    return matched, digests


def _reported(ref, docs):
    obj(ref, 'reported', {'document', 'line', 'contains'})
    key = ident(ref.get('document'))
    n = integer(ref.get('line'), 'reported.line')
    excerpt = string(ref.get('contains'), 'reported.contains')
    lines = docs[key].text.splitlines() if key in docs else []
    if n <= len(lines) and len(re.findall(r'\w', excerpt)) >= 3 and contains(lines[n - 1], excerpt):
        return docs[key].locate(n)
    return None


def _wording(row, route, language, unresolved):
    if route == 'internal_note':
        return None
    parts = [row['summary'].strip()]
    if 'effect' in row:
        parts.append(row['effect'].strip())
    if unresolved:
        parts.append(
            'ยังต้องตรวจผลกระทบจากหลักฐานที่เกี่ยวข้อง' if language == 'th' else 'The impact has not been resolved.'
        )
    if 'response' in row:
        parts.append(row['response'].strip())
    return ' '.join(parts)


def audit(spec, read_bytes, docs):
    obj(spec, 'incidents', {'events', 'language'})
    language = spec.get('language', 'en')
    if language not in ('en', 'th'):
        raise ValueError('incident language needs th or en')
    events, findings = [], []
    versions, covered = _versions(docs), set()
    for key, row in index(spec.get('events', []), 'events', 500).items():
        obj(
            row,
            'event',
            {
                'id',
                'kind',
                'summary',
                'effect',
                'response',
                'assessment',
                'tool',
                'versions',
                'evidence',
                'reviewed',
                'reported',
            },
        )
        kind = ident(row.get('kind'), 'event.kind')
        if kind not in KINDS or type(row.get('reviewed', False)) is not bool:
            raise ValueError('invalid event kind or reviewed flag')
        string(row.get('summary'), 'event.summary')
        for field in ('effect', 'response'):
            if field in row:
                string(row[field], field)
        assessment = obj(row.get('assessment', {}), 'assessment', ASPECTS)
        if any(v not in ('material', 'none', 'unknown') for v in assessment.values()):
            raise ValueError('assessment values: none, unknown, material')
        unresolved = [k for k in ASPECTS if assessment.get(k, 'unknown') == 'unknown']
        material = [k for k in ASPECTS if assessment.get(k) == 'material']
        evidence = row.get('evidence', [])
        lines, digests = _evidence(evidence, read_bytes)
        if not lines or len(lines) != len(evidence):
            unresolved.append('source locator')
        if row.get('reviewed') is not True:
            unresolved.append('researcher review')
        if kind == 'version':
            tool = string(row.get('tool'), 'tool').casefold()
            declared = {v.casefold() for v in strings(row.get('versions'), 'versions')}
            if len(declared) < 2 or any(not re.fullmatch(RELEASE, v) for v in declared):
                raise ValueError('record both distinct versions')
            if not declared <= _bound_versions(tool, lines):
                unresolved.append('version coverage')
        elif 'versions' in row or 'tool' in row:
            raise ValueError('tool and versions need kind version')
        if kind in {'exclusion', 'data_loss', 'withdrawal'}:
            material.append(kind)
        notes = [row['summary'], row.get('effect', ''), row.get('response', ''), *lines]
        if not material and any(QUESTION.search(s) for s in notes):
            unresolved.append('possible conflicting evidence')
        location = _reported(row['reported'], docs) if 'reported' in row else None
        if material:
            route = 'methods_or_limitations'
            if not location:
                findings.append(
                    finding(
                        'INCIDENT_OMITTED',
                        'critical',
                        key,
                        'A consequential event lacks a matching disclosure location.',
                        'Report what changed, affected observations and the effect on interpretation.',
                    )
                )
            else:
                findings.append(
                    finding(
                        'INCIDENT_REVIEW',
                        'review',
                        location,
                        'A disclosure anchor matched; adequacy is not established.',
                        'Verify affected groups, mitigation, sensitivity and remaining limitations.',
                    )
                )
            if not row.get('effect'):
                unresolved.append('effect wording')
        elif unresolved:
            route = 'resolve_impact'
        else:
            route = 'internal_note'
        if unresolved:
            findings.append(
                finding(
                    'INCIDENT_UNRESOLVED',
                    'major',
                    key,
                    'Unresolved impact: ' + ', '.join(unresolved) + '.',
                    'Check logs, builds and affected observations before deciding what belongs in print.',
                )
            )
        elif kind == 'version' and (not material or location) and set(versions.get(tool, {})) <= declared:
            # Coverage is a final decision, after checking conflicting notes,
            # missing effects and the location of any material disclosure.
            covered.add(tool)
        events.append(
            dict(
                id=key,
                route=route,
                unresolved=unresolved,
                material=material,
                location=location,
                evidence_sha256=digests,
                wording=_wording(row, route, language, unresolved),
            )
        )
    for tool, observed in sorted(versions.items()):
        for version, places in observed.items():
            old = [p for p in places if p.startswith('before ')]
            if old and len(old) == len(places) and tool not in covered:
                findings.append(
                    finding(
                        'VERSION_REMOVED',
                        'review',
                        old[0],
                        f'A reference to {tool} {version} disappeared.',
                        'Check whether the version is needed to interpret or reproduce the results.',
                    )
                )
        if len(observed) > 1 and tool not in covered:
            where = ', '.join(f'{v}: {places[0]}' for v, places in sorted(observed.items()))
            findings.append(
                finding(
                    'VERSION_CONFLICT',
                    'major',
                    where,
                    f'Different versions named for {tool}.',
                    'Match builds to runs and compare instrumentation, outputs and eligibility.',
                )
            )
    return dict(
        findings=findings,
        events=events,
        versions=versions,
        limits=[
            'Version matching is lexical. Internal routing requires a recorded human assessment; '
            'a matching log line is not proof. Wording is a draft, not an automatic edit.'
        ],
    )
