"""One offline-first audit, independent checks, no inferred publication approval."""

from __future__ import annotations

from pathlib import Path

import audit_docx
import audit_figures
import audit_full_paper
import lint_manuscript
from rh3 import (
    automatic,
    consistency,
    evidence,
    humanize,
    incidents,
    learning,
    literature,
    quant,
    rebuttal,
    review,
    semantics,
    story,
    visual,
    voice,
)
from rh3.core import finding, load_json, obj, relative, rows, sha, string, strings
from rh3.documents import read_documents

VERSION = '3.3.0'
SECTIONS = {
    'quant',
    'visual',
    'story',
    'voice',
    'evidence',
    'rebuttal',
    'literature',
    'consistency',
    'incidents',
    'review',
    'record',
    'figures',
}
PROJECT = SECTIONS | {'schema_version', 'scope', 'documents', 'locked_terms', 'learning'}
CHECKS = SECTIONS | {'learning', 'semantics', 'lint', 'style', 'docx', 'prose_numbers'}


def project_config(spec):
    obj(spec, 'project', PROJECT)
    if type(spec.get('schema_version')) is not int or spec['schema_version'] != 1:
        raise ValueError('expected schema_version: 1')
    if not (spec.keys() & (SECTIONS | {'documents'})):
        raise ValueError('designate documents or checks')
    if 'scope' in spec:
        learning.scope(spec['scope'])
    if type(spec.get('learning', False)) is not bool:
        raise ValueError('learning must be a boolean')
    return spec


def _word(files, doc):
    report = audit_docx.audit_docx(files.path(doc.path))
    if report['source_sha256'] != sha(files(doc.path)):
        raise ValueError('document changed during the audit')
    alerts = [
        finding(
            row['code'],
            'review',
            f'{doc.id}:{row["part"]} {row["location"]}',
            row['message'],
            'Check the corresponding object and final rendering in Word.',
        )
        for row in report['findings']
    ]
    return dict(
        findings=alerts,
        inventory=report['inventory'],
        source_sha256=report['source_sha256'],
        native_word_verified=False,
        rendering_verified=False,
    )


def _figures(spec, files):
    sources = []
    for item in rows(spec.get('figures'), 'figures'):
        for source in rows(item.get('sources', []), 'figure.sources'):
            if 'path' in source:
                name = relative(source['path'])
                if name != source['path']:
                    raise ValueError('use forward slashes for figure paths')
                sources.append(name)
                files(name)
    result = audit_figures.audit(spec, files.root)
    for name in sources:
        if files.path(name).read_bytes() != files(name):
            raise ValueError('figure source changed during the audit')
    return dict(
        not_checked=result['not_checked'],
        findings=[
            finding(
                row['rule'],
                'major' if row['severity'] == 'error' else 'review',
                str(row['figure'] or 'figures'),
                row['message'],
                'Resolve the asset and provenance record.',
            )
            for row in result['findings']
        ],
    )


def _record(spec, files):
    obj(spec, 'record', {'path', 'candidate'})
    data = load_json(files(string(spec.get('path'), 'record.path')))
    candidate = sha(files(string(spec['candidate'], 'candidate'))) if 'candidate' in spec else None
    result = audit_full_paper.audit_record(data, artifact_sha256=candidate)
    return dict(
        record_status=result['record_status'],
        candidate_sha256=candidate,
        findings=[
            finding(
                row['code'], 'major', row['path'], row['message'], 'Review the corresponding handoff field.'
            )
            for row in result['findings']
        ],
    )


def _text(docs, files, locked, collect):
    incomplete = False
    for doc in docs.values():
        if any(len(line) > 32000 for line in doc.text.splitlines()):
            raise ValueError('split lines longer than 32000 characters before auditing')
        if Path(doc.path).suffix.lower() == '.docx':
            collect('docx', _word(files, doc), doc.id)
        if doc.before is not None:
            collect('semantics', semantics.compare(doc.before, doc.text, locked, doc.id), doc.id)
        rates = quant.check_text(doc.text)
        for row in rates:
            row['location'] = f'{doc.id}:{row["location"]}'
        collect('prose_numbers', dict(findings=rates), doc.id)
        if Path(doc.path).suffix.lower() in {'.csv', '.tsv', '.bib'}:
            continue
        lint = lint_manuscript.inspect_text(doc.text)
        incomplete |= lint['status'] == 'incomplete'
        alerts = []
        for row in lint['findings']:
            severity = {'required_fix': 'major', 'incomplete': 'critical'}.get(row['severity'], 'review')
            line = row['line']
            location = doc.locate(line) if 0 < line <= len(doc.locators) else doc.id
            alerts.append(
                finding(
                    row['rule'],
                    severity,
                    location,
                    row['message'],
                    'Check this passage in context; preserve exact content and notation.',
                )
            )
        collect('lint', dict(findings=alerts, status=lint['status']), doc.id)
        genre = 'proposal' if doc.role.casefold() == 'proposal' else 'paper'
        cues = humanize.inspect_style(doc.text, doc.id, genre=genre)
        collect('style', dict(findings=cues, upstream='5.0.0', genre=genre), doc.id)
    return incomplete


def run(spec, files, *, online=False, auto_model=None, sources=()):
    project_config(spec)
    scope = spec.get('scope')
    locked = strings(spec.get('locked_terms', []), 'locked_terms')
    configs = {name: files.section(spec[name], name) for name in sorted(SECTIONS & spec.keys())}
    if sources and (not auto_model or 'evidence' in configs):
        raise ValueError('use either --auto-review with source excerpts or graph bindings, not both')
    if online and 'literature' not in configs:
        raise ValueError('DOI lookup needs an explicit literature section')
    if 'voice' in configs and 'voice' in configs['voice']:
        profile = obj(configs['voice']['voice'], 'voice profile')
        if not scope or scope != profile.get('scope'):
            raise ValueError('voice scope must equal project scope')
    if spec.get('learning') and not scope:
        raise ValueError('learning requires project scope')
    docs = read_documents(spec['documents'], files) if 'documents' in spec else {}
    if not docs and (
        spec.get('learning') or {'story', 'consistency', 'voice', 'rebuttal', 'review'} & configs.keys()
    ):
        raise ValueError('selected checks require documents')
    if not docs and not configs:
        raise ValueError('no checks or documents selected')
    modules, findings, renders = {}, [], {}

    def collect(name, result, doc_id=None):
        flags = result.pop('findings')
        for row in flags:
            findings.append(dict(row, module=name))
        for output, data in result.pop('renders', {}).items():
            if output in renders:
                raise ValueError('duplicate output name')
            renders[output] = data
        result['finding_count'] = len(flags)
        if doc_id:
            modules.setdefault(name, {})[doc_id] = result
        else:
            modules[name] = result

    incomplete = _text(docs, files, locked, collect)
    if 'record' in configs:
        collect('record', _record(configs['record'], files))
        incomplete |= modules['record']['record_status'] == 'incomplete'
    if 'figures' in configs:
        collect('figures', _figures(configs['figures'], files))
    if 'quant' in configs:
        collect('quant', quant.audit(configs['quant'], files))
    if 'visual' in configs:
        collect('visual', visual.audit(configs['visual'], files))
    packet = None
    if 'evidence' in configs:
        graph = configs['evidence']
        if auto_model:
            graph = dict(graph, model_review=True)
        audit = evidence.audit(graph, files, docs)
        if auto_model:
            packet = audit['renders'].pop('model-review.json')
            audit['findings'] = [f for f in audit['findings'] if f['code'] != 'MODEL_PENDING']
        else:
            incomplete |= audit.get('model_review', {}).get('status') in ('pending', 'partial')
        collect('evidence', audit)
        renders['lineage.dot'] = modules['evidence'].pop('dot')
        renders['snapshot.json'] = modules['evidence']['snapshot']
    if docs:
        collect(
            'consistency',
            consistency.audit(
                configs.get('consistency', {}), docs, modules.get('quant', {}).get('results', [])
            ),
        )
        collect('story', story.audit(configs.get('story', {}), docs))
        collect('review', review.assess(configs.get('review', {}), docs))
    if docs or 'incidents' in configs:
        collect('incidents', incidents.audit(configs.get('incidents', {}), files, docs))
    if 'voice' in configs:
        collect('voice', voice.audit(configs['voice'], files, docs, locked_terms=locked))
    if 'rebuttal' in configs:
        collect('rebuttal', rebuttal.audit(configs['rebuttal'], files, docs))
        renders['response.txt'] = modules['rebuttal'].pop('draft')
        patch = modules['rebuttal'].pop('patch')
        if patch:
            renders['revision.diff'] = patch
    if spec.get('learning'):
        collect('learning', learning.audit(files.root, scope, docs))
    # External metadata is always last, explicit and separate from the text checks.
    if 'literature' in configs:
        collect('literature', literature.audit(configs['literature'], files, online=online))
    if auto_model:
        module = modules.setdefault('evidence', dict(finding_count=0))
        previous = module.get('model_review', {})
        summary, flags = automatic.audit(
            auto_model, docs, files, sources, packet, previous.get('unbound', ())
        )
        module['model_review'] = {**previous, **summary}
        module['finding_count'] += len(flags)
        findings.extend(dict(f, module='evidence') for f in flags)
        incomplete |= summary['status'] != 'reviewed'
    if len(findings) > 20000:
        raise ValueError('too many findings; split the audit by document or section')
    incomplete |= any(f['code'].endswith('_TRUNCATED') for f in findings)
    result = review.summarize(findings, modules, incomplete)
    report = dict(
        schema_version=1,
        version=VERSION,
        **result,
        incomplete=incomplete,
        modules=modules,
        not_checked=sorted(CHECKS - modules.keys()),
        documents={
            key: dict(path=doc.path, role=doc.role, lines=len(doc.locators)) for key, doc in docs.items()
        },
        inputs_sha256=dict(sorted(files.hashes.items())),
        outputs=sorted(renders),
        limits=[
            'Flags are candidates, not verification of truth or an acceptance forecast.',
            'Extracted text cannot establish layout, accessibility, figures or anonymization.',
            'Negative findings and material changes require author review.',
        ],
    )
    return report, renders
