"""In-memory, local evidence review. Only the host can enable model access."""

from pathlib import Path

from rh3 import local_model
from rh3.core import Files, finding
from rh3.documents import extract
from rh3.humanize import prose_lines
from rh3.semantics import CITATION, NUMBER


def _passages(docs, files, paths):
    evidence = {k: d.text for k, d in docs.items() if d.role in ('source', 'evidence')}
    papers = [
        d
        for d in docs.values()
        if d.id not in evidence and Path(d.path).suffix.lower() not in ('.csv', '.tsv', '.bib')
    ]
    for i, path in enumerate(paths, 1):
        key = f's{i}'
        if key in evidence:
            raise ValueError('duplicate evidence source ID')
        evidence[key] = extract(path, files(path))[0]
    versions = {t.strip().replace('\r\n', '\n') for d in papers for t in (d.text, d.before) if t}
    if any(t.strip().replace('\r\n', '\n') in versions for t in evidence.values()):
        raise ValueError('do not use the draft or previous version as independent evidence')
    for doc in papers:
        for no, line in prose_lines(doc.text):
            if not line.lstrip().startswith(('#', '|', '\\section')):
                yield f'{doc.id}-{no}', doc.locate(no), line, evidence


def _bound(packet):
    for key, item in packet['claims'].items():
        sources = {ref: packet['sources'][ref]['text'] for ref in item['sources']}
        yield key, item['location'], item['text'], sources


def _anchors(claim, sources, location):
    # Literal mismatches are review cues only: a number can be derived or rounded.
    joined = '\n'.join(sources.values())
    for name, pattern, text, source in (
        ('CITATION', CITATION, claim, joined),
        ('NUMBER', NUMBER, CITATION.sub('', claim), CITATION.sub('', joined)),
    ):
        found = set(pattern.findall(source))
        if sources and set(pattern.findall(text)) - found:
            yield finding(
                'MODEL_' + name + '_CHECK',
                'review',
                location,
                f'A {name.lower()} in the claim is absent from the supplied excerpts.',
                'Check citation mapping, units, rounding and derivation against the original.',
            )


def audit(model, docs, files, paths, packet=None, unbound=()):
    jobs = _bound(packet) if packet is not None else _passages(docs, files, paths)
    locations = (
        {k: v['location'] for k, v in packet['sources'].items()}
        if packet is not None
        else {
            **{k: d.path for k, d in docs.items() if d.role in ('source', 'evidence')},
            **{f's{i}': path for i, path in enumerate(paths, 1)},
        }
    )
    flags, reviews = [], []
    total = 0
    failed = False
    for key, location, claim, sources in jobs:
        total += 1
        if total > 100:
            continue
        if len(claim) + sum(map(len, sources.values())) > 6000:
            flags.append(
                finding(
                    'MODEL_SCOPE',
                    'review',
                    location,
                    'Evidence and claim exceed the local context budget.',
                    'Bind specific source lines or use a smaller authorized excerpt.',
                )
            )
            continue
        flags.extend(_anchors(claim, sources, location))
        if failed:
            continue
        try:
            row = local_model.review(model, claim, sources)
        except local_model.Unavailable:
            failed = True
            flags.append(
                finding(
                    'MODEL_UNAVAILABLE',
                    'review',
                    location,
                    'Local model unavailable. Remaining model checks were skipped.',
                    'Check the installed local model or review the evidence in the host.',
                )
            )
            continue
        except ValueError:
            flags.append(
                finding(
                    'MODEL_INVALID',
                    'review',
                    location,
                    'Excerpt too long or the model response failed validation.',
                    'Check the source quote and retry with shorter excerpts.',
                )
            )
            continue
        reviews.append(
            dict(
                id=key,
                location=location,
                sources=list(sources),
                source_location=locations.get(row['source'], '—'),
                **row,
            )
        )
        if row['verdict'] != 'supported':
            flags.append(
                finding(
                    'MODEL_' + row['verdict'].upper(),
                    'major',
                    location,
                    f"Model review ({key}): {row['reason']}",
                    'Verify the evidence manually. Never silently change numbers or references.',
                )
            )
    if not total or total > 100:
        flags.append(
            finding(
                'MODEL_SCOPE',
                'review',
                'evidence',
                f'{total} eligible passages. A single review handles 1 to 100.',
                'Select a smaller section or bind claim and source lines in the evidence graph.',
            )
        )
    try:
        fresh = Files(files.root)
        stale = any(fresh(name) != files(name) for name in files.hashes)
    except (OSError, ValueError):
        stale = True
    if stale:
        reviews = []
        flags = [
            finding(
                'MODEL_STALE',
                'critical',
                'evidence',
                'An input changed during the audit. Model results discarded.',
                'Resolve the version change and run the audit again.',
            )
        ]
    incomplete = (
        not total
        or len(reviews) != total
        or bool(unbound)
        or any(r['verdict'] == 'insufficient' for r in reviews)
    )
    return dict(
        status='partial' if incomplete else 'reviewed',
        mode='local',
        model=model,
        eligible=total,
        unbound=list(unbound),
        reviews=reviews,
    ), flags
