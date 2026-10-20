"""CLI for catalog, diagnostics and recovery delegation; no deployment logic."""
import json
from pathlib import Path
import shlex
import subprocess
import sys

from . import audit, catalog, coverage, drift, ownership, privileged_audit

COMMANDS = ('list', 'inspect', 'dependencies', 'docs', 'doctor', 'audit', 'audit-privileged', 'drift', 'rollback', 'recover', 'history', 'paths', 'coverage', 'owners')


def add_parsers(subs):
    for command in COMMANDS:
        parser = subs.add_parser(command)
        parser.add_argument('--json', action='store_true')
        if command == 'list':
            parser.add_argument('category', nargs='?', default='all',
                choices=('all', 'components', 'services', 'packages', 'network', *catalog.DOMAINS))
            parser.add_argument('--classification', choices=catalog.CLASSES)
        if command in ('inspect', 'dependencies'):
            parser.add_argument('resource')
        if command == 'paths':
            parser.add_argument('resource', nargs='?')
            parser.add_argument('--domain', choices=catalog.DOMAINS)
            parser.add_argument('--profile', choices=('original', 'portable'), default='original')
        if command == 'coverage':
            parser.add_argument('--live', action='store_true')
            parser.add_argument('--privileged', action='store_true', help='Also try fixed read-only sudo -n diagnostics')
            parser.add_argument('--pending', action='store_true', help='List exact resources requiring review')
        if command == 'audit-privileged':
            parser.add_argument('--output', type=Path)
            parser.add_argument('--authenticate', action='store_true', help='One local askpass authentication for fixed diagnostics')
            parser.add_argument('--write', action='store_true', help='Publish selected policy metadata; never adopts policy')
        if command == 'owners':
            parser.add_argument('--output', type=Path)
            parser.add_argument('--write', action='store_true', help='Write sanitized provenance observations; never adopts enablement')
        if command == 'dependencies':
            parser.add_argument('--reverse', action='store_true', help='Incoming relations / potential impact')
            parser.add_argument('--mermaid', action='store_true')
        if command in ('audit', 'drift', 'rollback'):
            parser.add_argument('--target-home', type=Path, default=Path.home())
        if command == 'audit':
            parser.add_argument('--output', type=Path, help='Private local report (0600)')
        if command == 'drift':
            parser.add_argument('--profile', choices=('original', 'portable'), default='original')
            parser.add_argument('--grupo', action='append', default=[])
            parser.add_argument('--todos', action='store_true')
            parser.add_argument('--system-group', action='append', default=[])
            parser.add_argument('--component')
            parser.add_argument('--check', action='store_true', help='Exit 1 on drift, 2 if incomplete')
        if command == 'rollback':
            parser.add_argument('--layer', choices=('home', 'system'), required=True)
            parser.add_argument('--backup', type=Path)
        if command in ('rollback', 'recover'):
            parser.add_argument('--force', action='store_true')
            parser.add_argument('--execute', action='store_true', help='Execute instead of printing the recovery command')


def recovery(args, root):
    layer = args.layer if args.command == 'rollback' else 'system'
    command = [sys.executable, str(root / 'scripts' / ('manage.py' if layer == 'home' else 'system.py')), args.command]
    if args.command == 'rollback':
        if layer == 'home':
            if not args.backup:
                raise ValueError('HOME rollback requires --backup')
            command += ['--target-home', str(args.target_home.absolute()), '--backup', str(args.backup)]
        elif args.backup:
            command.append(str(args.backup))
    if args.command != 'history' and args.force:
        command.append('--force')
    return command


def handle(args, adapter):
    name = args.command
    if name in ('rollback', 'recover', 'history'):
        command = recovery(args, adapter.ROOT)
        if args.json:
            if getattr(args, 'execute', False):
                raise ValueError('--json is a recovery preview; omit it to execute')
            print(json.dumps(dict(command=command, execute=False)))
        else:
            print(shlex.join(command), flush=True)
            if name == 'history' or args.execute:
                subprocess.run(command, check=True)
            else:
                print('Preview; --execute delegates recovery to the existing manager. See docs/RECOVERY.md.')
        return 0
    if name == 'audit':
        data = audit.collect(args.target_home.absolute())
        if args.output:
            adapter.write_json(args.output, data)
    elif name == 'coverage':
        data = coverage.report(adapter.ROOT, args.live or args.privileged, privileged=args.privileged)
        if args.pending:
            data = dict(schema=data['schema'], scope=data['scope'], pending=data['pending'], resources=data['review_resources'])
    elif name == 'audit-privileged':
        data = privileged_audit.collect(authenticate=args.authenticate)
        if args.output:
            adapter.write_json(args.output, data)
        if args.write:
            adapter.write_json(adapter.ROOT / 'manifests/observed/security.json', privileged_audit.publishable(data))
    elif name == 'paths':
        data = coverage.paths(adapter.ROOT, catalog.build(adapter.ROOT), args.profile, args.resource, args.domain)
    elif name == 'owners':
        data = ownership.collect(adapter)
        if args.output:
            adapter.write_json(args.output, data)
        if args.write:
            public = ownership.publishable(data)
            if not public['units'] or not all(data['scopes'][s]['units_available'] for s in ('system', 'user')):
                raise ValueError('Incomplete ownership collection; published baseline preserved')
            adapter.write_json(adapter.ROOT / 'manifests/observed/ownership.json', public)
    elif name == 'drift':
        data = drift.collect(adapter, args.target_home.absolute(), args.profile, args.grupo,
                             args.todos, args.system_group, args.component)
    else:
        data = catalog.build(adapter.ROOT)
        if name == 'inspect':
            data = catalog.inspect(data, args.resource)
        elif name == 'dependencies':
            data = catalog.dependencies(data, args.resource, args.reverse)
        elif name == 'list':
            category = {'network': 'networking', 'components': 'component', 'services': 'service'}.get(args.category, args.category)
            kinds = ('package', 'flatpak', 'tool', 'repository', 'public-key') if args.category == 'packages' else (category,)
            data = dict(schema=1, resources=[r for r in data['resources'] if
                (category == 'all' or r['kind'] in kinds or
                 (args.category not in ('packages', 'components', 'services') and r['domain'] == category)) and
                (args.classification is None or r['classification'] == args.classification)])
        elif name == 'doctor':
            import system
            transaction = system.last_transaction()
            data = dict(catalog='valid', resources=len(data['resources']), relations=len(data['relations']),
                        transaction_status=transaction.get('status') if transaction else 'unknown',
                        recovery_required=bool(transaction and transaction.get('status') in system.INTERRUPTED),
                        note='Offline catalog validation and readable transaction summary only; run audit for host probes.')
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    elif name == 'dependencies' and args.mermaid:
        print(catalog.mermaid(data))
    elif name == 'list':
        for row in data['resources']:
            print(f'{row["classification"]:10} {row["domain"]:12} {row["manager"]:9} {row["id"]}')
    elif name == 'docs':
        print('# Catalog generated from manifests\n\nSee docs/INDEX.md and docs/OPERATIONS.md.\n')
        print('| Resource | Class | Manager | Source of truth | Guide |\n| --- | --- | --- | --- | --- |')
        for row in data['resources']:
            print(f'| {row["id"]} | {row["classification"]} | {row["manager"]} | {row["origin"]} | {row["documentation"]} |')
    elif name == 'drift':
        print('Scope:', json.dumps(data['scope'], ensure_ascii=False))
        print('Summary:', json.dumps(data['summary']))
        for row in data['resources']:
            if row['status'] != 'ok':
                print(row['status'].upper(), row['resource'], row['reason'] or row['current'])
    elif name in ('audit', 'audit-privileged'):
        for key, value in data['sections'].items():
            print(f'{key:24} {value["classification"]:10} ' + ('available' if value['available'] else 'UNAVAILABLE'))
        for limit in data['limitations']:
            print(limit)
        if args.output:
            print(args.output)
    elif name == 'owners':
        print('Units:', len(data['units']))
        print('RPM provider confirmed:', sum(r['provider'] is not None for r in data['units']))
        print('Metadata unavailable:', sum(not r['available'] for r in data['units']))
        if args.output:
            print(args.output)
    else:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    if name == 'drift' and args.check:
        return 2 if data['summary']['unknown'] else 1 if data['summary']['drift'] else 0
    return 0
