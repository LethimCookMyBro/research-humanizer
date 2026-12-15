"""Audit literal evidence, scoped comparisons and submission rules, not truth or novelty."""

from __future__ import annotations

import re

from rh3.core import finding, ident, index, integer, obj, rows, string
from rh3.literature_crossref import canonical, registry
from rh3.literature_text import contains, lines, normal
from rh3.literature_venue import inspect
from rh3.semantics import signature

_ACCESS = ('full_text', 'abstract_only', 'metadata_only', 'unavailable')
_ID = r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}'
_BIB = re.compile(
    r'^(?:#{1,6}\s*)?(?:references|bibliography|works cited|เอกสารอ้างอิง|บรรณานุกรม)'
    r'\s*:?$|^\\begin\{thebibliography\}',
    re.I,
)
_ENTRY = re.compile(r'^(?:\[@?(' + _ID + r')\]|\\bibitem\{(' + _ID + r')\})')
_LIMITS = [
    'Only designated UTF-8 exports and line spans are inspected. No full-text retrieval.',
    'Numeric brackets, [@key], basic TeX markers and declared markers are heuristics, not a citation parser.',
    'Metadata matches and literal overlap do not prove support. Missing notices are not clearance.',
    'Compare only supplied feature values. Missing reporting is unknown, not a novel difference.',
    'Verify official venue authority, current wording, page counts, hidden identity and disclosures manually.',
]


def _span(row, label):
    values = row.get('lines')
    if values is None:
        return None
    if not isinstance(values, list) or len(values) != 2:
        raise ValueError(f'{label}.lines needs [first,last]')
    first, last = [integer(i, label + '.lines') for i in values]
    if first > last:
        raise ValueError(f'{label}.lines must follow document order')
    return [first, last]


def _passage(key, span, sources, texts, read_bytes):
    source = sources.get(key)
    if (
        not span
        or not source
        or source['access'] not in ('full_text', 'abstract_only')
        or 'path' not in source
    ):
        return ''
    path = source['path']
    if path not in texts:
        texts[path] = lines(read_bytes(path))
    first, last = span
    if last > len(texts[path]) or last - first >= 100:
        return ''
    return ' '.join(' '.join(texts[path][first - 1 : last]).split())


def _markers(line):
    for match in re.finditer(r'\[([^\[\]]{1,512})\](?!\()', line):
        inner = match.group(1)
        if inner.strip().startswith('@'):
            yield from re.findall('@(' + _ID + ')', inner)
        elif re.fullmatch(r'[0-9,; \t–-]+', inner):
            for part in re.split('[,;]', inner):
                endpoints = re.fullmatch(r'\s*([0-9]{1,6})(?:\s*[-–]\s*([0-9]{1,6}))?\s*', part)
                if not endpoints:
                    continue
                first, last = endpoints.groups()
                if not last:
                    yield first
                elif 0 <= int(last) - int(first) < 100:
                    yield from map(str, range(int(first), int(last) + 1))
                else:
                    raise ValueError('citation ranges must be ascending and contain at most 100 entries')
    for match in re.finditer(r'\\(?:cite[pt]?|parencite|textcite)\{([^{}]{1,512})\}', line):
        for part in match.group(1).split(','):
            if re.fullmatch(_ID, part.strip()):
                yield part.strip()


def _scan(manuscript, findings, check_citations):
    body, entries, markers = [], {}, {}
    start, current, fence = None, None, None
    for n, raw in enumerate(manuscript, 1):
        line = raw.strip()
        if line.startswith(('~~~', chr(96) * 3)):
            fence = None if fence == line[:3] else fence or line[:3]
            line = ''
        if fence:
            line = ''
        if start is None and _BIB.match(line):
            start = n
        if start is None:
            body.append(line)
            if not check_citations:
                continue
            for key in _markers(line):
                markers[(key, n)] = None
                if len(markers) > 10_000:
                    raise ValueError('too many citation occurrences in one audit')
        elif not check_citations:
            break
        elif entry := _ENTRY.match(line):
            current = entry.group(1) or entry.group(2)
            if current in entries:
                findings.append(
                    finding(
                        'CITATION_BIB_DUPLICATE',
                        'major',
                        f'manuscript:L{n}',
                        'Duplicate reference key.',
                        'Resolve the duplicate and renumber all uses.',
                    )
                )
            entries[current] = (n, [line[entry.end() :]])
        elif current and line:
            entries[current][1].append(line)
    return body, entries, markers, start


def _bibliography(entries, start, sources, cited, findings):
    if not entries and (start or sources or cited):
        findings.append(
            finding(
                'CITATION_BIB_UNPARSED',
                'review',
                f'manuscript:L{start}' if start else 'manuscript',
                'No structured bibliography parsed. In-text markers and register only.',
                'Check unnumbered, author-year or other unsupported reference lists manually.',
            )
        )
    for key in sorted(sources.keys() - cited):
        findings.append(
            finding(
                'CITATION_ORPHAN',
                'minor',
                f'sources.{key}',
                'No matching in-text marker.',
                'Check the citation style and the need for this entry.',
            )
        )
    for key in sorted(cited - entries.keys()) if entries else ():
        findings.append(
            finding(
                'CITATION_BIB_MISSING',
                'major',
                f'sources.{key}',
                'Missing from the parsed bibliography.',
                'Check the entry and every in-text key.',
            )
        )
    for key, (n, parts) in entries.items():
        where = f'manuscript:L{n}'
        if key not in cited:
            findings.append(
                finding(
                    'CITATION_BIB_UNCITED',
                    'minor',
                    where,
                    'Uncited bibliography entry.',
                    'Check author-year and other markers before pruning.',
                )
            )
        if key not in sources:
            findings.append(
                finding(
                    'CITATION_UNKNOWN',
                    'major',
                    where,
                    'Reference lacks a source record.',
                    'Match this bibliography entry to an inspected source.',
                )
            )
            continue
        text = ' '.join(parts)
        source = sources[key]
        mismatches = [
            name
            for name in ('title', 'year', 'first_author')
            if name in source and f' {normal(str(source[name]))} ' not in f' {normal(text)} '
        ]
        if 'doi' in source:
            dois = re.findall(r'\b10\.[0-9]{4,9}/[-._;()/:a-z0-9]+', text.lower())
            try:
                expected = canonical(source['doi'])
            except ValueError:
                expected = None
            if expected and any(d.rstrip('.,;') != expected for d in dois):
                mismatches.append('doi')
        if mismatches:
            findings.append(
                finding(
                    'CITATION_BIB_METADATA',
                    'major',
                    where,
                    f'Bibliography differs on {", ".join(mismatches)}.',
                    'Check abbreviations, edition, identifier and reference style against the source.',
                )
            )


def _numbers(text):
    values = set()
    for m in re.finditer(
        r'[-+]?\d+(?:[.,]\d+)?(?:\s*(?:percentage points?|percent|'
        r'จุดเปอร์เซ็นต์|เปอร์เซ็นต์|%))?',
        text,
        re.I,
    ):
        value = re.sub(r'\s+', '', m.group().lower())
        value = re.sub(r'percentagepoints?|จุดเปอร์เซ็นต์', 'pp', value)
        values.add(re.sub('percent|เปอร์เซ็นต์', '%', value))
    return values


def _conflicts(claim, quote):
    neg = r'\b(?:not|never|no|without|unlikely)\b|ไม่|มิได้'
    a, b = signature(claim), signature(quote)
    conflicts = []
    if not _numbers(claim).issubset(_numbers(quote)):
        conflicts.append('number or percentage unit')
    for key in ('DIRECTION', 'COUNTED_UNIT', 'POPULATION', 'MEASUREMENT'):
        if key in a and key in b and not set(a[key]).issubset(b[key]):
            conflicts.append(key.lower().replace('_', ' '))
    if bool(re.search(neg, claim, re.I)) != bool(re.search(neg, quote, re.I)):
        conflicts.append('negation')
    if (
        'causal' in a.get('INFERENCE', [])
        and 'association' in b.get('INFERENCE', [])
        and 'causal' not in b['INFERENCE']
    ):
        conflicts.append('causality')
    return conflicts


def _evidence(items, body, sources, texts, markers, read_bytes, findings):
    records, mapped = [], set()
    for row in items:
        obj(row, 'citation', ('source', 'line', 'marker', 'claim', 'locator', 'lines', 'quote'))
        key = ident(row.get('source'), 'citation.source')
        n = integer(row.get('line'), 'citation.line')
        claim = string(row.get('claim'), 'citation.claim')
        span = _span(row, 'citation')
        quote = string(row['quote'], 'citation.quote') if 'quote' in row else ''
        locator = string(row['locator'], 'citation.locator') if 'locator' in row else ''
        line = body[n - 1] if n <= len(body) else ''
        where = f'manuscript:L{n} -> sources.{key}'
        record = {'line': n, 'source': key, 'lines': span, 'status': 'unverified'}
        records.append(record)
        if 'marker' in row:
            marker = string(row['marker'], 'citation.marker')
            structured = set(_markers(marker))
            source = sources.get(key, {})
            author = source.get('first_author')
            year = source.get('year')
            dated = (
                author
                and year
                and contains(marker.casefold(), author.casefold())
                and re.search(rf'(?<!\d){year}[a-z]?(?!\d)', marker, re.I)
            )
            if contains(line, marker) and (
                key in structured or not structured and dated and marker not in claim
            ):
                markers[(key, n)] = None
        if not locator or not span:
            findings.append(
                finding(
                    'CITATION_LOCATOR',
                    'major',
                    where,
                    'Missing source locator or line span.',
                    'Supply the publication locator and the line range in the designated export.',
                )
            )
        if not contains(line, claim) or (key, n) not in markers:
            findings.append(
                finding(
                    'CITATION_ATTACHMENT',
                    'major',
                    where,
                    'Claim or citation marker missing at the declared manuscript line.',
                    'Locate the exact claim and its attached marker in the current revision.',
                )
            )
            continue
        mapped.add((key, n))
        if key not in sources:
            continue
        source = sources[key]
        if source['access'] not in ('full_text', 'abstract_only') or 'path' not in source:
            findings.append(
                finding(
                    'CITATION_ACCESS',
                    'major',
                    where,
                    'No corresponding passage available.',
                    'Obtain the actual passage. Metadata alone does not support a claim.',
                )
            )
            continue
        if source['access'] == 'abstract_only':
            findings.append(
                finding(
                    'CITATION_ABSTRACT',
                    'review',
                    where,
                    'Only abstract access recorded.',
                    'Restrict the claim to the abstract or inspect the full work.',
                )
            )
        text = _passage(key, span, sources, texts, read_bytes)
        quote = ' '.join(quote.split())
        if not contains(text, quote):
            findings.append(
                finding(
                    'CITATION_PASSAGE',
                    'major',
                    where,
                    'Evidence is absent at this source span.',
                    'Check the exact excerpt against up to 100 lines of the correct source export.',
                )
            )
        elif locator:
            conflicts = _conflicts(claim, quote)
            if conflicts:
                record['status'] = 'conflict'
                findings.append(
                    finding(
                        'CITATION_CONFLICT',
                        'major',
                        where,
                        f'Possible disagreement in {", ".join(conflicts)}.',
                        'Re-read the context and verify the attached claim before revising.',
                    )
                )
            elif contains(quote, ' '.join(claim.split())):
                record['status'] = 'literal_overlap'
            else:
                record['status'] = 'review_paraphrase'
                findings.append(
                    finding(
                        'CITATION_PARAPHRASE',
                        'review',
                        where,
                        'The claim is not a literal match to the selected passage.',
                        'Review paraphrase, quotation boundaries, scope, uncertainty and attribution.',
                    )
                )
    for key, n in markers:
        if key not in sources:
            findings.append(
                finding(
                    'CITATION_UNKNOWN',
                    'major',
                    f'manuscript:L{n}',
                    f'No source registered for {key}.',
                    'Resolve the marker and bibliography entry.',
                )
            )
        elif (key, n) not in mapped:
            findings.append(
                finding(
                    'CITATION_EVIDENCE',
                    'review',
                    f'manuscript:L{n}',
                    f'No claim-to-passage mapping for {key} here.',
                    'Map this use to a claim, locator and passage.',
                )
            )
    return records


def _feature(value, text):
    if value is None:
        return None
    term = string(value, 'feature value').strip().casefold()
    if term in ('not reported', 'unknown', 'n/a', 'ไม่ระบุ', 'ไม่รายงาน'):
        return None
    return term if contains(text, term) else None


def _novelty(spec, body, sources, texts, read_bytes, findings):
    spec = obj(spec, 'contribution', ('claim', 'features', 'comparators'))
    claim = string(spec.get('claim'), 'contribution.claim')
    anchored = any(contains(line, claim) for line in body)
    if not anchored:
        findings.append(
            finding(
                'NOVELTY_CLAIM',
                'major',
                'contribution.claim',
                'The registered contribution is absent from the body.',
                'Link to the exact contribution in the current revision.',
            )
        )
    if re.search(
        r'\b(?:first|only|no previous|no prior|unprecedented)\b|ครั้งแรก|รายแรก|งานแรก|ไม่เคยมี', claim.casefold()
    ):
        findings.append(
            finding(
                'NOVELTY_PRIORITY',
                'review',
                'contribution.claim',
                'Possible priority or exclusivity claim.',
                'Bound the claim to documented search coverage or specify the actual difference.',
            )
        )
    axes = obj(spec.get('features'), 'contribution.features')
    if not axes or len(axes) > 50:
        raise ValueError('contribution.features needs 1..50 comparison dimensions')
    text = claim.casefold() if anchored else ''
    ours = {string(k, 'feature name'): _feature(v, text) for k, v in axes.items()}
    matrix, seen = [], set()
    for item in rows(spec.get('comparators', []), 'comparators', 200):
        obj(item, 'comparator', ('source', 'locator', 'lines', 'features'))
        key = ident(item.get('source'), 'comparator.source')
        if key in seen:
            raise ValueError('duplicate comparator source')
        seen.add(key)
        where = f'contribution.comparators.{key}'
        fields = obj(item.get('features'), 'comparator.features', axes)
        span = _span(item, 'comparator')
        locator = string(item['locator'], 'comparator.locator') if 'locator' in item else ''
        passage = _passage(key, span, sources, texts, read_bytes).casefold()
        if not locator or sources.get(key, {}).get('access') != 'full_text':
            passage = ''
        result = {'source': key, 'lines': span, 'same': [], 'different': [], 'unknown': []}
        for axis, own in ours.items():
            other = _feature(fields.get(axis), passage)
            status = 'unknown' if not own or not other else 'same' if own == other else 'different'
            result[status].append(axis)
        matrix.append(result)
        if result['unknown']:
            findings.append(
                finding(
                    'NOVELTY_EVIDENCE',
                    'review',
                    where,
                    'One or more comparison cells lack local full-text evidence.',
                    'Check the source, feature labels and locator. Missing reporting is not a gap.',
                )
            )
        if not result['different']:
            findings.append(
                finding(
                    'NOVELTY_NO_DIFFERENCE',
                    'review',
                    where,
                    'No supported distinguishing feature in this comparison.',
                    'Document a concrete difference or describe a replication or extension.',
                )
            )
    if not matrix:
        findings.append(
            finding(
                'NOVELTY_COMPARATORS',
                'review',
                'contribution',
                'No comparison records.',
                'Inspect close prior work and record the comparison axes.',
            )
        )
    overlap = max((len(r['same']) for r in matrix), default=0)
    return {'rows': matrix, 'closest': [r['source'] for r in matrix if overlap and len(r['same']) == overlap]}


def audit(spec, read_bytes, online=False):
    obj(spec, 'literature', ('manuscript', 'sources', 'citations', 'contribution', 'venue'))
    if type(online) is not bool or not (spec.get('manuscript') or spec.get('sources')):
        raise ValueError('literature requires a manuscript export or a source register')
    if 'manuscript' not in spec and spec.keys() - {'sources'}:
        raise ValueError('provide a manuscript export for line-based checks')
    sources = index(spec.get('sources', []), 'sources')
    for source in sources.values():
        obj(source, 'source', ('id', 'title', 'first_author', 'year', 'doi', 'access', 'path', 'crossref'))
        string(source.get('title'), 'source.title')
        integer(source.get('year'), 'source.year', high=9999)
        if source.get('access') not in _ACCESS:
            raise ValueError('source.access needs full_text, abstract_only, metadata_only or unavailable')
        for field in ('first_author', 'path', 'crossref', 'doi'):
            if field in source:
                string(source[field], 'source.' + field)
    findings, texts = [], {}
    manuscript = lines(read_bytes(string(spec['manuscript'], 'manuscript'))) if 'manuscript' in spec else []
    check_citations = 'sources' in spec or 'citations' in spec or 'venue' not in spec
    body, entries, markers, start = _scan(manuscript, findings, check_citations)
    citations = _evidence(
        rows(spec.get('citations', []), 'citations', 5000),
        body,
        sources,
        texts,
        markers,
        read_bytes,
        findings,
    )
    cited = {key for key, _ in markers}
    if 'manuscript' in spec and ('sources' in spec or 'citations' in spec):
        _bibliography(entries, start, sources, cited, findings)
    novelty = (
        _novelty(spec['contribution'], body, sources, texts, read_bytes, findings)
        if 'contribution' in spec
        else None
    )
    venue = inspect(spec['venue'], read_bytes, manuscript, body, findings) if 'venue' in spec else None
    reports, attempted = registry(sources, read_bytes, online, findings)
    return {
        'findings': findings,
        'sources': reports,
        'contacted_dois': attempted,
        'cited': sorted(cited),
        'bibliography_keys': list(entries),
        'citations': citations,
        'novelty': novelty,
        'venue': venue,
        'limits': list(_LIMITS),
    }
