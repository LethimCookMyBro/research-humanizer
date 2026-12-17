"""Private descriptive style comparison and opt-in, evidence-conservative cuts."""

from __future__ import annotations

from dataclasses import dataclass
from difflib import unified_diff
from pathlib import Path
import re
from statistics import median

from rh3.core import finding, ident, integer, obj, rows, sha, string, strings
from rh3.humanize import prose_lines
from rh3.semantics import END, compare, signature

_PLAIN = {'.md', '.markdown', '.txt'}
_WORD = re.compile(r"\d+(?:[,.]\d+)*|[^\W_]+(?:[-'’][^\W_]+)*")
_REFERENCE = re.compile(r'(?:references|bibliography|works cited|เอกสารอ้างอิง|บรรณานุกรม)\s*:?$', re.I)
_HIDDEN = re.compile(
    r'^(?:>|[-+*]\s|\||\\|!?\[|(?:fig(?:ure)?|table|eq(?:uation)?)\.?\s*\d|ภาพที่|ตารางที่)', re.I
)
_SECTION = re.compile(
    r'\b(?:abstract|results?|discussion|conclusions?|findings?|limitations?|disclosures?|'
    r'funding|conflicts?|interests?|ethics|consent|acknowledg(?:e)?ments?|appendix|availability|'
    r'contributions?|questionnaire|transcript)\b|ผลการ|วิจารณ์|สรุป|ข้อจำกัด|ทุน|จริยธรรม|ภาคผนวก',
    re.I,
)
_BODY = re.compile(
    r'(?:introduction|methods?|methodology|background|related work|บทนำ|วิธีการ|วิธีดำเนินการวิจัย)', re.I
)
_FENCES = {
    '<!--': '-->',
    '<pre>': '</pre>',
    '<code>': '</code>',
    '<blockquote>': '</blockquote>',
    r'\[': r'\]',
    r'\begin{equation}': r'\end{equation}',
    r'\begin{quote}': r'\end{quote}',
}
_CUES = {
    'passive_proxy': re.compile(
        r'\b(?:is|was|were|are|be|been|being)\s+(?:[a-z]+ed|shown|made|given|seen|'
        r'kept|run|done|read|taken|found|written|built)\b|ถูก(?!ต้อง)|ได้รับการ',
        re.I,
    ),
    'hedge': re.compile(
        r'\b(?:may|might|could|perhaps|likely|possibly|appears?|suggests?|'
        r'uncertain|approximately)\b|อาจ|น่าจะ|เป็นไปได้|มีแนวโน้ม',
        re.I,
    ),
    'transition': re.compile(
        r'^(?:however|therefore|in contrast|also|as a result|moreover|'
        r'first|finally|instead|thus)\b|^(?:อย่างไรก็ตาม|ดังนั้น|นอกจากนี้|ในทางกลับกัน)',
        re.I,
    ),
    'informal_proxy': re.compile(
        r"\b(?:gonna|pretty much|stuff|kinda|lots of)\b|"
        r"(?:n['’]t|['’](?:re|ll|ve|d|m))\b|แบบว่า|เจ๋ง|สุดๆ",
        re.I,
    ),
    'first_person': re.compile(r'\b(?:we|our|us|I|my)\b|เรา|ผู้วิจัย', re.I),
}
_SENSITIVE = re.compile(
    r"""[\d%±=×÷<>≈#@\[\]{}$^|\\:"“”‘’'_;+/*~⇒→−←()°]|\b[A-Z]{2,}\b|"""
    r'(?i:\b(?:no|not|never|without|unless|if|lack\w*|despite|except\w*|negative|positive|null|'
    r'fail\w*|problem\w*|issue\w*|version\w*|builds?|deviat\w*|differ\w*|bias\w*|assum\w*|'
    r'repeat\w*|instructions?|steps?|again|procedures?|questionnaire\w*|verbatim|transcripts?|'
    r'defin\w*|metric\w*|grant\w*|fund\w*|interest\w*|disclos\w*|consent\w*|ethic\w*|'
    r'limi\w*|result\w*|threshold\w*|effect\w*|significan\w*|confidence|protocol\w*|'
    r'lost|loss\w*|restrict\w*|preregister\w*|unavail\w*|required|must|should|would)\b)|'
    r'ไม่|หาก|แม้|ยกเว้น|สูญ|ขัดข้อง|เวอร์ชัน|รุ่น|เงื่อนไข|จำกัด|สมมติ|ผิดพลาด|ผลการ|ทุน|จริยธรรม|ยินยอม|ซ้ำ|อีกครั้ง|ขั้นตอน'
)
_LIMITS = [
    'Style rates describe selected samples. They are proxies, not authorship identification or quality scores.',
    'English lengths use regex tokens. Thai lengths count non-space code points, not segmented words.',
    'A shorter candidate still requires source, meaning, quotation and final layout review.',
]


def _units(text, language):
    return len(_WORD.findall(text)) if language == 'en' else len(re.sub(r'\s+', '', text))


def _language(text):
    return 'th' if len(re.findall('[ก-๙]', text)) > len(re.findall('[A-Za-z]', text)) else 'en'


def _unit_name(language):
    return 'word_tokens' if language == 'en' else 'nonspace_codepoints'


def _paragraphs(text):
    """Keep original offsets. Skip front matter, code, display math and reference lists."""
    block, offset, fence, protected = [], 0, None, 0
    for n, raw in enumerate(text.splitlines(keepends=True), 1):
        pos = offset
        offset += len(raw)
        content = raw.rstrip('\r\n')
        line = content.strip()
        if fence:
            if line.startswith(fence) if fence in ('~~~', chr(96) * 3, '---') else fence in line:
                fence = None
            continue
        if line.startswith(('~~~', chr(96) * 3)):
            fence = line[:3]
        elif (n == 1 and line == '---') or line == '$$':
            fence = line
        elif line.count('"') % 2:
            fence = '"'
        elif line.count('“') > line.count('”'):
            fence = '”'
        else:
            fence = next(
                (end for start, end in _FENCES.items() if line.startswith(start) and end not in line), None
            )
        heading = re.match(r'^(#{1,6})\s+(.+)', line)
        title = heading[2] if heading else line
        title = re.sub(r'^\d[.\d]*\s+', '', title)
        reference = _REFERENCE.fullmatch(title)
        plain = (
            len(title) <= 80
            and not re.search(r'[.!?]', title)
            and (_SECTION.search(title) or _BODY.fullmatch(title.rstrip(':')))
        )
        if not line or fence or heading or reference or plain:
            if block:
                yield block, bool(protected)
                block = []
            if reference:
                return
            if heading or plain:
                level = len(heading[1]) if heading else 1
                if not protected or level <= protected:
                    protected = level if _SECTION.search(title) else 0
            continue
        block.append((n, pos, content))
    if block:
        yield block, bool(protected)


def _spans(text):
    start = 0
    for match in END.finditer(text):
        if match.lastgroup == 'end' and match.group() != ';':
            segment = text[start : match.end()]
            if segment.strip():
                yield start + len(segment) - len(segment.lstrip()), match.end()
            start = match.end()
    tail = text[start:].rstrip()
    if tail.strip():
        yield start + len(tail) - len(tail.lstrip()), start + len(tail)


def _prose(text, language):
    for block, _ in _paragraphs(text):
        lines = [
            line.strip()
            for _, _, line in block
            if not line.startswith(('    ', '\t')) and not _HIDDEN.match(line.strip())
        ]
        units = lines if language == 'th' else [' '.join(lines)]
        sentences = [
            line[a:b] for line in units for a, b in _spans(line) if re.search('[a-zA-Zก-๙]', line[a:b])
        ]
        if sentences:
            yield sentences


def _distribution(values):
    return {
        'n': len(values),
        'min': min(values),
        'median': median(values),
        'mean': round(sum(values) / len(values), 2),
        'max': max(values),
    }


def _summary(paragraphs, language, terms):
    if not paragraphs:
        return None
    sentences = [item for p in paragraphs for item in p]
    lengths = [_units(item, language) for item in sentences]
    blocks = [_units(' '.join(p), language) for p in paragraphs]
    rates = {
        name: round(100 * sum(bool(pat.search(item)) for item in sentences) / len(sentences), 2)
        for name, pat in _CUES.items()
    }
    counts, total = [], sum(lengths)
    if not total:
        return None
    for term in terms:
        left = r'(?<![A-Za-z0-9])' if term[0].isascii() and term[0].isalnum() else ''
        right = r'(?![A-Za-z0-9])' if term[-1].isascii() and term[-1].isalnum() else ''
        pattern = re.compile(left + re.escape(term) + right)
        counts.append(sum(len(pattern.findall(item)) for item in sentences))
    return {
        'sentences': _distribution(lengths),
        'paragraphs': _distribution(blocks),
        'rates_per_100_sentences': rates,
        'term_counts': counts,
        'terms_per_1000_units': [round(1000 * c / total, 2) for c in counts],
    }


def _delta(current, baseline):
    return {
        'sentence_median': current['sentences']['median'] - baseline['sentences']['median'],
        'paragraph_median': current['paragraphs']['median'] - baseline['paragraphs']['median'],
        'rate_points': {
            key: round(current['rates_per_100_sentences'][key] - baseline['rates_per_100_sentences'][key], 2)
            for key in _CUES
        },
        'terms_per_1000_units': [
            round(a - b, 2)
            for a, b in zip(current['terms_per_1000_units'], baseline['terms_per_1000_units'], strict=True)
        ],
    }


def _terms(value):
    terms = strings(value, 'terms')
    if len(terms) > 50 or any(len(term) > 120 for term in terms):
        raise ValueError('use up to 50 terms of at most 120 characters each')
    return terms


def _profile(spec, read_bytes, doc, findings):
    obj(spec, 'voice', ('scope', 'samples', 'terms'))
    scope = obj(spec.get('scope'), 'scope', ('project', 'author', 'language'))
    for key in ('project', 'author'):
        ident(scope.get(key), 'scope.' + key)
    language = scope.get('language')
    if language not in ('en', 'th'):
        raise ValueError('voice.scope.language needs th or en')
    terms = _terms(spec.get('terms', []))
    samples = rows(spec.get('samples', []), 'samples', 32)
    accepted, seen, total = [], set(), 0
    current_digest = sha(doc.text.strip().replace('\r\n', '\n').encode())

    def skip(code, reason):
        findings.append(
            finding(
                'VOICE_' + code,
                'review',
                where,
                reason,
                'Use a distinct approved prose export from this author, language and project.',
            )
        )

    current = _summary(list(_prose(doc.text, language)), language, terms)
    where = doc.id
    if _language(doc.text) != language:
        skip('LANGUAGE', 'The dominant script of the selected document differs from the declared scope.')
        current = None
    elif not current:
        skip('NO_PROSE', 'No comparable prose in the selected document.')
    for i, sample in enumerate(samples):
        where = f'voice.samples[{i}]'
        obj(sample, where, ('scope', 'approved', 'path', 'sha256'))
        if sample.get('approved') is not True:
            skip('APPROVAL', 'No explicit sample approval. Not read.')
            continue
        if sample.get('scope') != scope:
            skip('SCOPE', 'Missing or different project, author or language. Not read.')
            continue
        if not current:
            continue
        path = string(sample.get('path'), 'sample.path')
        if Path(path).suffix.lower() not in _PLAIN:
            skip('FORMAT', 'Not a supported UTF-8 prose export. Not read.')
            continue
        if path == doc.path:
            skip('CURRENT', 'The active document is not an independent style sample.')
            continue
        raw = read_bytes(path)
        total += len(raw)
        if len(raw) > 1_048_576 or total > 4_194_304:
            raise ValueError('style samples exceed 1 MiB each or 4 MiB total')
        if 'sha256' in sample and sample['sha256'] != sha(raw):
            skip('DIGEST', 'Approved sample bytes changed. Excluded from the baseline.')
            continue
        text = raw.decode('utf-8-sig')
        digest = sha(text.strip().replace('\r\n', '\n').encode())
        if digest == current_digest:
            skip('CURRENT', 'The sample duplicates the active document.')
            continue
        if digest in seen:
            skip('DUPLICATE', 'The same sample was already counted.')
            continue
        blocks = list(_prose(text, language))
        if not blocks or '\0' in text:
            skip('NO_PROSE', 'No comparable prose in the selected sample.')
            continue
        if _language(text) != language:
            skip('LANGUAGE', 'Dominant sample script differs from the scoped language.')
            continue
        seen.add(digest)
        accepted.extend(blocks)
    baseline = _summary(accepted, language, terms)
    if not baseline:
        findings.append(
            finding(
                'VOICE_NO_BASELINE',
                'review',
                doc.id,
                'No eligible sample baseline.',
                'Keep the existing voice. Do not infer preferences from unapproved drafts.',
            )
        )
    elif not baseline['sentences']['min'] <= current['sentences']['median'] <= baseline['sentences']['max']:
        findings.append(
            finding(
                'VOICE_SENTENCE_LENGTH',
                'suggestion',
                doc.id,
                'Median sentence length lies outside the observed sample range.',
                'Compare like sections before changing rhythm. This range is not a target.',
            )
        )
    return {
        'length_unit': _unit_name(language),
        'samples_accepted': len(seen),
        'samples_skipped': len(samples) - len(seen),
        'baseline': baseline,
        'document': current,
        'delta': _delta(current, baseline) if baseline and current else None,
    }


@dataclass
class _Edit:
    kind: str
    line: int
    start: int
    end: int
    replacement: str
    saved: int = 0


def _protected(text, terms):
    if len(text) > 32_000 or chr(96) in text or _SENSITIVE.search(text):
        return True
    if _CUES['hedge'].search(text) or signature(text):
        return True
    lower = text.casefold()
    return any(term.casefold() in lower for term in terms)


def _edits(doc, language, terms):
    eligible = {no for no, _ in prose_lines(doc.text)}
    for block, locked in _paragraphs(doc.text):
        if locked or any(n not in eligible for n, _, _ in block):
            continue
        if _protected(' '.join(line for _, _, line in block), terms):
            continue
        prior, finish = '', 0
        for line_no, offset, line in block:
            for left, right in _spans(line):
                sentence = line[left:right]
                start = offset + left
                if (
                    sentence == prior
                    and sentence.endswith('.')
                    and _units(sentence, language) >= 3
                    and doc.text[finish:start].isspace()
                ):
                    yield _Edit('duplicate', line_no, finish, offset + right, '')
                elif language == 'en' and sentence.endswith('.'):
                    prefix = re.match(
                        r'It is (?:worth noting|important to note) that '
                        r'(?=(?:the|a|an|this|these|those|we|our|it)\b)',
                        sentence,
                    )
                    if prefix:
                        cut = prefix.end()
                        yield _Edit('preamble', line_no, start, start + cut + 1, sentence[cut].upper())
                    elif re.match(r'In order to [a-z]', sentence):
                        yield _Edit('purpose', line_no, start, start + len('In order to '), 'To ')
                elif language == 'th' and sentence.startswith('เป็นที่น่าสังเกตว่า'):
                    prefix = 'เป็นที่น่าสังเกตว่า'
                    if len(sentence[len(prefix) :].strip()) > 8:
                        yield _Edit('preamble', line_no, start, start + len(prefix), '')
                prior, finish = sentence, offset + right


def _budget(spec, language, source, key, findings):
    if not {'target_words', 'target_pages', 'target_characters'}.intersection(spec):
        raise ValueError('set a compression target in words, characters or pages')
    targets = []
    for field in ('target_words', 'target_characters'):
        if field not in spec:
            continue
        value = integer(spec[field], field)
        if (field == 'target_words') == (language == 'en'):
            targets.append(value)
        else:
            findings.append(
                finding(
                    'COMPRESSION_TOKENIZATION',
                    'review',
                    key,
                    'Length target does not match the available units.',
                    'Use target_words for English or target_characters for Thai and verify the venue count.',
                )
            )
    if 'target_pages' in spec:
        pages = integer(spec['target_pages'], 'target_pages')
        if 'current_pages' in spec:
            current = integer(spec['current_pages'], 'current_pages')
            targets.append(source * pages // current)
        else:
            findings.append(
                finding(
                    'COMPRESSION_PAGES',
                    'review',
                    key,
                    'Missing actual current page count.',
                    'Provide current_pages from the rendered file for a proportional estimate.',
                )
            )
        findings.append(
            finding(
                'COMPRESSION_LAYOUT',
                'review',
                key,
                'A proportional text budget does not predict final pagination.',
                'Re-render with the required template and inspect every page without shrinking type.',
            )
        )
    return min(targets) if targets else None


def _diff(before, after, name):
    patch = unified_diff(
        before.splitlines(True), after.splitlines(True), fromfile='a/' + name, tofile='b/' + name
    )
    return ''.join(
        line if line.endswith('\n') else line + '\n\\ No newline at end of file\n' for line in patch
    )


def _compress(spec, doc, language, terms, findings, renders):
    obj(
        spec,
        'compression',
        (
            'language',
            'protected_terms',
            'emit_candidate',
            'target_words',
            'target_characters',
            'target_pages',
            'current_pages',
        ),
    )
    declared = spec.get('language', language)
    emit = spec.get('emit_candidate', False)
    if declared not in ('en', 'th') or type(emit) is not bool:
        raise ValueError('use en or th and a boolean emit_candidate')
    terms = terms + _terms(spec.get('protected_terms', []))
    source = _units(doc.text, language)
    target = _budget(spec, language, source, doc.id, findings)
    result = {
        'status': 'suggestions',
        'source_units': source,
        'target_units': target,
        'length_unit': _unit_name(language),
        'source_sha256': sha(doc.text.encode()),
        'candidate_units': None,
        'planned_units': source,
        'suggestions': [],
    }
    if declared != language:
        result['status'] = 'withheld'
        findings.append(
            finding(
                'COMPRESSION_LANGUAGE',
                'review',
                doc.id,
                'Dominant script and requested language differ.',
                'Check the language and counting method. No candidate emitted.',
            )
        )
        return result
    if target is not None and source <= target:
        result['status'] = 'within_budget'
        return result
    edits = list(_edits(doc, language, terms))
    if len(edits) > 2000:
        raise ValueError('limit compression to a smaller section, at most 2000 proposed edits')
    for edit in edits:
        edit.saved = _units(doc.text[edit.start : edit.end], language) - _units(edit.replacement, language)
    edits.sort(key=lambda edit: (edit.kind != 'duplicate', -edit.saved, edit.start))
    selected = []
    for rank, edit in enumerate(edits, 1):
        select = target is not None and result['planned_units'] > target
        if select:
            selected.append(edit)
            result['planned_units'] -= edit.saved
        result['suggestions'].append(
            {
                'rank': rank,
                'kind': edit.kind,
                'location': doc.locate(edit.line),
                'saved_units': edit.saved,
                'selected': select,
            }
        )
    if target is not None and result['planned_units'] > target:
        findings.append(
            finding(
                'COMPRESSION_SHORTFALL',
                'review',
                doc.id,
                'Conservative cuts miss the budget.',
                'Revisit scope. Retain evidence, limitations and required disclosures.',
            )
        )
    suffix = Path(doc.path).suffix.lower()
    if emit and suffix not in _PLAIN:
        findings.append(
            finding(
                'COMPRESSION_FORMAT',
                'review',
                doc.id,
                'Only plain-text or Markdown candidates are supported.',
                'Review suggestions in the native editor. Never rebuild a formatted paper from text.',
            )
        )
        return result
    if not emit or not selected:
        return result
    parts, pos = [], 0
    for edit in sorted(selected, key=lambda item: item.start):
        parts.extend((doc.text[pos : edit.start], edit.replacement))
        pos = edit.end
    candidate = ''.join(parts) + doc.text[pos:]
    try:
        alerts = compare(doc.text, candidate, terms, key=doc.id)['findings']
    except ValueError:
        alerts = True
    if alerts or result['planned_units'] != _units(candidate, language) or not candidate.strip():
        result['status'] = 'withheld'
        findings.append(
            finding(
                'COMPRESSION_WITHHELD',
                'major',
                doc.id,
                'The proposed cut failed a preservation or length check. No candidate emitted.',
                'Inspect the original passage. Keep the source intact.',
            )
        )
        return result
    name = 'compressed.txt' if suffix == '.txt' else 'compressed.md'
    renders[name] = candidate
    renders['compression.diff'] = _diff(doc.text, candidate, name)
    result.update(
        status='candidate', candidate_units=result['planned_units'], candidate_sha256=sha(candidate.encode())
    )
    return result


def audit(spec, read_bytes, docs, *, locked_terms=None):
    obj(spec, 'voice section', ('document', 'voice', 'compression'))
    key = ident(spec.get('document'), 'voice.document')
    if key not in docs or not {'voice', 'compression'}.intersection(spec):
        raise ValueError('select an existing document and voice or compression checks')
    findings, renders = [], {}
    doc = docs[key]
    profile = compression = None
    if 'voice' in spec:
        profile = _profile(spec['voice'], read_bytes, doc, findings)
    if 'compression' in spec:
        terms = spec.get('voice', {}).get('terms', [])
        if locked_terms is not None:
            terms = terms + strings(locked_terms, 'locked_terms')
        compression = _compress(spec['compression'], doc, _language(doc.text), terms, findings, renders)
    return {
        'findings': findings,
        'voice': profile,
        'compression': compression,
        'limits': list(_LIMITS),
        'renders': renders,
    }
