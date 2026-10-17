#!/usr/bin/env python3
"""Version non-secret system metadata and account for intentionally local state."""
import argparse
import datetime as dt
import json
from pathlib import Path
import re
import sys

import packages
import workstation

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'manifests/observed'


def policy():
    return json.loads((ROOT / 'manifests/capture-policy.json').read_text())


def classify_package(name, declared, decisions):
    if name in declared:
        return {'kind': 'managed', 'reason': declared[name]}
    for decision in decisions:
        if re.fullmatch(decision['pattern'], name):
            return {'kind': decision['kind'], 'reason': decision['reason']}
    return {'kind': 'review', 'reason': 'Origem ou finalidade ainda sem procedimento revisto.'}


def build():
    observed = workstation.inventory(Path.home(), 'original')
    required = ['rpm', 'requested', 'flatpak', 'user_units', 'system_units', 'paths']
    missing = [name for name in required if not observed[name]['available']]
    if missing:
        raise ValueError('Inventário incompleto; baseline preservado: ' + ', '.join(missing))
    manifest = packages.load()
    declared = packages.owners(manifest)
    decisions = policy()
    origins = workstation.query(['dnf', '--cacheonly', 'repoquery', '--installed', '--qf',
        '%{name}\t%{evr}.%{arch}\t%{from_repo}\t%{reason}\n'], timeout=180)
    by_version = {}
    for line in origins.splitlines():
        fields = line.split('\t')
        if len(fields) == 4:
            name, version, repository, reason = fields
            repository = re.sub(r'^(anaconda|[0-9a-f]{32})$', 'fedora', repository)
            by_version[(name, version)] = (repository, reason)
    rpm = ['name\tevra\tarch\trepository\treason\tdisposition']
    dispositions = []
    for row in observed['rpm']['data']:
        decision = classify_package(row['name'], declared, decisions['packages'])
        repository, reason = by_version.get((row['name'], row['evra'].removeprefix('0:')), ('unknown', 'unknown'))
        if row['name'] in manifest['sistema']:
            decision = {'kind': 'base', 'reason': 'Dependência declarada da instalação base Fedora.'}
        elif reason.lower() != 'user' and decision['kind'] == 'review':
            decision = {'kind': 'distribution-dependency', 'reason': 'Dependência ou grupo resolvido pelo gestor de pacotes.'}
        rpm.append('\t'.join([row['name'], row['evra'], row['arch'], repository, reason, decision['kind']]))
    for row in observed['requested']['data']:
        if row['reason'].lower() == 'user':
            dispositions.append({'name': row['name'], **classify_package(row['name'], declared, decisions['packages'])})
    paths = []
    managed = json.loads((ROOT / 'manifests/files.json').read_text())['files']
    prefixes = {Path(entry['target']).parts[1] for entry in managed if entry['target'].startswith('.config/')}
    for name in observed['paths']['data']['.config']:
        if name in prefixes:
            decision = {'kind': 'managed-subset', 'reason': 'Preferências explícitas em manifests/files.json; restantes dados ficam locais.'}
        else:
            decision = next(({'kind': row['kind'], 'reason': row['reason']}
                             for row in decisions['configurations'] if re.fullmatch(row['pattern'], name)),
                            {'kind': 'local-state', 'reason': 'Estado de aplicação ou desktop alternativo; só metadados inventariados.'})
        paths.append({'name': name, **decision})
    enabled = {}
    for scope in ['user', 'system']:
        # Random scope IDs/PIDs change whenever an app opens. Keep these in
        # private snapshots, not in the reproducible service inventory.
        enabled[scope] = [row for row in observed[scope + '_units']['data'] if row['state'] != 'transient']
    coverage = {'schema': 1, 'captured': dt.date.today().isoformat(), 'platform': observed['platform'],
        'requested_packages': sorted(dispositions, key=lambda row: row['name']),
        'configurations': paths,
        'local_programs': observed['paths']['data']['.local/bin'],
        'home_bin': observed['paths']['data'].get('bin', []),
        'application_launchers': observed['paths']['data'].get('.local/share/applications', []),
        'note': 'File contents, accounts, paths inside private app data and service environments are excluded. '
                'Installed dependencies and service states are observations, not automatic enable/install instructions.'}
    return {'rpm.tsv': '\n'.join(rpm) + '\n',
            'services.json': json.dumps({'schema': 1, **enabled}, indent=2, ensure_ascii=False) + '\n',
            'coverage.json': json.dumps(coverage, indent=2, ensure_ascii=False) + '\n'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args(argv)
    files = build()
    for name, text in files.items():
        print(name, len(text.encode()), 'bytes')
        if args.write:
            BASE.mkdir(parents=True, exist_ok=True)
            if name.endswith('.json'):
                workstation.write_json(BASE / name, json.loads(text))
            else:
                workstation.manage.atomic_file(BASE / name, text.encode(), 0o600)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError) as error:
        sys.exit(str(error))
