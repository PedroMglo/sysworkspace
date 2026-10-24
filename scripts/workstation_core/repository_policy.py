"""Selected configured repository options, resolved by libdnf5 in a read-only sandbox.

No package metadata, URLs, authentication getters, plugins or transaction methods.
The source parser only reads explicit desired exclusions; libdnf5 owns precedence.
"""
import configparser
import json
from pathlib import Path
import re
import subprocess
import sys

TARGET = '/etc/dnf/repos.override.d/99-config_manager.repo'
REPO_ID = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.:-]{0,127}\Z')
PATTERN = re.compile(r'[A-Za-z0-9_*?.+:-]{1,256}\Z')
FIELDS = {'id', 'enabled', 'priority', 'exclude_pkgs', 'include_pkgs', 'pkg_gpgcheck', 'repo_gpgcheck', 'excludes_disabled'}
LIMIT = 1024 * 1024
SCOPE = 'libdnf5-configured-options; plugins, environment/CLI overrides, metadata and transactions excluded'


def selection(ids):
    if not isinstance(ids, (list, tuple)) or len(ids) > 128:
        raise ValueError('Unsupported repository selection')
    if any(not isinstance(name, str) or not REPO_ID.fullmatch(name) for name in ids):
        raise ValueError('Repository IDs must be exact public identifiers')
    return sorted(set(ids))


def patterns(values):
    if not isinstance(values, list) or len(values) > 256 or any(
            not isinstance(value, str) or not PATTERN.fullmatch(value) for value in values):
        raise ValueError('Unsupported selected package patterns')
    return sorted(set(values))


def validate(rows):
    if not isinstance(rows, list) or len(rows) > 256:
        raise ValueError('Unsupported repository option response')
    result = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != FIELDS:
            raise ValueError('Unsupported repository option fields')
        selection([row['id']])
        if (any(type(row[key]) is not bool for key in ('enabled', 'pkg_gpgcheck', 'repo_gpgcheck', 'excludes_disabled'))
                or type(row['priority']) is not int or not 1 <= row['priority'] <= 2147483647):
            raise ValueError('Unsupported repository option types')
        result.append(dict(row, exclude_pkgs=patterns(row['exclude_pkgs']), include_pkgs=patterns(row['include_pkgs'])))
    if len({row['id'] for row in result}) != len(result):
        raise ValueError('Ambiguous repository option response')
    return sorted(result, key=lambda row: row['id'])


def library_rows(base_factory, query_factory, ids, glob_comparison=None):
    """Use native configuration loading/override resolution, never a package sack load."""
    ids = selection(ids)
    base = base_factory()
    base.load_config()
    config = base.get_config()
    config.get_plugins_option().set(False)
    for name, value in (('cachedir', '/tmp/dnf-cache'), ('persistdir', '/tmp/dnf-state'), ('logdir', '/tmp/dnf-log')):
        getattr(config, 'get_' + name + '_option')().set(value)
    base.setup()
    base.get_repo_sack().create_repos_from_system_configuration()
    # Let the native repository query match configured disable_excludes globs.
    # "main" bypasses global exclusions only; these checks own repo exclusions.
    bypass = list(config.get_disable_excludes_option().get_value())
    if len(bypass) > 256 or any(not isinstance(value, str) or len(value) > 256 for value in bypass):
        raise ValueError('Unsupported exclusion bypass configuration')
    bypass = [value for value in bypass if value != 'main']
    disabled = set()
    if bypass:
        query = query_factory(base)
        query.filter_id(bypass, glob_comparison)
        disabled = {repo.get_id() for repo in query}
    rows = []
    for repo in query_factory(base):
        name = repo.get_id()
        if ids and name not in ids:
            continue
        current = repo.get_config()
        rows.append(dict(id=name, excludes_disabled=name in disabled, enabled=current.get_enabled_option().get_value(),
            priority=current.get_priority_option().get_value(),
            exclude_pkgs=list(current.get_excludepkgs_option().get_value()),
            include_pkgs=list(current.get_includepkgs_option().get_value()),
            pkg_gpgcheck=current.get_pkg_gpgcheck_option().get_value(),
            repo_gpgcheck=current.get_repo_gpgcheck_option().get_value()))
        if len(rows) > 256:
            raise ValueError('Repository response exceeds supported scope')
    return validate(rows)


def sandbox_command(ids):
    ids = selection(ids)
    return ['/usr/bin/bwrap', '--ro-bind', '/', '/', '--unshare-all', '--die-with-parent', '--new-session',
        '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp', '--tmpfs', '/run', '--dir', '/tmp/home',
        '--clearenv', '--setenv', 'HOME', '/tmp/home', '--setenv', 'LC_ALL', 'C',
        '--setenv', 'PATH', '/usr/bin:/bin', '/usr/bin/python3', '-I', str(Path(__file__).resolve()), '--worker', *ids]


def collect(ids=(), run=None):
    ids = selection(ids)
    report = dict(schema=1, classification='OBSERVED', scope=SCOPE, requested=ids,
                  complete=False, repositories=None, missing=None)
    try:
        result = (run or subprocess.run)(sandbox_command(ids), stdin=subprocess.DEVNULL,
            capture_output=True, text=True, timeout=15, env={'PATH':'/usr/bin:/bin', 'LC_ALL':'C'})
        if result.returncode or not isinstance(result.stdout, str) or len(result.stdout.encode()) > LIMIT:
            raise ValueError('Repository query failed or exceeded limits')
        rows = validate(json.loads(result.stdout))
        if ids and any(row['id'] not in ids for row in rows):
            raise ValueError('Unselected repository in response')
        report.update(complete=True, repositories=rows, missing=sorted(set(ids) - {row['id'] for row in rows}))
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        report['reason'] = 'Configured repository options unavailable or unsupported; not evidence of absence. Requires bwrap and system Python libdnf5 bindings'
    return report


def audit_data():
    report = collect()
    if not report['complete']:
        raise ValueError('Selected configured repository options unavailable')
    return report


def definitions(root, manifest):
    from .sources import system_source

    result = []
    for entry in manifest['files']:
        if entry['path'] != TARGET:
            continue
        source = system_source(root, entry)
        text = source.read_text()
        if len(text.encode()) > LIMIT:
            raise ValueError('Repository policy source exceeds supported scope')
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        try:
            parser.read_string(text)
        except configparser.Error as exc:
            raise ValueError('Unsupported repository policy source syntax') from exc
        if parser.defaults():
            raise ValueError('Repository policy defaults need an explicit adapter')
        for name in parser.sections():
            selection([name])
            if set(parser[name]) != {'excludepkgs'}:
                raise ValueError('Repository policy adapter supports explicit exclusions only')
            # This source deliberately supports comma/whitespace-separated public
            # package patterns, not general libdnf syntax or override resolution.
            expected = patterns(re.split(r'[\s,]+', parser[name]['excludepkgs'].strip()))
            result.append(dict(id='check:dnf:' + name + ':excludepkgs',
                name='Configured package exclusions for ' + name, domain='packages', group=entry['group'],
                verifier='dnf-repository-option', comparison_scope=SCOPE, repository=name,
                desired=expected, evidence=[dict(resource='system:' + TARGET,
                    path=str(source.relative_to(root)), section=name, option='excludepkgs')]))
    return result


def observe(resource, root=None):
    try:
        report = collect([resource['repository']])
        if not report['complete']:
            return dict(status='unknown', current=None, reason=report['reason'])
        if report['missing']:
            return dict(status='excluded', current=None,
                reason='Conditional exclusion policy; repository not configured. An override section does not declare its installation; repository presence has a separate resource')
        row, = report['repositories']
        current = row['exclude_pkgs']
        missing = sorted(set(resource['desired']) - set(current))
        return dict(status='drift' if missing or row['excludes_disabled'] else 'ok',
            current=dict(exclude_pkgs=current, excludes_disabled=row['excludes_disabled']),
            reason=('Repository exclusions bypassed by configured disable_excludes; ' if row['excludes_disabled'] else
                'Declared exclusion patterns missing; ' if missing else 'Declared exclusion patterns present; additional patterns are informational; ')
                + 'configured options only, not installer origin, package selection, runtime CLI flags, availability or driver/VPN behavior')
    except (ValueError, KeyError, TypeError):
        return dict(status='unknown', current=None, reason='Repository policy verification unavailable or unsupported')


if __name__ == '__main__':
    # Private fixed worker used only inside sandbox_command; never accepts paths
    # or mutation commands. Do not print exception text containing native inputs.
    try:
        if len(sys.argv) < 2 or sys.argv[1] != '--worker':
            raise ValueError('Unsupported invocation')
        import libdnf5.base
        import libdnf5.common
        import libdnf5.repo

        print(json.dumps(library_rows(libdnf5.base.Base, libdnf5.repo.RepoQuery, sys.argv[2:], libdnf5.common.QueryCmp_GLOB)))
    except Exception:
        print('Selected repository configuration unavailable', file=sys.stderr)
        sys.exit(2)
