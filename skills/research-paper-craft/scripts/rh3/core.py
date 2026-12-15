"""Small, shared input and report contracts. No implicit file discovery."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re

SEVERITIES = ('critical', 'major', 'review', 'minor', 'suggestion')
MAX_FILE = 32 * 1024 * 1024
MAX_TOTAL = 128 * 1024 * 1024


def finding(code, severity, location, message, action):
    if severity not in SEVERITIES or not re.fullmatch('[A-Z][A-Z0-9_]*', code):
        raise ValueError('invalid finding')
    return dict(code=code, severity=severity, location=location, message=message, action=action)


def string(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{label} needs nonblank text')
    return value


def strings(value, label):
    if not isinstance(value, list) or len(value) > 10000:
        raise ValueError(f'{label} needs a list of strings (max 10000)')
    return [string(item, label) for item in value]


def ident(value, label='id'):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}', string(value, label)):
        raise ValueError(f'{label} needs a short ASCII identifier')
    return value


def obj(value, label, keys=None):
    if not isinstance(value, dict):
        raise ValueError(f'{label} needs an object')
    if keys is not None and value.keys() - set(keys):
        raise ValueError(f'{label}: unknown field(s): {", ".join(sorted(value.keys() - set(keys)))}')
    return value


def rows(value, label, limit=1000):
    if not isinstance(value, list) or len(value) > limit:
        raise ValueError(f'{label} needs a list of objects (max {limit})')
    return [obj(row, label) for row in value]


def index(value, label, limit=1000):
    by_id = {}
    for row in rows(value, label, limit):
        key = ident(row.get('id'), f'{label}.id')
        if key in by_id:
            raise ValueError(f'{label}: duplicate id {key}')
        by_id[key] = row
    return by_id


def integer(value, label, low=1, high=1_000_000):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'{label} must be an integer in {low}..{high}')
    return value


def _unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError('duplicate key in JSON')
        out[key] = value
    return out


def _finite(token):
    number = float(token)
    if not math.isfinite(number):
        raise ValueError('non-finite JSON number')
    return number


def _validate_tree(value, depth=0):
    if depth > 64:
        raise ValueError('JSON nesting exceeds 64 levels')
    if isinstance(value, dict):
        for key, item in value.items():
            key.encode('utf-8')
            _validate_tree(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _validate_tree(item, depth + 1)
    elif isinstance(value, str):
        value.encode('utf-8')


def load_json(data: bytes):
    if len(data) > 8 * 1024 * 1024:
        raise ValueError('JSON input exceeds 8 MiB')
    try:
        value = json.loads(
            data.decode('utf-8-sig'), parse_constant=_finite, parse_float=_finite, object_pairs_hook=_unique
        )
        _validate_tree(value)
        return value
    except RecursionError as exc:
        raise ValueError('JSON nesting too deep') from exc


def sha(data: bytes):
    return hashlib.sha256(data).hexdigest()


def relative(name):
    parts = string(name, 'path').replace('\\', '/').split('/')
    for part in parts:
        if (
            part in ('', '.', '..')
            or part.endswith((' ', '.'))
            or re.search(r'[:*?"<>|\x00-\x1f]', part)
            or re.fullmatch(r'(?i:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])', part.split('.')[0].rstrip())
        ):
            raise ValueError('use a plain file path inside the project, without drives or traversal')
    return '/'.join(parts)


class Files:
    """Cache exact bytes to keep every module on the same input version."""

    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError('expected a project directory')
        self._cache = {}
        self.hashes = {}
        self._size = 0

    def path(self, name):
        key = relative(name)
        path = (self.root / key).resolve(strict=True)
        if not path.is_relative_to(self.root) or not path.is_file():
            raise ValueError(f'{key}: not a regular file in this project')
        return path

    def __call__(self, name):
        key = relative(name)
        if key in self._cache:
            return self._cache[key]
        path = self.path(key)
        limit = min(MAX_FILE, MAX_TOTAL - self._size)
        if len(self._cache) >= 1000 or path.stat().st_size > limit:
            raise ValueError(f'{key}: input count or size limit exceeded')
        with path.open('rb') as stream:
            raw = stream.read(limit + 1)
        if len(raw) > limit:
            raise ValueError(f'{key}: input size limit exceeded')
        self._size += len(raw)
        self._cache[key] = raw
        self.hashes[key] = sha(raw)
        return raw

    def section(self, value, label):
        return obj(load_json(self(value)) if isinstance(value, str) else value, label)
