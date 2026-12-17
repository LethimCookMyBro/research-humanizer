#!/usr/bin/env python3
"""Research Humanizer: local publication checks, writing modes and blinded comparison."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import review_revision
from rh3 import benchmark, humanize, learning, pipeline, reports, semantics
from rh3.core import Files, load_json, obj, rows, string
from rh3.documents import PLAIN, extract

DEMO = Path(__file__).resolve().parents[1] / 'examples/v3'


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    root.add_argument('--version', action='version', version='Research Humanizer ' + pipeline.VERSION)
    modes = root.add_subparsers(dest='command', required=True)
    audit = modes.add_parser('audit', help='inspect a project JSON, a designated document or --demo')
    inputs = audit.add_mutually_exclusive_group(required=True)
    inputs.add_argument('source', type=Path, nargs='?')
    inputs.add_argument('--demo', action='store_true', help='run the packaged synthetic fixtures offline')
    audit.add_argument('--before', type=Path, help='earlier document in the same project (single-file mode)')
    audit.add_argument('--report-dir', type=Path, help='new private output directory; never overwrites')
    audit.add_argument('--json', action='store_true', help='print a structured report')
    audit.add_argument('--auto-review', action='store_true', help='combine Python checks with local Ollama')
    audit.add_argument('--local-model', help='installed local model for --auto-review (default qwen3:8b)')
    audit.add_argument(
        '--evidence-source',
        action='append',
        type=Path,
        default=[],
        help='designated source excerpt alongside the draft; repeat for more',
    )
    audit.add_argument(
        '--fail-on-findings', action='store_true', help='return 1 on any flag (2 on incomplete)'
    )
    audit.add_argument(
        '--lookup-dois', action='store_true', help='send designated public DOIs only to Crossref'
    )
    style = modes.add_parser(
        'humanize', help='return one conservative prose edit, edits with notes, or review only'
    )
    style.add_argument('source', type=Path)
    style.add_argument('--mode', choices=('clean', 'edits', 'review'), default='clean')
    style.add_argument(
        '--genre',
        choices=('paper', 'proposal'),
        default='paper',
        help='proposal adds checks for aims, dependencies and feasibility',
    )
    style.add_argument('--candidate', type=Path, help='check another proposed text in review mode only')
    style.add_argument(
        '--lock', action='append', default=[], help='preserve lines containing this literal term'
    )
    rules = modes.add_parser('rules', help='inspect or manage private approved project preferences')
    rules.add_argument('action', choices=('list', 'add', 'update', 'forget', 'propose'))
    rules.add_argument('source', type=Path, help='project JSON with explicit scope')
    rules.add_argument('item', nargs='?', help='rule/feedback JSON or ID to forget')
    rules.add_argument('--approve', action='store_true', help='confirm this exact mutation')
    trial = modes.add_parser(
        'benchmark', help='randomize candidates, score paired ratings, or test change alarms'
    )
    actions = trial.add_subparsers(dest='action', required=True)
    start = actions.add_parser('prepare')
    start.add_argument('study', type=Path)
    start.add_argument('--seed', type=int, help='synthetic studies only')
    start.add_argument('--out', required=True, type=Path, help='new private directory; do not share key.json')
    score = actions.add_parser('score')
    for name in ('blind', 'key', 'ratings'):
        score.add_argument(name, type=Path)
    actions.add_parser('regression', help='compare v2.5 and v3 on synthetic revision pairs')
    return root


def read_json(path):
    return load_json(Files(path.parent)(path.name))


def _relative(path, files):
    try:
        return path.resolve(strict=True).relative_to(files.root).as_posix()
    except ValueError as exc:
        raise ValueError('select files in the same project directory') from exc


def _audit(args):
    if (args.local_model is not None or args.evidence_source) and not args.auto_review:
        raise ValueError('local model and evidence source options require --auto-review')
    if args.demo and (args.lookup_dois or args.before or args.auto_review):
        raise ValueError('demo is fixed and offline')
    source = DEMO / 'project.json' if args.demo else args.source
    files = Files(source.parent)
    if source.suffix.casefold() == '.json':
        if args.before:
            raise ValueError('set documents[].before in project mode')
        spec = read_project(files, source)
    else:
        doc = dict(id='main', role='paper', path=source.name)
        if args.before:
            doc['before'] = _relative(args.before, files)
        spec = dict(schema_version=1, documents=[doc])
    model = (args.local_model or 'qwen3:8b') if args.auto_review else None
    sources = [_relative(path, files) for path in args.evidence_source]
    report, renders = pipeline.run(spec, files, online=args.lookup_dois, auto_model=model, sources=sources)
    report['demo'] = args.demo
    if args.report_dir:
        reports.dossier(args.report_dir, report, renders)
    if args.json:
        sys.stdout.write(reports.encode(report))
    else:
        results = report['findings']
        print(f'Research Humanizer {pipeline.VERSION} | {report["status"]} | {len(results)} flags')
        if model:
            summary = report['modules']['evidence']['model_review']
            print(
                f"Local model {model}: {summary['status']} ({len(summary['reviews'])}/{summary['eligible']})"
            )
            for row in summary['reviews']:
                print(f"{row['location']} [{row['verdict']}] {row['source_location']}: {row['reason']}")
        print(' · '.join(f'{name}: {count}' for name, count in report['risk']['counts'].items()))
        for row in results[:12]:
            print(f'{row["id"]} {row["code"]} ({row["location"]}): {row["action"]}')
        if len(results) > 12:
            print(f'{len(results) - 12} more. Use --json or --report-dir for all locations and actions.')
        print('Not run: ' + (', '.join(report['not_checked']) or 'none'))
        print('Local checks only. No automatic submission approval.')
        if args.report_dir:
            print(f'Report: {args.report_dir / "index.html"}')
    return 2 if report['incomplete'] else int(args.fail_on_findings and bool(report['findings']))


def read_project(files, source):
    return pipeline.project_config(load_json(files(source.name)))


def _style(args):
    def prose(path):
        if path.suffix.casefold() not in PLAIN - {'.bib', '.csv', '.tsv'}:
            raise ValueError('select a plain prose file for writing modes')
        return extract(path.name, Files(path.parent)(path.name))[0]

    result = humanize.edit(
        prose(args.source),
        args.mode,
        prose(args.candidate) if args.candidate else None,
        args.lock,
        genre=args.genre,
    )
    sys.stdout.write(result['output'])


def _rules(args):
    files = Files(args.source.parent)
    context = read_project(files, args.source).get('scope')
    if (args.action == 'list') == bool(args.item):
        raise ValueError('list takes no item; supply a rule file or ID for other actions')
    item = read_json(Path(args.item)) if args.action in ('add', 'update', 'propose') else None
    if args.action == 'propose':
        learning.scope(context)
        obj(item, 'feedback', {'id', 'before', 'after', 'reason'})
        return learning.propose(*(item.get(k) for k in ('id', 'before', 'after', 'reason')))
    return learning.manage(
        files.root, context, args.action, rule=item, rule_id=args.item, approve=args.approve
    )


def regression():
    cases = rows(read_json(DEMO / 'pairs.json'), 'pairs')
    report = dict(
        cases=len(cases),
        synthetic=True,
        task='Flag any protected change. Not a measure of authorship, writing quality or source truth.',
    )
    for version, checker in (('v2.5', review_revision.review), ('v3', semantics.compare)):
        hits, misses, false_alarms, correct_rejections = [], [], [], []
        for case in cases:
            flagged = bool(checker(case['before'], case['after'])['findings'])
            outcome = (
                (hits if flagged else misses)
                if case['expected']
                else (false_alarms if flagged else correct_rejections)
            )
            outcome.append(string(case['id'], 'case id'))
        report[version] = dict(
            hits=len(hits),
            misses=len(misses),
            false_alarms=len(false_alarms),
            correct_rejections=len(correct_rejections),
            missed_ids=misses,
            false_alarm_ids=false_alarms,
        )
    return report


def _benchmark(args):
    if args.action == 'regression':
        return regression()
    if args.action == 'score':
        return benchmark.score(*(read_json(path) for path in (args.blind, args.key, args.ratings)))
    trial = benchmark.prepare(read_json(args.study), seed=args.seed)
    reports.write_new(
        args.out,
        {
            'blind.json': trial['blind'],
            'key.json': trial['key'],
            'ratings-template.json': benchmark.rating_form(trial['blind']),
        },
    )
    return dict(output=str(args.out), private='Keep key.json separate from raters.')


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] not in ('audit', 'humanize', 'rules', 'benchmark', '-h', '--help', '--version'):
        argv.insert(0, 'audit')
    args = parser().parse_args(argv)
    try:
        if args.command == 'audit':
            return _audit(args)
        if args.command == 'humanize':
            _style(args)
        else:
            sys.stdout.write(reports.encode(_rules(args) if args.command == 'rules' else _benchmark(args)))
        return 0
    except (ValueError, OSError, RecursionError, OverflowError) as exc:
        print('incomplete:', str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', newline='')
    raise SystemExit(main())
