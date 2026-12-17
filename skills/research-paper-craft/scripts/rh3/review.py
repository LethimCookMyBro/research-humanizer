"""Ten independent review lenses and a deterministic priority queue."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
import re

from rh3.core import SEVERITIES, finding, obj, strings
from rh3.semantics import clauses

LENSES = {
    'science': ('Would a weaker inference also explain the evidence?', ('consistency', 'semantics')),
    'methods': ('Which change in procedure or eligibility would change the comparison?', ('incidents',)),
    'statistics': ('Can the estimate and its denominator be recovered?', ('quant', 'prose_numbers')),
    'domain': ('Which term or symbol could mean something different to a specialist?', ('story',)),
    'citations': ('Does the cited passage support the exact assertion?', ('literature',)),
    'reproducibility': ('Which derived artifacts become stale when an input changes?', ('evidence',)),
    'visuals': ('Do the plotted marks, labels and captions agree with the source?', ('visual', 'figures')),
    'language': ('Which edit changes the strength or scope of a statement?', ('style', 'voice', 'learning')),
    'ethics': (
        'Are disclosures, consent, exclusions and anonymity handled for this venue?',
        ('incidents', 'literature'),
    ),
    'editor': (
        'Is every requested deliverable consistent with the venue and replies?',
        ('rebuttal', 'lint', 'record', 'docx'),
    ),
}

CAUSAL = re.compile(r'\b(?:causes?|caused|led to|resulted in|prevents?)\b|ทำให้|ส่งผลให้|เป็นสาเหตุ', re.I)
NEGATED = re.compile(r'\b(?:not|cannot|no|unclear|whether|might|could)\b|ไม่|อาจ', re.I)
ASSIGNMENT = re.compile(r'\brandomi[sz]ed\s+(?:assignment|allocation|trial)\b|สุ่มจัดกลุ่ม', re.I)
NO_ASSIGNMENT = re.compile(
    r'(?:\b(?:no|not|never|without)\s+(?:(?:conduct|use|perform|a|any|the)\s+){0,3}|'
    r'ไม่(?:ได้)?(?:ทำการ|มีการ)?\s*)$',
    re.I,
)
_PROBABILITY = (
    r'\s*([−+-]?(?:\d+(?:\.\d+)?|\.\d+))'
    r'(?:(?:e|\s*[×x*]\s*10\s*(?:\^\s*(?P<brace>\{)?|(?=[⁺⁻⁰¹²³⁴⁵⁶⁷⁸⁹])))'
    r'(?P<exp>[+−⁻⁺-]?[0-9⁰¹²³⁴⁵⁶⁷⁸⁹]{1,3})(?(brace)\}))?'
    r'(?!\.\d|[\dEe⁰¹²³⁴⁵⁶⁷⁸⁹]|\s*(?:[×x*]\s*10|%))'
)
P_VALUE = re.compile(r'(?<!\w)p\s*([<>]=?|[=≤≥])' + _PROBABILITY, re.I)
ALPHA = re.compile(r'(?<!\w)(?:alpha|α)\s*(=)' + _PROBABILITY, re.I)
THRESHOLD = re.compile(r'\balpha\b\s*(?:=|of\b|was\b|is\b|:)|α\s*(?:=|:)|%\s+level\b', re.I)
EXPONENT = str.maketrans('−⁻⁺⁰¹²³⁴⁵⁶⁷⁸⁹', '--+0123456789')
SIGNIFICANCE = re.compile(r'\b(?:non[- ]?)?significant(?:ly)?\b|(?:มี|เป็น)นัยสำคัญ(?!ทาง(?:คลินิก|ปฏิบัติ))', re.I)
NOT_SIGNIFICANT = re.compile(
    r"\b(?:not|no|without|never|failed to)\b|n[’']t\b|ไม่(?:ได้)?(?:พบ|แตกต่าง|มี|เป็น|ถึง)",
    re.I,
)
UNCLEAR = re.compile(
    r'\b(?:whether|unclear|cannot|might|could|if|clinically|practically|adjustment|correction|'
    r'bonferroni|holm|fdr)\b|[?]|หรือไม่|อาจ|ไม่สามารถ|หลังปรับ',
    re.I,
)
EQUIVALENCE = re.compile(
    r'\b(?:no (?:difference|effect)(?! (?:was )?(?:detected|observed|found))|equivalent)\b|ไม่มีผล|เท่าเทียมกัน',
    re.I,
)


def _probability(match):
    return Decimal((match[2] + 'e' + (match['exp'] or '0')).translate(EXPONENT))


def _statistics(text, location, add, threshold_mentioned):
    for _, clause in clauses(text):
        values = list(P_VALUE.finditer(clause))
        for m in values:
            p = _probability(m)
            op = m[1]
            if not 0 <= p <= 1 or (op == '<' and p == 0) or (op == '>' and p == 1):
                add(
                    'statistics',
                    'P_RANGE',
                    'critical',
                    location,
                    'Invalid probability statement.',
                    'Recover the unrounded value and verify the test and inequality.',
                )
                continue
            if len(values) != 1 or UNCLEAR.search(clause):
                continue
            declared = list(ALPHA.finditer(clause))
            # Do not import an endpoint's alpha from a different clause or override it with a default.
            if len(declared) > 1 or not declared and threshold_mentioned:
                continue
            alpha = _probability(declared[0]) if declared else Decimal('.05')
            if not 0 < alpha < 1:
                continue
            # Equality may reflect rounding or a different decision rule. Require a strict separation.
            below = op in ('=', '<', '≤', '<=') and (p < alpha or p == alpha and op == '<')
            above = op in ('=', '>', '≥', '>=') and (p > alpha or p == alpha and op == '>')
            if above and _asserted(EQUIVALENCE, clause):
                add(
                    'statistics',
                    'NULL',
                    'major',
                    location,
                    'Check whether the reported p-value is being used to claim equivalence.',
                    'Check the interval and any prespecified equivalence test. Retain the null finding.',
                )
            cues = list(SIGNIFICANCE.finditer(clause))
            if len(cues) != 1 or not (above or below):
                continue
            cue = cues[0]
            context = clause[max(0, cue.start() - 42) : cue.end()].rsplit(',', 1)[-1]
            negative = cue[0].lower().startswith('non') or NOT_SIGNIFICANT.search(context)
            if (below and negative) or (above and not negative):
                threshold = (
                    f'declared α = {alpha}' if declared else '0.05 screening reference, not a declared α'
                )
                add(
                    'statistics',
                    'P_SIGNIFICANCE',
                    'major' if declared else 'review',
                    location,
                    f'Check significance wording against {m[0]} ({threshold}).',
                    'Verify the endpoint, unrounded p-value, prespecified threshold and adjustments.',
                )


def _asserted(pattern, text, negated=NEGATED):
    for _, clause in clauses(text):
        for match in pattern.finditer(clause):
            if not negated.search(clause[max(0, match.start() - 50) : match.start()]):
                return True
    return False


FIGURE = re.compile(r'(?<![A-Za-zก-๙])(?:fig(?:ure)?\.?|รูปที่|ภาพที่)\s*(\d+)', re.I)
RULES = (
    (
        'citations',
        'AUTHORITY',
        'review',
        r'\b(?:experts say|studies show|researchers agree)\b|ผู้เชี่ยวชาญกล่าวว่า',
        'Evidence attribution is generic.',
        'Name the relevant sources and check their exact claims.',
    ),
    (
        'reproducibility',
        'ACCESS',
        'review',
        r'\bavailable (?:up)?on request\b|ขอข้อมูลได้จาก',
        'Access depends on a request.',
        'State who can obtain which artifacts, conditions and a persistent route.',
    ),
    (
        'language',
        'PROMOTION',
        'minor',
        r'\b(?:groundbreaking|revolutionary|game-changing)\b|พลิกวงการ',
        'Promotional wording.',
        'State the observed difference and scope instead.',
    ),
    (
        'editor',
        'PENDING',
        'major',
        r'\b(?:TODO|TBD|FIXME)\b|\[SOURCE REQUIRED\]|รอเติม',
        'Draft marker remains.',
        'Resolve the missing evidence or remove the unsupported claim.',
    ),
)
RULES = [
    (role, code, severity, re.compile(pattern, re.I), message, action)
    for role, code, severity, pattern, message, action in RULES
]


def assess(spec, docs):
    obj(spec, 'review', {'design', 'anonymous', 'terms_to_check'})
    design = spec.get('design', 'unspecified')
    if design not in (
        'observational',
        'descriptive',
        'experimental',
        'theoretical',
        'qualitative',
        'review',
        'mixed',
        'unspecified',
    ):
        raise ValueError('unsupported study design')
    anonymous = spec.get('anonymous', False)
    if type(anonymous) is not bool:
        raise ValueError('anonymous needs a boolean')
    terms = strings(spec.get('terms_to_check', []), 'terms_to_check')
    if len(terms) > 100:
        raise ValueError('supply up to 100 terms')
    findings = []

    def add(role, code, severity, where, message, action):
        findings.append(dict(finding('REVIEW_' + code, severity, where, message, action), lens=role))

    for doc in docs.values():
        lines = doc.text.splitlines()
        figures = Counter(FIGURE.findall(doc.text))
        threshold_mentioned = bool(THRESHOLD.search(doc.text))
        for no, text in enumerate(lines, 1):
            location = doc.locate(no)
            for role, code, severity, regex, message, action in RULES:
                if regex.search(text):
                    add(role, code, severity, location, message, action)
            if design in ('observational', 'descriptive'):
                if _asserted(CAUSAL, text):
                    add(
                        'science',
                        'CAUSAL',
                        'major',
                        location,
                        'Causal wording in a non-experimental design.',
                        'Identify the causal assumptions and analysis, or describe the association.',
                    )
                if _asserted(ASSIGNMENT, text, NO_ASSIGNMENT):
                    add(
                        'methods',
                        'DESIGN',
                        'major',
                        location,
                        'Assignment wording conflicts with the declared design.',
                        'Check the allocation protocol and distinguish selection from assignment.',
                    )
            if P_VALUE.search(text):
                _statistics(text, location, add, threshold_mentioned)
            if any(term.casefold() in text.casefold() for term in terms):
                add(
                    'domain',
                    'TERM',
                    'review',
                    location,
                    'A designated domain-sensitive term appears here.',
                    'Check its operational definition, field usage and unit of analysis.',
                )
            for fig in FIGURE.finditer(text):
                if figures[fig[1]] == 1:
                    add(
                        'visuals',
                        'FIGURE',
                        'review',
                        location,
                        'Only one mention of this figure in extracted text.',
                        'Pair each in-text callout with the correct caption and inspect the rendered page.',
                    )
            if anonymous and re.search(
                r'\b[\w.+-]{1,100}@[\w.-]{1,150}\.[A-Za-z]{2,20}\b|orcid\.org/', text, re.I
            ):
                add(
                    'ethics',
                    'IDENTITY',
                    'critical',
                    location,
                    'Possible identifier in anonymous material.',
                    'Inspect the submission copy and metadata under the applicable anonymity policy.',
                )
    return dict(
        findings=findings,
        design=design,
        anonymous=anonymous,
        limits=['Ten rule-based lenses, not independent human reviews. They do not determine acceptance.'],
    )


def _lens(item):
    if 'lens' in item:
        return item['lens']
    code = item['code']
    for prefix, role in (
        ('VENUE_', 'editor'),
        ('NOVELTY_', 'science'),
        ('INCIDENT_', 'ethics'),
        ('EQUATION_', 'domain'),
        ('TERM_', 'domain'),
        ('STORY_', 'editor'),
    ):
        if code.startswith(prefix):
            return role
    return next((name for name, (_, modules) in LENSES.items() if item.get('module') in modules), 'editor')


def summarize(findings, checked, incomplete=False):
    queue = []
    for pos, item in enumerate(sorted(findings, key=lambda f: SEVERITIES.index(f['severity'])), 1):
        queue.append(dict(item, id=f'F{pos:04d}', lens=_lens(item)))
    counts = Counter(row['severity'] for row in queue)
    risk = dict(
        highest=queue[0]['severity'] if queue else None,
        counts={level: counts[level] for level in SEVERITIES},
        blocking=[row['id'] for row in queue if row['severity'] in ('critical', 'major')],
    )
    status = (
        'incomplete'
        if incomplete
        else 'blocked'
        if risk['blocking']
        else 'needs_review'
        if queue
        else 'no_flags_in_checked_scope'
    )
    reviewers = []
    for name, (question, modules) in LENSES.items():
        ids = [row['id'] for row in queue if row['lens'] == name]
        reviewers.append(
            dict(
                lens=name,
                question=question,
                finding_ids=ids,
                evidence_modules=[m for m in modules if m in checked],
            )
        )
    return dict(status=status, risk=risk, findings=queue, reviewers=reviewers, ready_to_submit=False)
