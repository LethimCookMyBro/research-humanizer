"""Extract addressable prose, never reconstruct or edit an Office file."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

from rh3.core import ident, index, obj, string
from rh3.xml_reader import parse_xml

WORD = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
DRAW = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
PLAIN = {'.txt', '.md', '.markdown', '.tex', '.csv', '.tsv', '.bib', '.rst'}
MAX_TEXT = 1_000_000


@dataclass
class Document:
    id: str
    role: str
    path: str
    text: str
    locators: list[str]
    before: str | None = None

    def locate(self, line):
        return f'{self.id}:{self.locators[line - 1]}'


def _paragraphs(data, ns):
    root = parse_xml(data.decode('utf-8-sig'))
    # Iterative traversal avoids recursion on deeply nested markup and avoids
    # counting a text-box paragraph twice through an ancestor paragraph.
    stack = [(root, None)]
    paragraphs = []
    while stack:
        element, current = stack.pop()
        if element.tag in (WORD + 'del', WORD + 'moveFrom'):
            continue
        if element.tag == ns + 'p':
            current = []
            paragraphs.append(current)
        elif current is not None:
            if element.tag == ns + 't':
                current.append(element.text or '')
            elif element.tag in (ns + 'br', ns + 'tab', ns + 'cr'):
                current.append('\t' if element.tag == ns + 'tab' else ' ')
        stack.extend((child, current) for child in reversed(element))
    for number, words in enumerate(paragraphs, 1):
        text = ''.join(words)
        if text.strip():
            for line in text.splitlines():
                yield line, number


def _office(data, slides):
    with zipfile.ZipFile(BytesIO(data)) as book:
        parts = book.namelist()
        if len(parts) > 6000 or len(parts) != len(set(parts)):
            raise ValueError('too many or duplicate archive members')
        if slides:
            parts = sorted(
                p for p in parts if re.fullmatch(r'ppt/(slides/slide|notesSlides/notesSlide)\d+\.xml', p)
            )
        else:
            parts = ['word/document.xml']
        if sum(book.getinfo(p).file_size for p in parts) > 24 * 1024 * 1024:
            raise ValueError('expanded document exceeds 24 MiB')
        for part in parts:
            for line, number in _paragraphs(book.read(part), DRAW if slides else WORD):
                prefix = part + ' ' if slides else ''
                yield line, f'{prefix}paragraph {number}'


def _pdf(data):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError('PDF needs optional pypdf or a designated text export') from exc
    try:
        book = PdfReader(BytesIO(data), strict=True)
        if book.is_encrypted or len(book.pages) > 300:
            raise ValueError('encrypted or long PDF')
        for page_no, page in enumerate(book.pages, 1):
            text = page.extract_text()
            if not text.strip():
                raise ValueError('unreadable page')
            for line_no, line in enumerate(text.splitlines(), 1):
                yield line, f'page {page_no} line {line_no}'
    except Exception as exc:
        raise ValueError('incomplete PDF extraction; supply a checked text export') from exc


def extract(path, data):
    suffix = Path(path).suffix.lower()
    if suffix in PLAIN:
        text = data.decode('utf-8-sig')
        if text.strip() and '\0' not in text and len(text) <= MAX_TEXT:
            return text, [f'line {i + 1}' for i in range(len(text.splitlines()))]
        raise ValueError(f'{path}: blank, binary or oversized text')
    if suffix not in {'.pdf', '.pptx', '.docx'}:
        raise ValueError(f'{path}: unsupported document type')
    lines, locators = [], []
    size = 0
    try:
        source = _pdf(data) if suffix == '.pdf' else _office(data, suffix == '.pptx')
        for line, location in source:
            size += len(line) + 1
            if size > MAX_TEXT:
                raise ValueError(f'{path}: oversized extracted text')
            lines.append(line)
            locators.append(location)
    except (zipfile.BadZipFile, ET.ParseError, KeyError, RuntimeError, EOFError) as exc:
        raise ValueError(f'{path}: unsupported or corrupt Office archive') from exc
    if not lines:
        raise ValueError(f'{path}: no addressable text')
    return '\n'.join(lines), locators


def read_documents(value, read_bytes):
    found = {}
    for key, row in index(value, 'documents', 60).items():
        obj(row, 'document', {'id', 'role', 'path', 'before'})
        path = string(row.get('path'), 'document.path')
        role = ident(row.get('role'), 'document.role')
        text, labels = extract(path, read_bytes(path))
        before = None
        if 'before' in row:
            old = string(row['before'], 'document.before')
            before = extract(old, read_bytes(old))[0]
        found[key] = Document(key, role, path, text, labels, before)
    if not found:
        raise ValueError('designate at least one document')
    return found
