"""CLI for catalog, diagnostics and recovery delegation; no deployment logic."""
import json
from pathlib import Path
import shlex
import subprocess
import sys

from . import audit, binary_observations, binary_provenance, boot_policy, catalog, coverage, drift, effective_units, generated_units, ownership, privileged_audit, unit_configuration

COMMANDS = ('list', 'inspect', 'dependencies', 'docs', 'doctor', 'audit', 'audit-privileged', 'drift', 'rollback', 'recover', 'history', 'paths', 'coverage', 'owners', 'test', 'binary', 'boot', 'generated')


def add_parsers(subs):
    for command in COMMANDS:
        parser = subs.add_parser(command)
        parser.add_argument('--json', action='store_true')
        if command == 'list':
            parser.add_argument('category', nargs='?', default='all',
                choices=('all', 'components', 'services', 'packages', 'checks', 'binaries', 'network', *catalog.DOMAINS))
            parser.add_argument('--classification', choices=catalog.CLASSES)
        if command == 'test':
            parser.add_argument('--environment', choices=('container', 'vm'), default='container')
            parser.add_argument('--execute', action='store_true', help='Run the isolated test; default prints its command')
            parser.add_argument('--build', action='store_true', help='Container test image only')
            parser.add_argument('--fetch', action='store_true', help='VM public image/checksum only')
            parser.add_argument('--accel', choices=('kvm', 'tcg'), help='VM accelerator')
            parser.add_argument('--cleanup', metavar='RUN_ID', help='VM run cleanup only')
        if command in ('inspect', 'dependencies'):
            parser.add_argument('resource')
        if command == 'binary':
            group = parser.add_mutually_exclusive_group(required=True)
            group.add_argument('name', nargs='?')
            group.add_argument('--catalog', action='store_true', help='Read-only snapshot of catalogued names; not filesystem discovery')
            parser.add_argument('--output', type=Path, help='Private JSON report (0600); never desired state')
            parser.add_argument('--write', action='store_true', help='Save sanitized provider observations; never install or adopt')
        if command == 'paths':
            parser.add_argument('resource', nargs='?')
            parser.add_argument('--domain', choices=catalog.DOMAINS)
            parser.add_argument('--profile', choices=('original', 'portable'), default='original')
        if command == 'boot':
            parser.add_argument('--output', type=Path, help='Private selected boot metadata report (0600)')
            parser.add_argument('--check', action='store_true', help='Exit 2 if supported metadata could not be read completely')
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
        if command == 'generated':
            parser.add_argument('--output', type=Path, help='Private selected generated-unit metadata report (0600)')
            parser.add_argument('--write', action='store_true', help='Publish closed metadata snapshot; never writes unit/input configuration')
            parser.add_argument('--check', action='store_true', help='Exit 2 on incomplete or stale supported metadata')
        if command in ('inspect', 'dependencies'):
            parser.add_argument('--live', action='store_true', help='Also observe selected systemd paths and relationships without reading unit contents')
            parser.add_argument('--output', type=Path, help='Private JSON snapshot (0600); never desired state')
            parser.add_argument('--check', action='store_true', help='With --live: exit 2 on incomplete metadata or pending daemon reload')
        if command == 'dependencies':
            parser.add_argument('--reverse', action='store_true', help='Incoming relations / potential impact')
            parser.add_argument('--mermaid', action='store_true')
        if command in ('audit', 'drift', 'rollback', 'binary'):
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
    if name == 'test':
        if (args.environment == 'vm' and args.build) or (args.environment == 'container' and (args.fetch or args.accel or args.cleanup)):
            raise ValueError('Test options do not match the selected environment')
        command = [sys.executable, str(adapter.ROOT / 'automation/testing' /
            ('fedora_vm.py' if args.environment == 'vm' else 'fedora_rebuild.py')), '--run']
        command += (['--build'] if args.build else []) + (['--fetch'] if args.fetch else [])
        if args.accel:
            command += ['--accel', args.accel]
        if args.cleanup:
            command += ['--cleanup', args.cleanup]
        if args.json:
            if args.execute:
                raise ValueError('test --json is a preview; read the private report after execution')
            print(json.dumps(dict(command=command, execute=False, environment=args.environment)))
        else:
            print(shlex.join(command), flush=True)
            if args.execute:
                subprocess.run(command, check=True, cwd=adapter.ROOT)
            else:
                print('Preview. --execute runs only the isolated test. See automation/testing/README.md and VM.md.')
        return 0
    if name in ('inspect', 'dependencies') and args.check and not args.live:
        raise ValueError(name + ' --check requires --live')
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
    if name == 'generated':
        data = generated_units.collect(adapter, catalog.build(adapter.ROOT))
        if args.output:
            adapter.write_json(args.output, data)
        if args.write:
            adapter.write_json(adapter.ROOT / generated_units.RELATIVE, generated_units.publishable(data))
    elif name == 'boot':
        data = boot_policy.collect()
        if args.output:
            adapter.write_json(args.output, data)
    elif name == 'binary':
        if args.write and args.target_home.absolute() != Path.home().absolute():
            raise ValueError('Provenance publication requires the current account; alternate HOME reports remain private')
        declarations = catalog.build(adapter.ROOT)
        data = (binary_provenance.collect_catalog(declarations, args.target_home.absolute()) if args.catalog else
                binary_provenance.collect(declarations, args.name, args.target_home.absolute()))
        if args.output:
            adapter.write_json(args.output, data)
        if args.write:
            previous = binary_observations.load(adapter.ROOT)
            published = binary_observations.merge(previous, data)
            adapter.write_json(adapter.ROOT / binary_observations.RELATIVE, published)
    elif name == 'audit':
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
            if not all(data['scopes'][s]['units_available'] for s in ('system', 'user')):
                raise ValueError('Incomplete ownership collection; published baseline preserved')
            public = ownership.publishable(data)
            if not public['units'] and not public.get('ambiguous_units'):
                raise ValueError('Incomplete ownership collection; published baseline preserved')
            adapter.write_json(adapter.ROOT / 'manifests/observed/ownership.json', public)
    elif name == 'drift':
        data = drift.collect(adapter, args.target_home.absolute(), args.profile, args.grupo,
                             args.todos, args.system_group, args.component)
    else:
        data = catalog.build(adapter.ROOT)
        if name == 'inspect':
            declared = data
            data = catalog.inspect(data, args.resource)
            if args.live:
                data['effective_systemd'] = effective_units.collect(declared, args.resource)
            if args.output:
                adapter.write_json(args.output, data)
        elif name == 'dependencies':
            declared = data
            data = catalog.dependencies(declared, args.resource, args.reverse)
            if args.live:
                data['effective_systemd'] = effective_units.collect(declared, args.resource, args.reverse)
            if args.output:
                adapter.write_json(args.output, data)
        elif name == 'list':
            category = {'network': 'networking', 'components': 'component', 'services': 'service', 'checks': 'verification',
                        'binaries': 'executable-name'}.get(args.category, args.category)
            kinds = ('package', 'flatpak', 'tool', 'repository', 'public-key') if args.category == 'packages' else (category,)
            data = dict(schema=1, resources=[r for r in data['resources'] if
                (category == 'all' or r['kind'] in kinds or
                 (args.category not in ('packages', 'components', 'services', 'binaries') and r['domain'] == category)) and
                (args.classification is None or r['classification'] == args.classification)])
        elif name == 'doctor':
            import system
            transaction = system.last_transaction()
            warnings = transaction.get('recovery_warnings', []) if transaction else []
            data = dict(catalog='valid', resources=len(data['resources']), relations=len(data['relations']),
                        transaction_status=transaction.get('status') if transaction else 'unknown',
                        recovery_required=bool(transaction and transaction.get('status') in system.INTERRUPTED),
                        recovery_warnings=warnings, runtime_review_required=bool(warnings),
                        note='Offline catalog validation and readable transaction summary only; run audit for host probes.')
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    elif name == 'generated':
        print('Generated units:', len(data['units']), '; supported metadata complete:', data['complete_in_supported_scope'], '; fresh:', data['fresh'])
        for row in data['units']:
            print(row['scope'], row['unit'], row['input']['kind'],
                  ','.join(g['name'] for g in row['documented_generators']) or 'generator not documented')
        for limit in data['limitations']:
            print(limit)
    elif name == 'boot':
        for label, source in data['sources'].items():
            print(label + ': ' + ('UNAVAILABLE' if not source['available'] else 'not present at this path' if source['exists'] is False else 'available'))
            if source.get('data'):
                print(json.dumps(source['data'], ensure_ascii=False))
        for limit in data['limitations']:
            print(limit)
    elif name == 'dependencies' and args.mermaid:
        graph = data.get('effective_systemd', data)
        if args.live:
            print('%% Effective systemd snapshot; one hop; complete=' + str(graph['complete']) + '; fresh=' + str(graph['fresh']))
        print(catalog.mermaid(graph))
    elif name == 'dependencies' and args.live:
        print(effective_units.render(data['effective_systemd']))
    elif name == 'inspect' and args.live:
        print(data['resource']['id'] + ': ' + data['resource']['purpose'])
        print(unit_configuration.render(data['effective_systemd']['units']))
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
                print(row['status'].upper(), row['resource'],
                      '(' + row['comparison_scope'] + ')' if row.get('comparison_scope') else '',
                      row['reason'] or row['current'])
    elif name in ('audit', 'audit-privileged'):
        for key, value in data['sections'].items():
            state = 'UNAVAILABLE' if not value['available'] else 'PARTIAL' if value.get('complete_in_supported_scope') is False else 'available'
            print(f'{key:24} {value["classification"]:10} ' + state)
        for limit in data['limitations']:
            print(limit)
        if args.output:
            print(args.output)
    elif name == 'owners':
        print('Units:', len(data['units']))
        print('RPM provider confirmed:', sum(r['provider'] is not None for r in data['units']))
        print('RPM path associations ambiguous:', sum(r.get('provider_status') == 'metadata-ambiguous' for r in data['units']))
        print('Metadata unavailable:', sum(not r['available'] for r in data['units']))
        if args.output:
            print(args.output)
    elif name == 'binary':
        print(data['scope'])
        shown = False
        if args.catalog:
            print('Names:', data['names'], '; names with some provider:', data['names_with_some_provider'])
        for row in data.get('candidates', []):
            if row['entry_type'] != 'absent-in-this-location':
                shown = True
                provider = row['provider']
                print(row['location'], row['entry_type'],
                      provider['kind'] + ':' + provider['package'] if provider else 'provider unconfirmed',
                      row.get('target_scope', ''),
                      'directory-alias->' + row['directory_alias_of'] if row.get('directory_alias_of') else '')
        if not shown and not args.catalog:
            print('No entry observed in these six global directories.')
        print('Declarations and observed providers are separate; see domains/packages/README.md.')
        if args.output:
            print(args.output)
    else:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    if name == 'generated' and args.check:
        return 0 if data['complete_in_supported_scope'] and data['fresh'] else 2
    if name == 'boot' and args.check:
        return 0 if data['complete_in_supported_scope'] else 2
    if name == 'drift' and args.check:
        return 2 if data['summary']['unknown'] else 1 if data['summary']['drift'] else 0
    if name in ('inspect', 'dependencies') and args.check:
        live = data['effective_systemd']
        return 0 if live['complete'] and live['fresh'] else 2
    return 0
