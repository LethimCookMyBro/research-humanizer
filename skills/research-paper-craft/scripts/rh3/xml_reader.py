"""Bound XML construction for the read-only Office and static SVG readers."""

from __future__ import annotations

import re
from xml.etree.ElementTree import TreeBuilder, XMLParser


class _BoundedTree(TreeBuilder):
    def __init__(self, max_elements, max_depth):
        super().__init__()
        self.remaining = max_elements
        self.max_depth = max_depth
        self.depth = 0

    def start(self, tag, attrs):
        self.remaining -= 1
        self.depth += 1
        if self.remaining < 0 or self.depth > self.max_depth:
            raise ValueError('XML structure exceeds the element or depth limit')
        return super().start(tag, attrs)

    def end(self, tag):
        self.depth -= 1
        return super().end(tag)

    def doctype(self, name, pubid, system):
        raise ValueError('unsupported XML declarations')


def parse_xml(text: str, *, max_elements=400_000, max_depth=512):
    # Callers enforce a byte budget and decode UTF-8 before checking for
    # declarations. Never load a DTD or expand user-defined entities.
    if '\0' in text or re.search(r'<!\s*(?:doctype|entity)', text, re.I):
        raise ValueError('unsupported XML encoding or declarations')
    parser = XMLParser(target=_BoundedTree(max_elements, max_depth))
    parser.feed(text)
    return parser.close()
