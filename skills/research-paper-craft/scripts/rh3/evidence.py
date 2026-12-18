"""Trace declared dependencies and invalidate downstream statements on change."""

from __future__ import annotations

from collections import defaultdict
import json
import re

from rh3.core import finding, ident, index, integer, load_json, obj, sha, string, strings
from rh3.literature_text import contains

SOURCES = {'raw', 'literature', 'observation', 'protocol', 'proof', 'record'}
KINDS = SOURCES | {
    'code',
    'derived',
    'figure',
    'table',
    'claim',
    'discussion',
    'abstract',
    'conclusion',
    'slide',
    'supplement',
    'response',
    'equation',
}
KEYS = {'id', 'kind', 'path', 'sha256', 'document', 'line', 'contains', 'depends_on', 'method'}


def _digest(value):
    if not re.fullmatch('[a-fA-F0-9]{64}', string(value, 'sha256')):
        raise ValueError('expected 64 hexadecimal characters')
    return value.lower()


def _binding(row, docs, read_bytes, lines):
    if 'path' in row and 'document' in row:
        raise ValueError('bind a node to one document or path')
    digest, ok, file_id = None, True, None
    if 'document' in row:
        key = ident(row['document'], 'document')
        if key not in docs:
            return None, False, None
        if key not in lines:
            lines[key] = docs[key].text.splitlines()
        number = integer(row.get('line'), 'node.line')
        if number > len(lines[key]):
            return None, False, None
        value = lines[key][number - 1]
        ok = bool(value.strip())
        if 'contains' in row:
            ok = contains(value, string(row['contains'], 'contains')) and ok
        digest = sha(value.encode('utf-8'))
    elif 'line' in row or 'contains' in row:
        raise ValueError('node line and contains require a document')
    elif 'path' in row:
        data = read_bytes(string(row['path'], 'node.path'))
        digest, ok = sha(data), bool(data.strip())
        if docs and row['kind'] in SOURCES:
            file_id = _identity(data)
    elif row['kind'] in SOURCES | {'code'}:
        ok = False
    return digest, ok, file_id


def _snapshot(rows):
    obj(rows, 'previous', {'version', 'nodes'})
    if type(rows.get('version')) is not int or rows['version'] != 1:
        raise ValueError('expected version 1 evidence snapshot')
    nodes = obj(rows.get('nodes'), 'previous.nodes')
    if len(nodes) > 500:
        raise ValueError('too many snapshot nodes')
    for key, row in nodes.items():
        ident(key)
        obj(row, 'previous node', {'fingerprint', 'depends_on'})
        _digest(row.get('fingerprint'))
        _edges(row)
    return nodes


def _edges(row):
    links = [ident(name) for name in strings(row.get('depends_on', []), 'depends_on')]
    if len(set(links)) != len(links) or len(links) > 100:
        raise ValueError('use distinct parent IDs, max 100 per node')
    return sorted(links)


def _reach(start, edges):
    pending = [start]
    walked = set()
    while pending:
        for key in edges.get(pending.pop(), ()):
            if key not in walked:
                pending.append(key)
                walked.add(key)
    return walked


def _identity(data):
    return sha(data.removeprefix(b'\xef\xbb\xbf').strip().replace(b'\r\n', b'\n'))


def audit(spec, read_bytes, docs):
    obj(spec, 'evidence', {'nodes', 'changed', 'previous'})
    nodes = index(spec.get('nodes'), 'nodes', 500)
    if not nodes:
        raise ValueError('empty evidence graph')
    previous = {}
    if 'previous' in spec:
        raw = spec['previous']
        previous = _snapshot(load_json(read_bytes(raw)) if isinstance(raw, str) else raw)
    changed = {ident(name) for name in strings(spec.get('changed', []), 'changed')}
    if changed - nodes.keys() - previous.keys():
        raise ValueError('unknown ID in changed')
    snapshot, actual, lines, parents = {}, {}, {}, {}
    children = defaultdict(set)
    alerts, dot = [], ['digraph lineage {']
    # Compare content, not IDs: a copied draft can have a different name and line endings.
    current = {key: _identity(doc.text.encode()) for key, doc in docs.items()}
    before = {key: _identity(doc.before.encode()) for key, doc in docs.items() if doc.before is not None}
    valid_sources = {}
    for key, row in nodes.items():
        obj(row, 'evidence node', KEYS)
        kind = ident(row.get('kind'), 'kind')
        if kind not in KINDS:
            raise ValueError('unsupported evidence kind')
        if 'method' in row:
            string(row['method'], 'method')
        expected = _digest(row['sha256']) if 'sha256' in row else None
        digest, bound, file_id = _binding(row, docs, read_bytes, lines)
        if digest:
            actual[key] = digest
        if not bound:
            alerts.append(
                finding(
                    'EVIDENCE_LOCATOR',
                    'critical',
                    key,
                    'Missing or stale evidence anchor.',
                    'Supply the actual source or correct the designated line and excerpt.',
                )
            )
            changed.add(key)
        elif expected and digest != expected:
            alerts.append(
                finding(
                    'EVIDENCE_HASH',
                    'critical',
                    key,
                    'Input does not match its recorded SHA-256.',
                    'Identify the approved version and rerun downstream checks.',
                )
            )
            changed.add(key)
        elif kind in SOURCES:
            valid_sources[key] = current[row['document']] if 'document' in row else file_id
        dot.append(f'  "{key}" [label="{key} ({kind})"];')
        parents[key] = _edges(row)
        for parent in parents[key]:
            dot.append(f'  "{parent}" -> "{key}";')
            children[parent].add(key)
            if parent not in nodes:
                alerts.append(
                    finding(
                        'EVIDENCE_MISSING_LINK',
                        'critical',
                        key,
                        f'Unknown input: {parent}.',
                        'Add or correct the referenced evidence node.',
                    )
                )
                changed.add(key)
        record = {**row, 'depends_on': parents[key], 'actual': digest}
        snapshot[key] = dict(
            fingerprint=sha(json.dumps(record, sort_keys=True).encode()), depends_on=parents[key]
        )
        if kind == 'derived' and 'method' not in row:
            alerts.append(
                finding(
                    'EVIDENCE_METHOD',
                    'major',
                    key,
                    'Transformation has no named method.',
                    'Record the actual aggregation or transformation, including its denominator.',
                )
            )
    ancestors = {}
    for key, row in nodes.items():
        path = _reach(key, parents)
        if key in path:
            changed.add(key)
            alerts.append(
                finding(
                    'EVIDENCE_CYCLE',
                    'critical',
                    key,
                    'Circular support.',
                    'Replace the circular dependency with independent source evidence.',
                )
            )
        ancestors[key] = sorted(path - {key})
        if row['kind'] in SOURCES | {'code'}:
            continue
        refs = path & valid_sources.keys()
        if not refs:
            alerts.append(
                finding(
                    'EVIDENCE_UNBACKED',
                    'critical',
                    key,
                    'No trace to a bound source.',
                    'Link actual observations, proof or literature. Code alone is not an observation.',
                )
            )
        doc = row.get('document')
        if doc in current and any(
            valid_sources[ref] == before.get(doc)
            or (valid_sources[ref] == current[doc] and nodes[ref].get('line', row['line']) == row['line'])
            for ref in refs
        ):
            changed.add(key)
            alerts.append(
                finding(
                    'EVIDENCE_SELF_SUPPORT',
                    'critical',
                    key,
                    'Evidence points to the same statement or an earlier draft.',
                    'Link a distinct source line or the original evidence, not a copy of the draft.',
                )
            )
    if 'previous' in spec:
        changed.update(k for k in previous.keys() | snapshot.keys() if previous.get(k) != snapshot.get(k))
        for key, old in previous.items():
            for name in old['depends_on']:
                children[name].add(key)
    impact = {}
    for key in sorted(changed):
        dependents = sorted((_reach(key, children) & nodes.keys()) - {key})
        impact[key] = dependents
        alerts.append(
            finding(
                'IMPACT_RECHECK',
                'review',
                key,
                f'{len(dependents)} dependent items need review.',
                'Check the changed source and refresh: ' + (', '.join(dependents) or key),
            )
        )
    return dict(
        findings=alerts,
        ancestors=ancestors,
        impact=impact,
        hashes=actual,
        snapshot=dict(version=1, nodes=snapshot),
        dot='\n'.join([*dot, '}', '']),
        limits=['Edges are declared dependencies, not proof of support. No supplied code is executed.'],
    )
