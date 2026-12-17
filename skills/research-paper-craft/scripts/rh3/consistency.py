"""Compare repeated scalar claims and lexical signals within and across artifacts."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
import re

from rh3.core import finding, ident, index, obj, strings
from rh3.equations import number, numeric_json, unit
from rh3.semantics import CITATION, clauses, signature

AUTO = re.compile(
    r'^(?:the\s+)?([a-zก-๙][a-zก-๙ _-]{0,75}?)\s*'
    r'(?:\s(?:was|is|were|are)\s|[:=]|เท่ากับ)\s*(?=[+\d.−-])',
    re.I,
)
VALUE = re.compile(
    r'(?<![a-zA-Z0-9_.])([+−-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)'
    r'(?!\d|,\d)'
)
SUFFIX = re.compile(
    r'\s*(percentage points?|จุดร้อยละ|ร้อยละ|จุดเปอร์เซ็นต์|เปอร์เซ็นต์|percent(?:age)?|%|pp|วินาที|มิลลิวินาที|นาที|ชั่วโมง|'
    r'seconds?|minutes?|hours?|[A-Za-zµ]+(?:/[A-Za-zµ]+)?)'
)
NORMALIZE = {
    'seconds': 's',
    'second': 's',
    'วินาที': 's',
    'มิลลิวินาที': 'ms',
    'นาที': 'min',
    'minutes': 'min',
    'minute': 'min',
    'ชั่วโมง': 'h',
    'hours': 'h',
    'hour': 'h',
    'เปอร์เซ็นต์': '%',
    'percentage': '%',
    'percent': '%',
    'จุดเปอร์เซ็นต์': 'pp',
    'percentage points': 'pp',
    'percentage point': 'pp',
    'จุดร้อยละ': 'pp',
    'ร้อยละ': '%',
    **{name: 'count' for name in ('items', 'people', 'participants', 'events', 'samples', 'trials')},
}
KEYS = {'id', 'aliases', 'where', 'unit', 'expected', 'check', 'tolerance', 'required_in', 'documents'}


def _match(words):
    if not words or len(words) > 40 or any(len(word) > 160 for word in words):
        raise ValueError('supply 1..40 short literal phrases')

    def pattern(word):
        start = r'(?<![a-z0-9])' if re.match('[a-z0-9]', word, re.I) else ''
        end = r'(?![a-z0-9])' if re.search('[a-z0-9]$', word, re.I) else ''
        return start + re.escape(word) + end

    return re.compile('|'.join(pattern(w) for w in sorted(words, key=len, reverse=True)), re.I)


def _passages(docs):
    for key, doc in docs.items():
        section = ''
        for line, text in clauses(doc.text):
            if text.startswith('#'):
                section = ' / ' + text.strip('# ')[:64]
                continue
            yield key, doc.locate(line) + section, text


def _signals(text):
    sig = signature(text)
    if re.search(
        r'\b(?:not (?:statistically )?significant|non-significant|nonsignificant)\b|ไม่มีนัยสำคัญ', text, re.I
    ):
        sig['SIGNIFICANCE'] = ['non-significant']
    elif re.search(r'\b(?:statistically )?significant\b|มีนัยสำคัญ', text, re.I):
        sig['SIGNIFICANCE'] = ['significant']
    if re.search(r'\bmedian\b|มัธยฐาน', text, re.I):
        sig['ESTIMAND'] = ['median']
    elif re.search(r'\b(?:average|mean)\b|เฉลี่ย', text, re.I):
        sig['ESTIMAND'] = ['mean']
    return {
        k: v[0]
        for k, v in sig.items()
        if len(set(v)) == 1
        and k
        in {'INFERENCE', 'DIRECTION', 'COUNTED_UNIT', 'WINDOW', 'POPULATION', 'SIGNIFICANCE', 'ESTIMAND'}
    }


def _value(tail):
    tail = CITATION.sub('', tail)
    leading = re.match(r'\s*\(\s*([^()]{1,32}?)\s*\)', tail)
    prefix = None
    if leading:
        prefix = NORMALIZE.get(leading[1], leading[1])
        try:
            unit(prefix)
        except ValueError:
            return None, None, 'Unknown unit or qualifier in parentheses'
        tail = tail[leading.end() :]
    tail = tail.split('(', 1)[0]
    hits = list(VALUE.finditer(tail))
    if not hits:
        return None, None, None
    if len(hits) != 1 or re.search(
        r'[<>≤≥±]|[0-9],[0-9]|มากกว่า|น้อยกว่า|ไม่น้อย|ไม่เกิน|อย่างน้อย|'
        r'\b(?:at least|more than|fewer than|less than|up to)\b',
        tail,
        re.I,
    ):
        return None, None, 'Multiple, bounded or formatted values'
    m = hits[0]
    try:
        amount = number(m[1].replace('−', '-'), 'extracted value')
    except ValueError:
        return None, None, 'Unsupported numeric precision or exponent'
    token = SUFFIX.match(tail[m.end() :])
    if token and re.match(r'[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]', tail[m.end() + token.end() :]):
        return None, None, 'Check the superscript in this unit'
    u = NORMALIZE.get(token[1], token[1]) if token else None
    if prefix and u and prefix != u:
        return None, None, 'Conflicting leading and trailing units'
    return amount, u or prefix, None


def _convert(value, source, target):
    if not target or source == target or (not source and target in ('1', 'count')):
        return value
    if not source:
        return None
    try:
        a, left = unit(source)
        b, right = unit(target)
    except ValueError:
        return None
    if a != b:
        return None
    factor = left / right
    return value * factor.numerator / factor.denominator


def _review(name, occurrences, row, required, checks, findings):
    tolerance = number(row.get('tolerance', 0), 'tolerance')
    if tolerance < 0:
        raise ValueError('tolerance must be nonnegative')
    target = row.get('unit')
    if 'unit' in row:
        unit(target)
    expected = number(row['expected'], 'expected') if 'expected' in row else None
    check = None
    if 'check' in row:
        if expected is not None:
            raise ValueError('use a quant check or an expected value, not both')
        check = checks.get(ident(row['check'], 'check'))
        if check and check['rounded'] is not None and not isinstance(check['rounded'], list):
            target = target or check['report_unit']
            value = (
                Decimal(check['rounded_decimal'])
                if 'rounded_decimal' in check
                else number(check['rounded'], 'quant result')
            )
            expected = _convert(value, check['report_unit'], target)
        if expected is None:
            findings.append(
                finding(
                    'FACT_NO_SOURCE',
                    'major',
                    name,
                    'No comparable scalar from the linked check.',
                    'Verify the computation, output unit and check ID.',
                )
            )
    missing = required - {key for key, *_ in occurrences}
    if missing or not occurrences:
        findings.append(
            finding(
                'FACT_MISSING',
                'review',
                name,
                'No matched claim in: ' + (', '.join(sorted(missing)) or 'scope'),
                'Check the declared aliases and whether each summary needs this statement.',
            )
        )
    observations, values = [], []
    categories = defaultdict(set)
    for key, where, text, end in occurrences:
        category = _signals(text)
        if (
            check
            and check.get('op') == 'percent'
            and 'n' in check
            and category.get('COUNTED_UNIT') == 'person'
            and not check.get('participants_any_match', {}).get('same_share')
        ):
            findings.append(
                finding(
                    'FACT_DENOMINATOR',
                    'review',
                    where,
                    f'{name}: this percentage counts observations, but the sentence mentions people.',
                    'Check for one row per person or recompute using distinct eligible IDs.',
                )
            )
        for k, value in category.items():
            categories[k].add(value)
        raw, src, reason = _value(text[end:])
        measured = None
        if raw is not None:
            target = target or src or '1'
            measured = _convert(raw, src, target)
            if measured is None:
                reason = 'Incompatible or missing unit'
        if reason or (measured is None and expected is not None):
            findings.append(
                finding(
                    'FACT_AMBIGUOUS',
                    'review',
                    where,
                    f'{name}: {reason or "no single scalar"}.',
                    'Check the exact result, comparison, scope and unit manually.',
                )
            )
        if measured is not None:
            values.append(measured)
            if expected is not None and abs(measured - expected) > tolerance:
                findings.append(
                    finding(
                        'FACT_SOURCE_CONFLICT',
                        'major',
                        where,
                        f'{name}: found {measured}; source gives {expected} {target}.',
                        'Check the source, aggregation, subset and rounding before revising this artifact.',
                    )
                )
        observations.append(
            dict(
                document=key,
                location=where,
                signals=category,
                unit=src,
                value=numeric_json(raw) if raw is not None else None,
                normalized=numeric_json(measured) if measured is not None else None,
            )
        )
    locators = list(dict.fromkeys(o['location'] for o in observations))
    locations = '; '.join(locators[:20])
    if values and max(values) - min(values) > tolerance:
        findings.append(
            finding(
                'FACT_VALUE_CONFLICT',
                'major',
                locations,
                f'{name} ranges from {min(values)} to {max(values)} {target} across mentions.',
                'Reconcile the values or explicitly separate different groups, populations or periods.',
            )
        )
    for category, seen in sorted(categories.items()):
        if len(seen) > 1:
            findings.append(
                finding(
                    f'FACT_{category}_CONFLICT',
                    'review',
                    locations,
                    f'{name}: compare ' + ', '.join(sorted(seen)) + '.',
                    'Confirm these statements concern the same outcome and scope before editing.',
                )
            )
    return dict(
        id=name,
        unit=target,
        expected=numeric_json(expected) if expected is not None else None,
        observations=observations,
    )


def audit(spec, docs, quant_results=()):
    obj(spec, 'consistency', {'metrics', 'auto'})
    if type(spec.get('auto', True)) is not bool:
        raise ValueError('auto must be boolean')
    metrics = index(spec.get('metrics', []), 'metrics', 150)
    checks = {check['id']: check for check in quant_results}
    passages = list(_passages(docs))
    if len(passages) > 50000:
        raise ValueError('too many passages for comparison')
    findings, reports, assigned = [], [], set()
    for name, row in metrics.items():
        obj(row, 'metric', KEYS)
        aliases = _match(strings(row.get('aliases'), 'aliases'))
        where = _match(strings(row['where'], 'where')) if 'where' in row else None
        selected = set(strings(row.get('documents', list(docs)), 'documents'))
        required = set(strings(row.get('required_in', []), 'required_in'))
        if not selected or selected - docs.keys() or required - selected:
            raise ValueError('inconsistent document selection for metric ' + name)
        matches = []
        for idx, (key, location, text) in enumerate(passages):
            if key in selected and (where is None or where.search(text)):
                m = aliases.search(text)
                if m:
                    assigned.add(idx)
                    matches.append((key, location, text, m.end()))
        reports.append(_review(name, matches, row, required, checks, findings))
    automatic = defaultdict(list)
    if spec.get('auto', True):
        for idx, (key, location, text) in enumerate(passages):
            m = AUTO.match(text) if idx not in assigned else None
            if m:
                automatic[m[1].casefold()].append((key, location, text, m.end()))
        for name, matches in sorted(automatic.items()):
            if len(matches) > 1:
                reports.append(_review('auto:' + name, matches, {}, set(), checks, findings))
    return dict(
        findings=findings,
        metrics=reports,
        limits=[
            'Only matching labelled scalar mentions and selected language cues are compared. '
            'A possible contradiction can reflect legitimate differences in scope.'
        ],
    )
