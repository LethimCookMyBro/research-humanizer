"""Portable, local-only review dossier. Never replace an existing directory."""

from __future__ import annotations

import base64
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
from string import Template

from rh3.core import SEVERITIES, relative

TEMPLATE = Path(__file__).resolve().parents[2] / 'assets/review-dashboard.html'
NAMES_TH = {
    'critical': 'เร่งด่วน',
    'major': 'สำคัญ',
    'minor': 'จุดเล็ก',
    'suggestion': 'ข้อเสนอ',
    'review': 'ทบทวน',
}
STATUS_TH = {
    'blocked': 'มีจุดที่ต้องแก้',
    'incomplete': 'ตรวจไม่ครบ',
    'needs_review': 'รอตรวจทาน',
    'no_flags_in_checked_scope': 'ไม่พบสัญญาณในขอบเขตที่ตรวจ',
}
LENSES_TH = {
    'science': ('ข้อสรุป', 'หลักฐานนี้อธิบายได้ด้วยข้อสรุปที่แคบกว่านี้หรือไม่'),
    'methods': ('วิธีวิจัย', 'หากขั้นตอนหรือเกณฑ์คัดเลือกเปลี่ยนไป ผลการเปรียบเทียบจะเปลี่ยนหรือไม่'),
    'statistics': ('สถิติ', 'คำนวณค่าประมาณและตรวจสอบตัวหารจากข้อมูลต้นทางได้หรือไม่'),
    'domain': ('ศัพท์เฉพาะ', 'มีคำหรือสัญลักษณ์ใดที่ผู้เชี่ยวชาญในสาขาอาจเข้าใจต่างออกไป'),
    'citations': ('การอ้างอิง', 'ข้อความในแหล่งอ้างอิงรองรับข้อกล่าวอ้างนี้ตรงจุดหรือไม่'),
    'reproducibility': ('การทำซ้ำ', 'เมื่อข้อมูลต้นทางเปลี่ยน ต้องคำนวณหรือสร้างผลลัพธ์ใดใหม่บ้าง'),
    'visuals': ('ภาพและกราฟ', 'จุดข้อมูล ป้ายกำกับ และคำบรรยายตรงกับข้อมูลต้นทางหรือไม่'),
    'language': ('สำนวน', 'การแก้ถ้อยคำจุดใดเปลี่ยนน้ำหนักหรือขอบเขตของข้อสรุป'),
    'ethics': ('จริยธรรม', 'การเปิดเผยข้อมูล ความยินยอม การคัดออก และการปกปิดตัวตนตรงตามเกณฑ์หรือไม่'),
    'editor': ('บรรณาธิการ', 'เอกสารทุกชิ้นสอดคล้องกับเกณฑ์การส่งและคำตอบผู้ประเมินหรือไม่'),
}


def encode(value):
    return json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n'


def write_new(folder, payload):
    folder = Path(folder)
    encoded = {}
    for name, value in payload.items():
        if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}', relative(name)):
            raise ValueError('unsafe output name')
        if name.lower() in encoded:
            raise ValueError('duplicate output name')
        data = value if isinstance(value, str) else encode(value)
        encoded[name.lower()] = (name, data.encode('utf-8'))
    folder.mkdir(mode=0o700)
    created = []
    try:
        for name, data in encoded.values():
            path = folder / name
            with os.fdopen(
                os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, 'O_BINARY', 0), 0o600), 'wb'
            ) as out:
                created.append(path)
                out.write(data)
    except OSError:
        for path in created:
            path.unlink(missing_ok=True)
        folder.rmdir()
        raise


def _md(text):
    return re.sub(r'([\\`*_\[\]#!|])', r'\\\1', escape(text, quote=False)).replace('\n', ' ')


def markdown(report):
    lines = [
        '# Research Humanizer · publication review',
        '',
        f'Version {report["version"]} · **{report["status"]}** · {len(report["findings"])} flags',
        '',
        'Private review notes, not a submission decision.',
        '',
        '## Priority queue',
        '',
    ]
    for item in report['findings']:
        lines += [
            f'### {item["id"]} · {item["severity"]} · {item["code"]}',
            '',
            _md(item['location']) + ' · ' + item['lens'],
            '',
            _md(item['message']),
            '',
            '**Next:** ' + _md(item['action']),
            '',
        ]
    model = report['modules'].get('evidence', {}).get('model_review', {})
    if model.get('mode') == 'local':
        lines += [
            '## Local evidence review',
            '',
            f"{_md(model['model'])}: {model['status']} ({len(model['reviews'])}/{model['eligible']})",
            '',
        ]
        for row in model['reviews']:
            lines.append(
                f"- {_md(row['location'])}: {row['verdict']} — {_md(row['reason'])} "
                f"({_md(row['source_location'])}: {_md(row['quote'])})"
            )
        lines.append('')
    lines += ['## Challenges for the author', '']
    for lens in report['reviewers']:
        lines.append(f'- **{lens["lens"]}**: {lens["question"]} ' + ', '.join(lens['finding_ids']))
    lines += [
        '',
        '## Coverage',
        '',
        'Run: ' + ', '.join(report['modules']),
        '',
        'Not run: ' + (', '.join(report['not_checked']) or 'none'),
        '',
    ]
    lines.extend('- ' + limit for limit in report['limits'])
    lines.extend(['', '## Input snapshots', ''])
    for name, digest in report['inputs_sha256'].items():
        lines.append(f'- {_md(name)}: `{digest}`')
    return '\n'.join(lines) + '\n'


def _label(en, th):
    return f'<span data-th="{escape(th)}">{escape(en)}</span>'


def _row(item):
    level = item['severity']
    return (
        f'<article data-level="{level}" data-lens="{item["lens"]}">'
        f'<div><span class="tag {level}">{_label(level.capitalize(), NAMES_TH[level])}</span>'
        f'<small>{item["id"]}</small></div><div><h3>{escape(item["message"])}</h3>'
        f'<p class="where">{escape(item["location"])}</p><p>{escape(item["action"])}</p></div>'
        f'<div class="identity"><small>{_label(item["lens"], LENSES_TH[item["lens"]][0])}</small>'
        f'<code>{escape(item["code"])}</code></div></article>'
    )


def _table(title, columns, records):
    if not records:
        return ''
    fields = ''.join(f'<th scope="col">{_label(*label)}</th>' for label in columns)
    body = ''.join(
        '<tr>' + ''.join(f'<td>{escape(str(value))}</td>' for value in row) + '</tr>' for row in records
    )
    return (
        f'<details><summary>{_label(*title)} ({len(records)})</summary>'
        f'<div class="scroll" tabindex="0"><table><thead><tr>{fields}</tr></thead>'
        f'<tbody>{body}</tbody></table></div></details>'
    )


def _evidence(report):
    modules = report['modules']
    identifier = ('ID', 'รหัส')
    tables = []
    model = modules.get('evidence', {}).get('model_review', {})
    if model.get('mode') == 'local':
        tables.append(
            _table(
                ('Local evidence review', 'ผลตรวจหลักฐานจากโมเดลในเครื่อง'),
                [
                    ('Location', 'ตำแหน่ง'),
                    ('Verdict', 'ผลตรวจ'),
                    ('Reason', 'เหตุผล'),
                    ('Source', 'ต้นทาง'),
                    ('Excerpt', 'ข้อความต้นทาง'),
                ],
                [
                    [r[k] for k in ('location', 'verdict', 'reason', 'source_location', 'quote')]
                    for r in model['reviews']
                ],
            )
        )
    quantities = []

    def formatted(row, field):
        return '—' if row[field] is None else f'{row[field]} {row["report_unit"]}'

    for row in modules.get('quant', {}).get('results', []):
        quantities.append(
            [row['id'], row['op'], formatted(row, 'reported'), formatted(row, 'rounded'), row['status']]
        )
    tables.append(
        _table(
            ('Recomputed values', 'ค่าที่คำนวณซ้ำ'),
            [
                identifier,
                ('Operation', 'วิธีคำนวณ'),
                ('Reported', 'รายงานไว้'),
                ('Recomputed', 'คำนวณได้'),
                ('Status', 'สถานะ'),
            ],
            quantities,
        )
    )
    events = modules.get('incidents', {}).get('events', [])
    tables.append(
        _table(
            ('Study changes', 'สิ่งที่เปลี่ยนระหว่างการศึกษา'),
            [
                identifier,
                ('Route', 'การจัดการ'),
                ('Unresolved', 'ข้อที่ยังไม่ชัดเจน'),
                ('Draft for review', 'ร่างให้ตรวจทาน'),
            ],
            [[r['id'], r['route'], ', '.join(r['unresolved']) or '—', r['wording'] or '—'] for r in events],
        )
    )
    impact = modules.get('evidence', {}).get('impact', {})
    tables.append(
        _table(
            ('Source impact', 'ผลกระทบเมื่อเปลี่ยนต้นทาง'),
            [('Changed', 'ต้นทางที่เปลี่ยน'), ('Recheck', 'ต้องตรวจซ้ำ')],
            [[key, ', '.join(items) or '—'] for key, items in impact.items()],
        )
    )
    plan = modules.get('rebuttal', {}).get('plan', [])
    tables.append(
        _table(
            ('Reviewer replies', 'แผนตอบผู้ประเมิน'),
            [identifier, ('Request', 'คำขอ'), ('State', 'สถานะ'), ('Location', 'ตำแหน่งที่แก้')],
            [[r['id'], r['request'], r['state'], r['location'] or '—'] for r in plan],
        )
    )
    return ''.join(tables)


def dashboard(report):
    total = len(report['findings'])
    counts = report['risk']['counts']
    buttons = [
        f'<button type="button" data-filter="all" aria-pressed="true">'
        f'{_label("All", "ทั้งหมด")} <b>{total}</b></button>'
    ]
    for severity in SEVERITIES:
        buttons.append(
            f'<button type="button" data-filter="{severity}" class="{severity}" aria-pressed="false">'
            f'{_label(severity.capitalize(), NAMES_TH[severity])} <b>{counts[severity]}</b></button>'
        )
    lens_options, questions = [], []
    for item in report['reviewers']:
        role = item['lens']
        name_th, question_th = LENSES_TH[role]
        number = len(item["finding_ids"])
        lens_options.append(
            f'<option value="{role}" data-th="{escape(name_th)} ({number})">'
            f'{role.capitalize()} ({number})</option>'
        )
        questions.append(
            f'<li><strong>{_label(role.capitalize(), name_th)}</strong> · '
            f'{_label(item["question"], question_th)}</li>'
        )
    files = ''.join(
        f'<li><a href="{escape(name)}" download>{escape(name)}</a></li>'
        for name in ['review.md', 'report.json', *report['outputs']]
    )
    template = TEMPLATE.read_text(encoding='utf-8')
    script = template.split('<script>', 1)[1].split('</script>', 1)[0]
    script_hash = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    evidence = _evidence(report)
    jump = ' · <a href="#evidence" data-th="ดูตารางหลักฐาน">Evidence tables</a>'
    return Template(template).substitute(
        integrity=script_hash,
        version=report['version'],
        status=report['status'].replace('_', ' '),
        state=_label(report['status'].replace('_', ' '), STATUS_TH[report['status']]),
        demo=_label('Synthetic example · ', 'ข้อมูลจำลอง · ') if report.get('demo') else '',
        jump=jump if evidence else '',
        evidence=f'<div id="evidence" tabindex="-1">{evidence}</div>' if evidence else '',
        count=total,
        blockers=len(report['risk']['blocking']),
        buttons=''.join(buttons),
        lens=''.join(lens_options),
        findings=''.join(map(_row, report['findings'])),
        questions=''.join(questions),
        files=files,
        inputs=len(report['inputs_sha256']),
        checked=', '.join(report['modules']),
        skipped=', '.join(report['not_checked']) or '—',
    )


def dossier(folder, report, renders):
    fixed = {'report.json': report, 'review.md': markdown(report), 'index.html': dashboard(report)}
    if fixed.keys() & renders.keys():
        raise ValueError('reserved output name')
    write_new(folder, {**fixed, **renders})
