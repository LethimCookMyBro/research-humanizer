"""Literal matching helpers shared by the publication checks."""

import re


def lines(data):
    if len(data) > 4_194_304 or b'\x00' in data:
        raise ValueError('use a UTF-8 text export of at most 4 MiB')
    text = data.decode('utf-8-sig')
    if text.count('\n') > 100_000:
        raise ValueError('text export exceeds 100000 lines')
    return text.splitlines()


def normal(text):
    return ' '.join(re.sub(r'[^\w\u0e00-\u0e7f]+', ' ', text.casefold()).split())


def contains(text, term):
    """Literal match, preventing partial ASCII tokens without assuming Thai spacing."""
    if not term or term not in text:
        return False
    if len(term) > 32_768:
        raise ValueError('use a shorter citation or phrase')
    left = r'(?<![A-Za-z0-9])' if term[0].isascii() and term[0].isalnum() else ''
    right = r'(?![A-Za-z0-9])' if term[-1].isascii() and term[-1].isalnum() else ''
    if term[0].isdigit():
        left += r'(?<!\d[.,])(?<![+−\-±/<>≤≥])'
    if term[-1].isdigit():
        right += r'(?![.,]\d|[%‰/])'
    for match in re.finditer(left + re.escape(term) + right, text):
        if term[0].isdigit():
            pos = match.start()
            while pos and text[pos - 1].isspace():
                pos -= 1
            if pos and text[pos - 1] in '+−-±/<>≤≥':
                continue
        return True
    return False
