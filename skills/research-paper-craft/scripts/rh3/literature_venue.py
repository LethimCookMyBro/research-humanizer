"""Compare a text export with line-anchored rules in a user-designated venue snapshot."""

from __future__ import annotations

from datetime import date
import re
from urllib.parse import urlsplit

from rh3.core import finding, integer, obj, sha, string, strings
from rh3.literature_text import contains, lines

RULES = ('max_words', 'max_pages', 'formats', 'topics', 'anonymous', 'disclosures', 'required_sections')
FIELDS = ('pages', 'format', 'topics', 'identity_markers', 'words')


def _tokens(items, label):
    items = strings(items, label)
    if not items or len(items) > 100:
        raise ValueError(f'{label} needs 1..100 values')
    return [item.strip().casefold() for item in items]


def _rule_value(key, rule, policy):
    path = 'venue.rules.' + key
    rule = obj(rule, path, ('line', 'value'))
    line = integer(rule.get('line'), path + '.line')
    value = rule.get('value')
    anchor = policy[line - 1].casefold() if line <= len(policy) else ''
    if key in ('max_words', 'max_pages'):
        value = integer(value, path, high=10_000_000)
        anchor = re.sub(r'(?<=\d),(?=\d{3}\b)', '', anchor)
        unit = r'(?:words?\b|คำ)' if key == 'max_words' else r'(?:pages?\b|หน้า)'
        number = rf'(?<![\d.]){value}(?!\d|\.\d)'
        supported = re.search(rf'{number}[\s-]*{unit}|{unit}\s*(?:limit\s*)?[:=]?\s*{number}(?!\d)', anchor)
    elif key == 'anonymous':
        if type(value) is not bool:
            raise ValueError('venue.rules.anonymous.value must be boolean')
        negative = re.search(r'not (?:required|anonymous)|single[- ]blind|open review|ไม่(?:ต้อง|ปกปิด)', anchor)
        positive = re.search(r'anonym|double[- ]blind|ปกปิด|ไม่ระบุชื่อ', anchor)
        supported = (positive and not negative) if value else negative
    else:
        value = _tokens(value, path)
        supported = all(contains(anchor, term) for term in value)
    return line, value, supported


def _heading(line):
    return re.sub(r'^(?:#+\s*|\d[.\d]*\s+)+', '', line.strip()).casefold().rstrip(' :')


def _disclosed(label, body):
    for number, line in enumerate(body):
        text = _heading(line)
        if text.startswith(label + ':') and text[len(label) + 1 :].strip():
            return True
        if text == label:
            for next_line in body[number + 1 :]:
                if next_line.strip():
                    return not next_line.lstrip().startswith('#')
    return False


def inspect(spec, read_bytes, manuscript, body, findings):
    def add(code, severity, where, message, action):
        findings.append(finding('VENUE_' + code, severity, where, message, action))

    spec = obj(spec, 'venue', ('url', 'checked_on', 'locator', 'snapshot', 'rules', 'submission'))
    url = urlsplit(string(spec.get('url'), 'venue.url'))
    if (
        url.scheme != 'https'
        or not url.hostname
        or url.username is not None
        or any(c.isspace() for c in url.netloc)
    ):
        raise ValueError('venue.url needs a public HTTPS source without credentials')
    checked = string(spec.get('checked_on'), 'venue.checked_on')
    if date.fromisoformat(checked).isoformat() != checked:
        raise ValueError('venue.checked_on must use YYYY-MM-DD')
    locator = string(spec.get('locator'), 'venue.locator')
    payload = read_bytes(string(spec.get('snapshot'), 'venue.snapshot'))
    policy = lines(payload)
    if not any(locator.casefold() in line.casefold() for line in policy):
        add(
            'LOCATOR',
            'major',
            'venue.locator',
            'The policy locator is absent from the snapshot.',
            'Confirm the target year, track, submission phase and official instructions.',
        )
    rules = obj(spec.get('rules'), 'venue.rules', RULES)
    if not rules:
        raise ValueError('venue.rules must identify at least one rule')
    sub = obj(spec.get('submission', {}), 'venue.submission', FIELDS)
    pages = integer(sub['pages'], 'pages') if 'pages' in sub else None
    fmt = string(sub['format'], 'format').strip().casefold() if 'format' in sub else None
    topics = _tokens(sub['topics'], 'topics') if 'topics' in sub else []
    markers = _tokens(sub['identity_markers'], 'identity_markers') if 'identity_markers' in sub else []
    words = sum(len(line.split()) for line in body)
    if 'words' in sub:
        words = integer(sub['words'], 'words', high=10_000_000)
    headings = {_heading(line) for line in body}
    checked_rules = {}
    for key, rule in rules.items():
        line, value, supported = _rule_value(key, rule, policy)
        where = f'venue.rules.{key}:L{line}'
        if not supported:
            add(
                'RULE',
                'major',
                where,
                'Rule value is not anchored at the designated policy line.',
                'Recheck the snapshot and the exact wording. This rule was not applied.',
            )
            continue
        checked_rules[key] = line
        if key in ('max_pages', 'max_words'):
            count = pages if key == 'max_pages' else words
            if count is None or (key == 'max_words' and not body and 'words' not in sub):
                add(
                    'MEASUREMENT',
                    'review',
                    where,
                    'Missing submission measurement.',
                    'Supply the count from the final layout under the venue counting rules.',
                )
            elif count > value:
                add(
                    key[4:].upper(),
                    'major',
                    where,
                    f'{count} {key[4:]} versus a limit of {value}.',
                    'Verify what counts. Reduce redundancy, not essential evidence or font size.',
                )
            if key == 'max_words' and 'words' not in sub and any(re.search('[ก-๙]', s) for s in body):
                add(
                    'TOKENIZATION',
                    'review',
                    where,
                    'Whitespace counts cannot establish a Thai word limit.',
                    'Use the venue counting method and supply submission.words.',
                )
        elif key == 'formats' and fmt not in value:
            add(
                'FORMAT',
                'major' if fmt else 'review',
                where,
                'Submission format missing or outside the listed formats.',
                'Check the required template and final file type.',
            )
        elif key == 'topics':
            overlap = set(topics).intersection(value)
            if not overlap or not any(contains(line.casefold(), topic) for line in body for topic in overlap):
                add(
                    'SCOPE',
                    'review',
                    where,
                    'No common scope term in policy, declared topics and body.',
                    'Check the track against the contribution. Do not insert keywords just to match.',
                )
        elif key == 'anonymous' and value:
            if not markers:
                add(
                    'MARKERS',
                    'review',
                    where,
                    'No author or affiliation strings supplied.',
                    'Check author names, institutions, acknowledgments and metadata separately.',
                )
            for n, raw in enumerate(manuscript, 1):
                text = raw.casefold()
                if any(mark in text for mark in markers) or re.search(
                    r'[\w.+-]{1,80}@[\w.-]+\.\w+|orcid\.org/\d{4}', text
                ):
                    add(
                        'ANONYMITY',
                        'major',
                        f'manuscript:L{n}',
                        'Potential identifying string in a blinded submission.',
                        'Inspect the match in context and anonymize only as required for this stage.',
                    )
        elif key == 'disclosures':
            for label in value:
                if not _disclosed(label, body):
                    add(
                        'DISCLOSURE',
                        'major',
                        where,
                        f'No populated disclosure label for {label}.',
                        'Check applicability. Include a truthful statement in the required location.',
                    )
        elif key == 'required_sections':
            for label in value:
                if label not in headings:
                    add(
                        'SECTION',
                        'major',
                        where,
                        f'Missing standalone heading for {label}.',
                        'Check the text export and the actual heading or required section.',
                    )
    return {
        'host': url.hostname,
        'checked_on': checked,
        'snapshot_sha256': sha(payload),
        'body_words': words,
        'word_method': 'declared' if 'words' in sub else 'whitespace',
        'pages_declared': pages,
        'rules_applied': checked_rules,
        'not_applied': sorted(set(RULES) - checked_rules.keys()),
    }
