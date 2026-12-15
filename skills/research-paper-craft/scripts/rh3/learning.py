"""Author-approved project rules. No profile scanning, executable rules or suppression."""

from __future__ import annotations

from difflib import SequenceMatcher
import json
import os
from pathlib import Path
import re
import tempfile

from rh3.core import finding, ident, load_json, obj, rows, string


def scope(value):
    fields = {'project', 'author', 'language'}
    obj(value, 'scope', fields)
    for field in fields:
        ident(value.get(field), field)
    if value['language'] not in ('th', 'en'):
        raise ValueError('scope.language must be th or en')
    return value


def _rule(value):
    obj(value, 'rule', {'id', 'kind', 'term', 'reason', 'replacement'})
    ident(value.get('id'))
    kind = value.get('kind')
    if kind not in ('prefer', 'preserve', 'avoid', 'require'):
        raise ValueError('use prefer, preserve, avoid or require')
    for field in ('reason', 'term'):
        if len(string(value.get(field), field)) > 400 or '\n' in value[field]:
            raise ValueError(f'use a short {field}')
    if kind == 'prefer':
        replacement = string(value.get('replacement'), 'replacement')
        if (
            len(replacement) > 400
            or '\n' in replacement
            or value['term'].strip().casefold() == replacement.strip().casefold()
        ):
            raise ValueError('supply a distinct, short replacement')
    elif value.get('replacement') is not None:
        raise ValueError('only prefer rules have a replacement')
    return value


def propose(key, before, after, reason):
    for value in (before, after):
        if len(string(value, 'example')) > 1000:
            raise ValueError('supply a short before/after example')
    left, right = before.split(), after.split()
    changes = [
        (left[i:j], right[x:y])
        for tag, i, j, x, y in SequenceMatcher(None, left, right).get_opcodes()
        if tag != 'equal'
    ]
    if len(changes) != 1 or not all(changes[0]):
        raise ValueError('supply a single replacement or author the rule explicitly')
    a, b = changes[0]
    return _rule(dict(id=key, kind='prefer', term=' '.join(a), replacement=' '.join(b), reason=reason))


def _read(path):
    if not path.exists():
        return []
    if not path.is_file() or path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError('invalid rules file')
    store = obj(load_json(path.read_bytes()), 'rule store', {'version', 'entries'})
    if type(store.get('version')) is not int or store['version'] != 1:
        raise ValueError('expected rule store version 1')
    entries = rows(store.get('entries'), 'entries')
    seen = set()
    for entry in entries:
        obj(entry, 'rule entry', {'scope', 'rule'})
        token = (tuple(sorted(scope(entry.get('scope')).items())), _rule(entry.get('rule'))['id'])
        if token in seen:
            raise ValueError('duplicate stored rule')
        seen.add(token)
    return entries


def _write(path, entries):
    rows(entries, 'entries')
    data = (json.dumps(dict(version=1, entries=entries), indent=2, ensure_ascii=False) + '\n').encode()
    if len(data) > 8 * 1024 * 1024:
        raise ValueError('rule store too large')
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        try:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
            out.close()
            os.replace(out.name, path)
        finally:
            out.close()
            Path(out.name).unlink(missing_ok=True)


def manage(root, context, action, *, rule=None, rule_id=None, approve=False):
    context = scope(context)
    root = Path(root).resolve(strict=True)
    path = root / '.research-humanizer' / 'approved-rules.json'
    if path.parent.resolve() != path.parent or path.resolve() != path or path.is_symlink():
        raise ValueError('refusing a redirected rule store')
    if action == 'list':
        return dict(scope=context, rules=[e['rule'] for e in _read(path) if e['scope'] == context])
    if action not in ('add', 'update', 'forget') or approve is not True:
        raise ValueError('rule mutations require an explicit action and --approve')
    key = ident(rule_id) if action == 'forget' else _rule(rule)['id']
    path.parent.mkdir(mode=0o700, exist_ok=True)
    lock = path.with_suffix('.lock')
    with lock.open('x'):
        pass
    try:
        entries = _read(path)
        kept = [e for e in entries if e['scope'] != context or e['rule']['id'] != key]
        exists = len(kept) != len(entries)
        if exists == (action == 'add'):
            raise ValueError('rule already exists' if exists else 'no such rule in this scope')
        if action != 'forget':
            kept.append(dict(scope=context, rule=rule))
        _write(path, kept)
    finally:
        lock.unlink()
    return dict(action=action, id=key, scope=context)


def audit(root, context, docs):
    rules = manage(root, context, 'list')['rules']
    regressions, findings = [], []
    for rule in rules:
        term, kind = rule['term'], rule['kind']
        policy = re.compile(re.escape(term), re.I if kind != 'preserve' else 0)
        remedy = rule['reason']
        if kind == 'prefer':
            remedy += ' Consider: ' + rule['replacement']
        for doc in docs.values():
            lines = [n for n, text in enumerate(doc.text.splitlines(), 1) if policy.search(text)]
            if kind == 'preserve':
                triggered = doc.before is not None and doc.before.count(term) != doc.text.count(term)
                checked = doc.before is not None
            else:
                triggered = not lines if kind == 'require' else bool(lines)
                checked = True
            regressions.append(dict(id=rule['id'], document=doc.id, triggered=triggered, checked=checked))
            if not checked:
                findings.append(
                    finding(
                        'PREFERENCE_NO_BASELINE',
                        'review',
                        doc.id,
                        'Preservation needs a before document.',
                        'Supply the designated original.',
                    )
                )
            elif triggered:
                findings.append(
                    finding(
                        'PREFERENCE_' + kind.upper(),
                        'review',
                        doc.locate(lines[0]) if lines else doc.id,
                        f'Author rule {rule["id"]} needs review.',
                        remedy,
                    )
                )
    return dict(
        findings=findings,
        regressions=regressions,
        limits=['Local preferences are literal review cues, not permission to alter evidence.'],
    )
