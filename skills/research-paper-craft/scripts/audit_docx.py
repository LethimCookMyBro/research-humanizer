#!/usr/bin/env python3
"""Read-only DOCX structural preflight, not a Word renderer or a format fixer.

Findings are review candidates. Even zero findings do not approve typography,
pagination, scientific meaning, or anonymity. No manuscript excerpts are emitted.
Only transitional WordprocessingML DOCX is supported. No macros, links, or OLE
objects are executed. The complete style cascade is deliberately not simulated.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
WP = 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'
NS = {'w': W, 'm': M, 'wp': WP}
MAX_ARCHIVE = 256 * 1024 * 1024
MAX_TOTAL = 256 * 1024 * 1024
MAX_XML = 8 * 1024 * 1024
MAX_XML_TOTAL = 32 * 1024 * 1024
MAX_ENTRIES = 4096
MAX_REFERENCES = 4096
LABEL = (r'(?P<label>(?<![a-z0-9_])(?:fig(?:ure)?s?\.?|tables?\.?)'
         r'|(?:รูป|ภาพ|ตาราง)\s*ที่|(?<![\wก-๛])(?:รูป|ภาพ|ตาราง))\s*')
IDENTIFIER = (r'(?P<number>S?[0-9๐-๙]{1,4}(?:[a-z]|\([a-z]\))?|(?-i:[IVXC]{1,8}))'
              r'(?![a-z0-9๐-๙_]|\.[0-9๐-๙]|\s*[%‰])')
REFERENCE = re.compile(LABEL + IDENTIFIER, re.I)
FOLLOWING = re.compile(r'\s*(?P<join>[–—-]|ถึง|to\b|(?:,\s*)?(?:and\b|และ)|,)\s*' + IDENTIFIER, re.I)
ROMAN = tuple(tens + units for tens in ('', 'X', 'XX', 'XXX', 'XL', 'L', 'LX', 'LXX', 'LXXX', 'XC')
              for units in ('', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX')) + ('C',)
BOOKMARK_FIELD = re.compile(r'^\s*(PAGE)?REF\s+"?([^\s"\\]+)"?(?=\s|\\|$)', re.I)
THAI_DIGITS = str.maketrans('๐๑๒๓๔๕๖๗๘๙', '0123456789')


def tag(local: str) -> str:
    return '{' + W + '}' + local


def attr(element: ET.Element, name: str, default: str = '') -> str:
    return element.get(tag(name), default)


def enabled(element: ET.Element) -> bool:
    return attr(element, 'val', 'true').casefold() not in {'0', 'false', 'off'}


def digest_stream(stream) -> str:
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        digest.update(chunk)
    return digest.hexdigest()


def parse_xml(data: bytes, name: str) -> ET.Element:
    # Remove NULs only for this security scan so UTF-16 declarations cannot hide a DTD.
    upper = data.replace(b'\x00', b'').upper()
    if b'<!DOCTYPE' in upper or b'<!ENTITY' in upper:
        raise ValueError(f'DTD/entity declarations are unsupported in {name}')
    try:
        return ET.fromstring(data)
    except ET.ParseError as error:
        raise ValueError(f'Malformed XML in {name}: {error}') from error


def value(element, path, default=''):
    child = element.find(path, NS)
    return attr(child, 'val', default) if child is not None else default


def label_kind(label):
    return 'table' if label.lower().startswith(('table', 'ตาราง')) else 'figure'


def identifier(match):
    label = match['number'].translate(THAI_DIGITS)
    if label[0] in 'IVXC':
        return label if label in ROMAN else None
    label = label.lower().replace('(', '').replace(')', '')
    return label.capitalize() if label.startswith('s') else label


def is_list(match):
    label = match['label']
    return label.rstrip('.').lower().endswith('s') or not label.isascii()


def reference_key(match):
    if match is None or not (number := identifier(match)):
        return None
    if not is_list(match) and re.match(r'-[0-9๐-๙]', match.string[match.end():match.end()+2]):
        return None
    return label_kind(match['label']), number


def range_between(first, last):
    if first in ROMAN and last in ROMAN:
        low, high = ROMAN.index(first), ROMAN.index(last)
        if 0 < high - low <= 50:
            return ROMAN[low+1:high+1]
    prefix = 'S' if first.startswith('S') else ''
    if last.startswith(prefix) and first[len(prefix):].isdigit() and last[len(prefix):].isdigit():
        low, high = int(first[len(prefix):]), int(last[len(prefix):])
        if 0 < high - low <= 50:
            return [prefix + str(i) for i in range(low+1, high+1)]
    return ()


def callouts(text):
    for match in REFERENCE.finditer(text):
        key = reference_key(match)
        if not key:
            continue
        kind, previous = key
        yield key
        end = match.end()
        while more := FOLLOWING.match(text, end):
            if not is_list(match) and more['join'] not in {'–', '—'}:
                break
            current = identifier(more)
            if not current:
                break
            if more['join'].lower() in {'–', '—', '-', 'to', 'ถึง'}:
                for number in range_between(previous, current) or (None,):
                    yield kind, number
            else:
                yield kind, current
            if more['join'].lower().endswith(('and', 'และ')):
                break
            previous, end = current, more.end()


def numbering_rules(roots):
    """Only level-zero lists with an explicit figure/table label and one counter."""
    styles = {attr(s, 'styleId'): value(s, 'w:pPr/w:numPr/w:numId')
              for s in roots.get('word/styles.xml', ()) if s.tag == tag('style')}
    numbering = roots.get('word/numbering.xml', ())
    levels = {attr(a, 'abstractNumId'): a.find('w:lvl[@w:ilvl="0"]', NS)
              for a in numbering if a.tag == tag('abstractNum')}
    rules = {}
    for instance in numbering:
        if instance.tag != tag('num'):
            continue
        level = levels.get(value(instance, 'w:abstractNumId'))
        if level is None:
            continue
        match = re.fullmatch(LABEL + r'%1[.:]?\s*', value(level, 'w:lvlText'), re.I)
        fmt = value(level, 'w:numFmt')
        start = value(instance, 'w:lvlOverride[@w:ilvl="0"]/w:startOverride', value(level, 'w:start', '0'))
        if (not match or fmt not in {'decimal', 'upperRoman'} or not re.fullmatch(r'[0-9]{1,4}', start)
                or instance.find('w:lvlOverride[@w:ilvl="0"]/w:lvl', NS) is not None):
            continue
        rules[attr(instance, 'numId')] = label_kind(match['label']), fmt, int(start), value(level, 'w:pStyle')
    return styles, rules


def numbered_caption(p, style, styles, rules, counts):
    direct = value(p, 'w:pPr/w:numPr/w:numId')
    key = direct or styles.get(style)
    if key not in rules or key == '0' or value(p, 'w:pPr/w:numPr/w:ilvl', '0') != '0':
        return None
    kind, fmt, start, linked = rules[key]
    if not direct and linked != style:
        return None
    counter = start + counts[key]
    counts[key] += 1
    if fmt == 'upperRoman':
        return (kind, ROMAN[counter]) if 0 < counter < len(ROMAN) else None
    return (kind, str(counter)) if counter <= 9999 else None


def reading_nodes(root):
    skip = {tag('del'), tag('moveFrom'), tag('txbxContent'),
            '{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback'}
    pending = [root]
    while pending:
        node = pending.pop()
        if node.tag in skip:
            continue
        if node.tag == tag('r'):
            hidden = node.find('w:rPr/w:vanish', NS)
            if hidden is not None and enabled(hidden):
                continue
        yield node
        pending.extend(reversed(node))


def paragraph_content(p, visible):
    text, instructions, stack = [], [], []
    for node in p.iter():
        if node not in visible:
            continue
        if node.tag == tag('t'):
            text.append(node.text or '')
        elif node.tag in {tag('br'), tag('tab'), tag('cr')}:
            text.append(' ')
        elif node.tag == tag('fldSimple'):
            instruction = attr(node, 'instr')
            cached = ''
            if BOOKMARK_FIELD.match(instruction):
                cached = ''.join(t.text or '' for t in node.iter(tag('t')) if t in visible)
            instructions.append((instruction, cached))
        elif node.tag == tag('fldChar'):
            action = attr(node, 'fldCharType')
            if action == 'begin':
                stack.append(([], None))
            elif action == 'separate' and stack:
                stack[-1] = stack[-1][0], len(text)
            elif action == 'end' and stack:
                parts, start = stack.pop()
                instruction = ''.join(parts)
                cached = ''.join(text[start:]) if start is not None and BOOKMARK_FIELD.match(instruction) else ''
                instructions.append((instruction, cached))
        elif node.tag == tag('instrText') and stack and stack[-1][1] is None:
            stack[-1][0].append(node.text or '')
    return ''.join(text).strip(), instructions


def sequence_kind(instruction):
    if re.search(r'\\c(?=\s|$)', instruction, re.I):
        return None
    sequence = re.match(r'^\s*SEQ\s+"?([^\s"\\]+)', instruction, re.I)
    if sequence and re.fullmatch(LABEL, sequence[1], re.I):
        return label_kind(sequence[1])
    return None


def inspect_references(roots, para_id, add):
    part = 'word/document.xml'
    visible = set(reading_nodes(roots[part]))
    bookmarks = {attr(n, 'name').casefold() for n in visible if n.tag == tag('bookmarkStart')}
    styles, rules = numbering_rules(roots)
    counts = Counter()
    captions, mentions = {}, {}
    targets, cached_refs = {}, []
    report = {'part': part, 'captions': [], 'callouts': [], 'bookmark_fields': 0, 'truncated': False}

    def flag(code, index, message, key=None):
        values = {'kind': key[0], 'number': key[1]} if key else None
        add(code, part, f'paragraph[{index}]', message, values, area='cross_references')

    def limit_hit(index):
        if len(report['callouts']) + len(report['captions']) + report['bookmark_fields'] < MAX_REFERENCES:
            return False
        report['truncated'] = True
        flag('REFERENCE_SCAN_LIMIT', index, 'Reference scan stopped at its limit. Check all references manually.')
        return True

    for p, index in para_id.items():
        style = value(p, 'w:pPr/w:pStyle')
        if p not in visible or style.casefold().startswith(('toc', 'tableoffigures')):
            continue
        text, instructions = paragraph_content(p, visible)
        sequences = set()
        for instruction, cached in instructions:
            if kind := sequence_kind(instruction):
                sequences.add(kind)
            if target := BOOKMARK_FIELD.match(instruction):
                report['bookmark_fields'] += 1
                name = target[2].casefold()
                if name not in bookmarks:
                    flag('MISSING_BOOKMARK', index, 'No matching bookmark start in the checked body. Inspect the field in Word even if the cached result looks correct.')
                elif not target[1] and (key := reference_key(REFERENCE.fullmatch(cached.strip()))):
                    cached_refs.append((index, name, key))
                if limit_hit(index):
                    return report
        caption = numbered_caption(p, style, styles, rules, counts)
        source = 'numbering'
        first = REFERENCE.match(text)
        if not caption and (key := reference_key(first)):
            tail = text[first.end():]
            sequence = key[0] in sequences
            if (sequence or 'caption' in style.casefold() or not tail or
                    re.match(r'^(?:[.:：](?:\s|$)|\s+[–—-]\s+)', tail)):
                caption = key
                source = 'field' if sequence else 'text'
                text = tail
        if sequences and not caption:
            flag('CAPTION_NUMBER_REVIEW', index, 'The sequence field has no recognized caption number. Inspect the saved field result in Word.')
        if caption:
            if caption in captions:
                flag('DUPLICATE_CAPTION', index, 'Check repeated caption numbering and intentional continuations.', caption)
            captions.setdefault(caption, index)
            report['captions'].append({'kind': caption[0], 'number': caption[1], 'paragraph': index, 'source': source})
            for start in p.iter(tag('bookmarkStart')):
                if start in visible:
                    targets[attr(start, 'name').casefold()] = caption
            if limit_hit(index):
                return report
        for kind, number in callouts(text):
            if number is None:
                flag('REFERENCE_RANGE_REVIEW', index, 'Check this range manually. Only short ascending ranges are expanded.')
                continue
            if caption == (kind, number):
                continue
            mentions.setdefault((kind, number), index)
            report['callouts'].append({'kind': kind, 'number': number, 'paragraph': index})
            if limit_hit(index):
                return report

    for index, name, key in cached_refs:
        if name in targets and targets[name] != key:
            destination = captions[targets[name]]
            flag('CACHED_REFERENCE_MISMATCH', index,
                 f'Cached label differs from the caption at paragraph[{destination}]. Check the bookmark and field result in Word.', key)

    cited = set()
    for key, index in mentions.items():
        parent = (key[0], re.sub(r'[a-z]$', '', key[1]))
        if key in captions:
            cited.add(key)
        elif parent in captions:
            cited.add(parent)
        else:
            flag('CALLOUT_WITHOUT_CAPTION', index, 'No matching caption recognized. Check the target, including external or supplementary material.', key)
    for key, index in captions.items():
        if key not in cited:
            flag('CAPTION_WITHOUT_CALLOUT', index, 'No matching callout recognized in the checked body. Inspect the surrounding prose.', key)
    return report


def audit_docx(path: Path | str) -> dict:
    """Inspect bounded ZIP/XML data without writing to the input or extracting files."""
    path = Path(path)
    if path.suffix.casefold() != '.docx':
        raise ValueError('Use an unencrypted .docx file, not DOC, DOCM, PDF, or an image.')
    if path.stat().st_size > MAX_ARCHIVE:
        raise ValueError('Archive exceeds the documented 256 MiB inspection limit.')
    with path.open('rb') as stream:
        initial_hash = digest_stream(stream)
    findings = []
    inventory = {'paragraphs': 0, 'tables': 0, 'equations': 0, 'drawings': 0,
                 'field_instructions': 0, 'bookmarks': 0, 'embedded_objects': 0,
                 'revisions': 0, 'external_relationships': 0}
    fonts = set()
    spacing_settings = []
    part_hashes = {}
    roots = {}

    def add(code: str, part: str, location: str, message: str, values=None, area=None):
        row = {'code': code, 'severity': 'review', 'part': part,
               'location': location, 'message': message}
        if values is not None:
            row['values'] = values
        if area is not None:
            row['area'] = area
        findings.append(row)

    try:
        with ZipFile(path) as archive:
            infos = archive.infolist()
            names = [item.filename for item in infos]
            if len(names) != len(set(names)):
                raise ValueError('Duplicate ZIP entries make this package ambiguous.')
            if len(infos) > MAX_ENTRIES or sum(i.file_size for i in infos) > MAX_TOTAL:
                raise ValueError('Package exceeds entry or uncompressed-size limits.')
            if any(i.flag_bits & 1 for i in infos):
                raise ValueError('Encrypted ZIP entries are unsupported.')
            if not {'word/document.xml', '[Content_Types].xml'}.issubset(names):
                raise ValueError('Missing required DOCX package parts.')
            xml_total = 0
            for info in infos:
                if info.is_dir():
                    continue
                with archive.open(info) as stream:
                    part_hashes[info.filename] = digest_stream(stream)
                if not info.filename.endswith(('.xml', '.rels')):
                    continue
                xml_total += info.file_size
                if info.file_size > MAX_XML or xml_total > MAX_XML_TOTAL:
                    raise ValueError('XML exceeds the per-part or combined inspection limit.')
                roots[info.filename] = parse_xml(archive.read(info), info.filename)
    except (BadZipFile, RuntimeError) as error:
        raise ValueError(f'Cannot inspect DOCX package: {error}') from error

    if roots['word/document.xml'].tag != tag('document'):
        raise ValueError('Unsupported WordprocessingML namespace. Native Word review is required.')
    types = roots['[Content_Types].xml']
    if not any(e.get('PartName') == '/word/document.xml' and
               e.get('ContentType') == 'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml'
               for e in types):
        raise ValueError('Main document content type is unsupported or not a standard DOCX.')

    for part, root in roots.items():
        for element in root.iter():
            if element.get('TargetMode') == 'External':
                inventory['external_relationships'] += 1
        if not part.startswith('word/') or not part.endswith('.xml'):
            continue
        parent = {child: element for element in root.iter() for child in element}
        paras = list(root.iter(tag('p')))
        para_id = {p: index for index, p in enumerate(paras, 1)}
        if part == 'word/document.xml':
            references = inspect_references(roots, para_id, add)
        inventory['paragraphs'] += len(paras)
        counts = {'tbl':'tables', 'drawing':'drawings', 'instrText':'field_instructions',
                  'fldSimple':'field_instructions', 'bookmarkStart':'bookmarks',
                  'object':'embedded_objects', 'ins':'revisions', 'del':'revisions'}
        for local, key in counts.items():
            inventory[key] += sum(1 for _ in root.iter(tag(local)))
        inventory['equations'] += sum(1 for _ in root.iter('{' + M + '}oMath'))

        def location(element):
            here = element
            while here is not None:
                if here in para_id:
                    return f'paragraph[{para_id[here]}]'
                if here.tag == tag('style'):
                    return f'style[{attr(here, "styleId", "unnamed")}] definition'
                here = parent.get(here)
            return 'document or style settings'

        for p in paras:
            where = location(p)
            text = ''.join(e.text or '' for e in p.iter() if e.tag in {tag('t'), '{'+M+'}t'})
            if re.search(r' {2,}', text):
                add('REPEATED_SPACES', part, where, 'Inspect literal repeated spaces. Preserve intentional math, code, and alignment.')
            candidates = sorted(set(text) & {'¿', '□', '\ufffd'})
            if candidates:
                add('GLYPH_REVIEW', part, where, 'Possible damaged or intentional symbols. Compare original equation and fonts. Never replace automatically.',
                    [f'U+{ord(c):04X}' for c in candidates])
            breaks = [b for b in p.iter(tag('br')) if attr(b, 'type', 'textWrapping') == 'textWrapping']
            if breaks:
                jc = p.find('w:pPr/w:jc', NS)
                justified = jc is not None and attr(jc, 'val') in {'both','distribute','thaiDistribute'}
                code = 'JUSTIFIED_SOFT_BREAK' if justified else 'MANUAL_LINE_BREAK'
                add(code, part, where, 'Inspect Shift+Enter and effective alignment. A soft break can be intentional.')
            if 'Error! Reference source not found.' in text or 'Error! Bookmark not defined.' in text:
                add('FIELD_ERROR_TEXT', part, where, 'Check cross-reference targets and update permitted fields in Word.', area='cross_references')

        for element in root.iter():
            local = element.tag.removeprefix('{' + W + '}')
            where = location(element)
            container = parent.get(element)
            if local == 'spacing' and container is not None:
                if container.tag == tag('rPr') and attr(element, 'val', '0') != '0':
                    add('CHARACTER_SPACING', part, where, 'Nondefault tracking setting. Compare with the approved style.', dict(element.attrib))
                if container.tag == tag('pPr'):
                    spacing_settings.append({'part':part, 'location':where,
                                             'properties':{k.rsplit('}',1)[-1]:v for k,v in element.attrib.items()}})
                    if attr(element, 'lineRule') == 'exact':
                        add('FIXED_LINE_HEIGHT', part, where, 'Exact line height can clip tall math or combining marks. Check the saved Word view.')
                    if any(attr(element, key).startswith('-') for key in ('before','after','line')):
                        add('NEGATIVE_SPACING', part, where, 'Inspect negative paragraph spacing against the template.')
            elif local == 'w' and attr(element,'val','100') != '100':
                add('TEXT_SCALE', part, where, 'Nondefault horizontal text scale. Do not compress text merely to meet a page limit.')
            elif local == 'position' and attr(element,'val','0') != '0':
                add('BASELINE_SHIFT', part, where, 'Inspect shifted baseline. Preserve intentional scientific notation.')
            elif local == 'jc' and attr(element,'val') in {'distribute','thaiDistribute'}:
                add('DISTRIBUTED_ALIGNMENT', part, where, 'Distributed alignment may stretch characters. Confirm template and language requirements.')
            elif local == 'keepNext' and enabled(element):
                add('KEEP_WITH_NEXT', part, where, 'Review chains of kept paragraphs. A heading or caption may legitimately need this setting.')
            elif local == 'trHeight' and attr(element,'hRule') == 'exact':
                add('EXACT_ROW_HEIGHT', part, where, 'Check table text for clipping inside a fixed-height row.')
            elif local == 'cantSplit' and enabled(element):
                add('UNSPLITTABLE_ROW', part, where, 'Check whether an unsplittable row causes a gap or exceeds usable page height.')
            elif local == 'vAlign' and attr(element,'val') in {'both','distribute'}:
                add('VERTICAL_JUSTIFICATION', part, where, 'Inspect section vertical alignment and unexpected vertical gaps.')
            elif local == 'type' and container is not None and container.tag == tag('sectPr') and attr(element,'val') in {'oddPage','evenPage'}:
                add('SECTION_START', part, where, 'Odd/even section starts can create intentional blank pages. Do not delete blindly.')
            elif local == 'altChunk':
                add('ALTCHUNK', part, where, 'Imported content requires native Word review. Do not flatten the document.')
            elif local == 'object':
                add('EMBEDDED_OBJECT', part, where, 'Preserve legacy equations and OLE objects. This tool does not open them.')
            elif local == 'rFonts':
                fonts.update(v for k,v in element.attrib.items() if k.rsplit('}',1)[-1] in {'ascii','hAnsi','eastAsia','cs'})
            elif local == 'font' and attr(element,'name'):
                fonts.add(attr(element,'name'))

        for group in root.iter():
            empty_count = 0
            for child in group:
                # A required final table paragraph is not flagged on its own.
                non_properties = [e for e in child if e.tag != tag('pPr')]
                empty = child.tag == tag('p') and not non_properties and child.find('.//w:sectPr',NS) is None
                empty_count = empty_count + 1 if empty else 0
                if empty_count == 2:
                    add('BLANK_PARAGRAPH_CHAIN', part, location(child), 'Inspect repeated empty paragraphs and anchors before deleting any.')

    with path.open('rb') as stream:
        source_hash = digest_stream(stream)
    if source_hash != initial_hash:
        raise ValueError('The source changed during inspection. Re-run against a stable copy.')
    return {'schema_version': 1, 'source_file': path.name, 'source_sha256': source_hash,
            'read_only': True, 'status': 'manual_review_required',
            'native_word_verified': False, 'pagination_verified': False,
            'rendering_verified': False, 'scientific_semantics_verified': False,
            'effective_styles_resolved': False,
            'coverage': 'Explicit XML settings and text candidates, including style definitions which may be unused. No full style inheritance, table-style cascade, font availability, glyph rendering, page geometry, or equation-to-code verification.',
            'inventory': inventory, 'declared_fonts': sorted(fonts), 'cross_references': references,
            'paragraph_spacing_settings': spacing_settings,
            'part_sha256': part_hashes, 'findings': findings}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--references-only', action='store_true',
                        help='Limit findings and --fail-on-findings to references. Other checks are not a pass.')
    parser.add_argument('--fail-on-findings', action='store_true')
    args = parser.parse_args(argv)
    try:
        result = audit_docx(args.file)
    except (OSError, ValueError) as error:
        print(f'Inspection incomplete: {error}', file=sys.stderr)
        return 2
    if args.references_only:
        findings = result['findings']
        result['findings'] = [row for row in findings if row.get('area') == 'cross_references']
        result['findings_scope'] = 'cross_references'
        result['other_findings_count'] = len(findings) - len(result['findings'])
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if args.references_only:
            print(f"References only. {result['other_findings_count']} other candidate(s) not shown.")
        for row in result['findings']:
            values = row.get('values')
            label = f" {values['kind']} {values['number']}" if row.get('area') == 'cross_references' and values else ''
            print(f"{row['part']} {row['location']} {row['code']}{label} {row['message']}")
        print(f"{len(result['findings'])} review candidate(s). No files changed. Native Word and visual checks remain unperformed.")
    if result['cross_references']['truncated']:
        return 2
    return 1 if args.fail_on_findings and result['findings'] else 0


if __name__ == '__main__':
    sys.exit(main())
