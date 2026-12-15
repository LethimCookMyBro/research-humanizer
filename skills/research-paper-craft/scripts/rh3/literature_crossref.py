"""Read designated Crossref records. Only lookup() can contact the registry."""

from __future__ import annotations

from http.client import HTTPException, HTTPSConnection
import re
import time
from urllib.parse import quote

from rh3.core import finding, load_json, obj, string
from rh3.literature_text import normal

_LIMIT = 1_048_576
_DOI = re.compile(r'10\.[0-9]{4,9}/[-._;()/:a-z0-9]+', re.ASCII)


def canonical(value):
    """Conservative allowlist for outbound lookups, not a test of DOI existence."""
    if not isinstance(value, str) or not value.isascii() or len(value) > 255:
        raise ValueError('unsupported DOI')
    doi = value.lower().removeprefix('https://doi.org/').removeprefix('doi:')
    if not _DOI.fullmatch(doi) or any(p in ('', '.', '..') for p in doi.split('/')):
        raise ValueError('unsupported DOI')
    return doi


def _work(payload):
    data = obj(load_json(payload), 'Crossref envelope')
    if data.get('status') != 'ok' or data.get('message-type') != 'work':
        raise ValueError('not a Crossref work')
    work = obj(data.get('message'), 'Crossref work')
    canonical(work.get('DOI'))
    return work


class LookupUnavailable(Exception):
    pass


def lookup(doi):
    """One public GET. No redirects, proxy auth, other destinations or fallbacks."""
    target = '/works/' + quote(canonical(doi), safe='/')
    connection = HTTPSConnection('api.crossref.org', timeout=6)
    try:
        connection.request(
            'GET', target, headers={'Accept': 'application/json', 'User-Agent': 'Research-Humanizer/3.0'}
        )
        response = connection.getresponse()
        if response.status != 200:
            raise LookupUnavailable(f'HTTP {response.status}')
        payload = response.read(_LIMIT + 1)
        if len(payload) > _LIMIT:
            raise LookupUnavailable('response exceeds 1 MiB')
        return _work(payload)
    except (HTTPException, OSError, ValueError) as exc:
        raise LookupUnavailable('network error or invalid registry record') from exc
    finally:
        connection.close()


def _years(work):
    years = set()
    for key in ('issued', 'published', 'published-online', 'published-print'):
        field = work.get(key)
        parts = field.get('date-parts') if isinstance(field, dict) else None
        if (
            isinstance(parts, list)
            and parts
            and isinstance(parts[0], list)
            and parts[0]
            and type(parts[0][0]) is int
        ):
            years.add(parts[0][0])
    return years


def _names(work):
    authors = work.get('author')
    if isinstance(authors, list) and authors and isinstance(authors[0], dict):
        return [authors[0].get('family'), authors[0].get('name')]
    return []


def _check(work, source, doi, location, findings):
    def add(code, severity, message, action):
        findings.append(finding(code, severity, location, message, action))

    if canonical(work['DOI']) != doi:
        add(
            'CITATION_METADATA',
            'major',
            'The record belongs to a different DOI.',
            'Check the source identifier before using any metadata or notice from this record.',
        )
        return 'mismatch'
    missing, mismatch = [], []
    for key, values in (('title', work.get('title')), ('year', _years(work)), ('first_author', _names(work))):
        if key not in source:
            continue
        if key != 'year':
            values = (
                {normal(x) for x in values if isinstance(x, str) and normal(x)}
                if isinstance(values, list)
                else set()
            )
        if not values:
            missing.append(key)
        elif (source[key] if key == 'year' else normal(source[key])) not in values:
            mismatch.append(key)
    if mismatch:
        add(
            'CITATION_METADATA',
            'major',
            f'Record differs in {", ".join(mismatch)}.',
            'Compare the cited edition and registry entry before changing this reference.',
        )
    notices = work.get('updated-by', [])
    types = set()
    if not isinstance(notices, list):
        missing.append('updated-by')
    else:
        for notice in notices:
            kind = notice.get('type') if isinstance(notice, dict) else None
            if isinstance(kind, str) and kind.strip():
                types.add(kind.strip().lower())
            elif 'updated-by' not in missing:
                missing.append('updated-by')
    withdrawals = {'retraction', 'withdrawal', 'partial_retraction', 'partial-retraction'}
    if types & withdrawals:
        add(
            'CITATION_RETRACTED',
            'critical',
            'A retraction or withdrawal notice targets this work.',
            'Read the notice. Do not rely on affected results as valid evidence.',
        )
    if types - withdrawals:
        add(
            'CITATION_UPDATED',
            'major',
            'A correction or other notice targets this work.',
            'Read the notice and recheck every affected claim against the relevant edition.',
        )
    if work.get('update-to'):
        add(
            'CITATION_NOTICE',
            'review',
            'This record is itself an update notice.',
            'Distinguish the notice from the work it updates.',
        )
    if missing:
        add(
            'CITATION_METADATA_PENDING',
            'review',
            f'Missing or malformed {", ".join(missing)}.',
            'Check the original publication and its notices directly.',
        )
    return 'mismatch' if mismatch else 'incomplete' if missing else 'matched'


def registry(sources, read_bytes, online, findings):
    """Check snapshots first, then optionally send unique canonical DOI strings."""
    reports, targets = {}, {}
    for key, source in sources.items():
        where = f'sources.{key}'
        row = reports[key] = {'access': source['access'], 'snapshot': 'absent', 'online': 'off'}
        try:
            doi = canonical(source.get('doi'))
        except ValueError:
            if 'doi' in source:
                findings.append(
                    finding(
                        'CITATION_DOI',
                        'major',
                        where,
                        'Unsupported DOI form.',
                        'Check the publisher identifier manually. No lookup for this entry.',
                    )
                )
            findings.append(
                finding(
                    'CITATION_METADATA_PENDING',
                    'review',
                    where,
                    'No usable DOI for this record.',
                    'Check the title, edition and notices at the original source.',
                )
            )
            continue
        if doi in targets:
            findings.append(
                finding(
                    'CITATION_DUPLICATE_DOI',
                    'minor',
                    where,
                    f'Same DOI as {targets[doi][0]}.',
                    'Reconcile duplicate bibliography keys and all their citations.',
                )
            )
        targets.setdefault(doi, []).append(key)
        if 'crossref' in source:
            payload = read_bytes(string(source['crossref'], where + '.crossref'))
            try:
                work = _work(payload)
            except ValueError:
                row['snapshot'] = 'unavailable'
                findings.append(
                    finding(
                        'CITATION_METADATA_PENDING',
                        'review',
                        where,
                        'Invalid Crossref snapshot.',
                        'Supply one complete work response from the registry.',
                    )
                )
            else:
                row['snapshot'] = _check(work, source, doi, where + '.snapshot', findings)
        elif not online:
            findings.append(
                finding(
                    'CITATION_METADATA_PENDING',
                    'review',
                    where,
                    'Registry metadata and updates not checked.',
                    'Provide a snapshot, or authorize a DOI-only lookup.',
                )
            )
    if not online:
        return reports, []
    if len(targets) > 100:
        raise ValueError('use at most 100 unique DOIs per online run')
    attempted = []
    halted = False
    for doi, keys in targets.items():
        if halted:
            for key in keys:
                reports[key]['online'] = 'skipped'
            continue
        if attempted:
            time.sleep(0.25)
        attempted.append(doi)
        try:
            work = lookup(doi)
        except LookupUnavailable as exc:
            halted = str(exc) != 'HTTP 404'
            for key in keys:
                reports[key]['online'] = 'unavailable'
                findings.append(
                    finding(
                        'CITATION_LOOKUP_UNAVAILABLE',
                        'review',
                        f'sources.{key}',
                        f'Lookup unavailable ({exc}).' + (' Further requests stopped.' if halted else ''),
                        'Use snapshots or check the DOI agency and publisher manually.',
                    )
                )
        else:
            for key in keys:
                reports[key]['online'] = _check(work, sources[key], doi, f'sources.{key}.online', findings)
    return reports, attempted
