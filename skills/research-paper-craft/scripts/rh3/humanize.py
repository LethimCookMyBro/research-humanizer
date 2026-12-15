"""Humanizer 5 output modes with a narrow research-safe copyediting pass.

The numbered cues are independent heuristics. They neither infer authorship
nor authorize changing text; only RULES below can propose automatic edits.
"""

from __future__ import annotations

import re

from rh3.core import finding, string, strings
from rh3.semantics import compare

CUES = {
    1: (
        r'\bnot (?:only|just)\b.{1,90}\bbut\b|ไม่เพียง.{1,90}แต่',
        'Check whether both sides of the contrast carry information.',
    ),
    2: (
        r'^(?:let that sink in|that is the real win|that changes everything)\b',
        'Keep a closing line only if it adds a consequence.',
    ),
    3: (r'\bat its core\b|the deeper issue|what really matters', 'Name the mechanism or specific claim.'),
    4: (r'let[’\']s dive in|here.s the thing|ขอพาไปดู', 'Start with the subject instead of announcing it.'),
    5: (
        r'\bsome might say|don.t get me wrong|หลายคนอาจจะบอกว่า',
        'Identify the actual objection or remove the invented one.',
    ),
    6: (r'[^,]{1,50},\s*[^,]{1,50},\s+(?:and|or)\s+', 'Test whether all three elements do distinct work.'),
    7: (
        r'\b([A-Za-z]+)\b[^.!?]{0,120}[.!?]\s+\1\b[^.!?]{0,120}[.!?]\s+\1\b',
        'Check repeated starts for intentional emphasis.',
    ),
    8: (
        r'(?:—| – | -- ).{0,140}(?:—| – | -- )',
        'Show the clause relationship without flattening a deliberate pause.',
    ),
    9: (
        r'\b(?:may|might|could)\s+(?:arguably|possibly|potentially)\b|อาจเป็นไปได้ว่า',
        'Keep the actual degree of uncertainty.',
    ),
    10: (
        r'\b[\w]+-\w+\s+\w+-\w+\s+\w+-\w+',
        'Keep technical compounds; simplify only an overloaded modifier chain.',
    ),
    11: (
        r'\b(?:is|was|were|are|been)\s+[\w-]+(?:ed|en)\b',
        'Name the actor only when responsibility matters.',
    ),
    12: (
        r'\b(?:delve|intricate landscape|pivotal|utili[sz]ed|in order to)\b|เพื่อที่จะ|ทำการบันทึก',
        'Prefer a direct verb when the meaning is identical.',
    ),
    13: (
        r'\b(?:monumental shift|historic milestone|revolutioni[sz]es|unprecedented leap)\b|พลิกโฉมวงการ',
        'Match the scale of the claim to the evidence.',
    ),
    14: (
        r'\b(?:deeply|inextricably|intimately) (?:connected|linked|associated)\b',
        'Identify the measured relation without adding causality.',
    ),
    15: (
        r',\s*(?:highlighting|symbolizing|showcasing|underscoring)\b',
        'Check whether the inference follows from the observation.',
    ),
    16: (
        r'\b(?:groundbreaking|game[- ]changing|best in class|cutting-edge)\b|ล้ำสมัยที่สุด',
        'Describe a verified difference instead of a sales claim.',
    ),
    17: (
        r'\b(?:experts say|scientists agree|studies have shown)\b|ผู้เชี่ยวชาญกล่าวว่า',
        'Supply the relevant named source and locator.',
    ),
    18: (r'\b(?:serves as|stands as|boasts)\b', 'Check whether a simple predicate preserves the role.'),
    19: (r'\*\*[^*]+\*\*.*\*\*[^*]+\*\*', 'Preserve useful labels and remove only ornamental emphasis.'),
    20: (r'^#{1,6}\s+.*[★✨🚀🔥🌟💡]', 'Use a heading that describes the section.'),
    21: (r'[“”‘’]', 'Check quotation style against the venue. Never normalize exact quotations.'),
    22: (
        r'\b(?:great question|i hope this helps|happy to help)\b|หวังว่าจะเป็นประโยชน์',
        'Check for conversational residue outside correspondence.',
    ),
    23: (
        r'\b(?:my training data|my knowledge cutoff|as an ai)\b|ในฐานะโมเดลภาษา',
        'Keep real search dates and evidence limitations, not model commentary.',
    ),
    25: (
        r'\b(?:the table below compares|this paragraph will|was added to replace)\b',
        'State the finding; retain necessary cross-references.',
    ),
    26: (r'\bas you already know\b|อย่างที่ทุกคนทราบกันดี', 'Retain definitions that this readership needs.'),
}
PATTERNS = {n: re.compile(pattern, re.I) for n, (pattern, _) in CUES.items()}
RULES = (
    (re.compile(r'\b[Ii]n order to\b'), lambda m: 'To' if m[0][0].isupper() else 'to'),
    (re.compile(r'\butili[sz]ed\b'), lambda m: 'used'),
    (re.compile('เพื่อที่จะ'), lambda m: 'เพื่อ'),
    (re.compile('ทำการบันทึก'), lambda m: 'บันทึก'),
)
MARKUP = re.compile(r'^\s*(?:#|>|[-*+] |\||\d+[.)]| {4})|[`"“”‘’$\\/<>{}\[\]|=_*~@:\d]|(?<!\w)\'|\'(?!\w)')
HEADING = re.compile(r'^#{1,6}\s+(.+)$')
SETEXT = re.compile(r'\s*(?:={2,}|-{2,})\s*')
START = re.compile(r'''\\begin\{[a-zA-Z*]+\}|\\\[|\\\(|<!--|`+|\$\$?|"|“|‘|(?<!\w)'(?=\S)''')
END = {'\\[': '\\]', '\\(': '\\)', '<!--': '-->', '“': '”', '‘': '’'}


def _region(line, closing):
    pos = 0
    while pos < len(line):
        if closing:
            if closing == "'":
                end = re.search(r"'(?!\w)", line[pos:])
                if not end:
                    return closing
                pos += end.end()
            else:
                end = line.find(closing, pos)
                if end < 0:
                    return closing
                pos = end + len(closing)
            closing = None
        else:
            start = START.search(line, pos)
            if not start:
                break
            token = start.group()
            closing = END.get(token, token.replace('\\begin', '\\end'))
            pos = start.end()
    return closing


def _lines(text):
    front = references = False
    fence = closing = None
    content = text.splitlines()
    for no, line in enumerate(content, 1):
        stripped = line.strip()
        if no == 1 and stripped == '---':
            front = True
            continue
        if front:
            front = stripped not in ('---', '...')
            continue
        if fence:
            if re.fullmatch(re.escape(fence[0]) + '{' + str(len(fence)) + ',}', stripped):
                fence = None
            continue
        start = re.match(r'^(`{3,}|~{3,})', stripped)
        if start:
            fence = start[1]
            continue
        underlined = no < len(content) and SETEXT.fullmatch(content[no])
        if HEADING.match(stripped) or underlined:
            references = stripped.lstrip('# ').casefold() in ('references', 'bibliography', 'เอกสารอ้างอิง')
        if underlined or references or line.startswith(('    ', '\t')) or stripped.startswith('>'):
            continue
        inside = bool(closing)
        closing = _region(line, closing)
        if not inside and not closing and stripped:
            yield no, line


def inspect_style(text, key='prose'):
    alerts = []
    title = ''
    for no, line in _lines(text):
        if len(line) > 32000:
            raise ValueError('split very long prose lines before style review')
        location = f'{key}:line {no}'
        if title and line.casefold().startswith(title):
            alerts.append(
                finding(
                    'VOICE_V5_24',
                    'suggestion',
                    location,
                    'The opening repeats the heading.',
                    'Check what the first sentence adds.',
                )
            )
        heading = HEADING.match(line)
        title = heading[1].casefold() if heading else ''
        for number, pattern in PATTERNS.items():
            if pattern.search(line):
                alerts.append(
                    finding(
                        f'VOICE_V5_{number:02}',
                        'suggestion',
                        location,
                        'Reader and voice check.',
                        CUES[number][1],
                    )
                )
    return alerts


def _propose(text, locked):
    lines, changed = text.splitlines(keepends=True), []
    for no, line in _lines(text):
        if MARKUP.search(line) or any(term in line for term in locked):
            continue
        proposed = line
        for pattern, replace in RULES:
            proposed = pattern.sub(replace, proposed)
        if proposed != line and not compare(line, proposed, locked)['findings']:
            lines[no - 1] = proposed + lines[no - 1][len(line) :]
            changed.append(no)
    result = ''.join(lines)
    if changed and compare(text, result, locked)['findings']:
        return text, []
    return result, changed


def edit(text, mode='clean', candidate=None, locked_terms=()):
    string(text, 'prose')
    if mode not in ('clean', 'edits', 'review'):
        raise ValueError('choose clean, edits or review')
    locked = strings(list(locked_terms), 'locked_terms')
    if candidate is not None and mode != 'review':
        raise ValueError('external candidates require review mode')
    if mode == 'review':
        findings = inspect_style(text if candidate is None else candidate)
        if candidate is not None:
            findings += compare(text, candidate, locked)['findings']
        output = '\n'.join(f'{f["location"]}: {f["code"]} — {f["action"]}' for f in findings)
        return dict(
            output=output or 'No cues in checked scope. Meaning still needs review.',
            changed_lines=[],
            findings=findings,
        )
    result, changed = _propose(text, locked)
    output = result
    if mode == 'edits':
        notes = [f'line {n}: shortened wording without changing protected items.' for n in changed]
        output = result.rstrip('\r\n') + '\n\n' + ('\n'.join(notes) or 'No edits needed.')
    return dict(output=output, changed_lines=changed, findings=inspect_style(result))
