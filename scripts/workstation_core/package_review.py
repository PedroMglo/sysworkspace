"""Owner-bound reviews of prepared DNF data, usable unprivileged and at root.

Only declared public authority files and selected package artifacts are read.
No historical code, user Git helpers, remote requests or authentication.
"""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import tempfile
import tomllib

from . import home_transactions
from .package_preparation import STATE, Request
from .package_selection import validate_requirements
from .package_policy import validate as validate_capture_policy
from .package_transactions import digest, inspect_directory, records_state, regular_bytes, rpm_records, unique_object
from .paths import safe_path

AUTHORITIES = ('manifests/packages.json', 'manifests/catalog.json', 'manifests/capture-policy.json')
OFFLINE_STATE = 'usr/lib/sysimage/libdnf5/offline/offline-transaction-state.toml'
CRITICAL_DOMAINS = {'networking', 'security', 'hardware', 'storage', 'system', 'services', 'containers'}
ENGINE_FILES = ('system_root.py', 'workstation_core/package_execution.py', 'workstation_core/package_review.py',
                'workstation_core/package_records.py', 'workstation_core/package_native_locks.py',
                'workstation_core/package_closure.py',
                'workstation_core/package_preparation.py', 'workstation_core/package_transactions.py',
                'workstation_core/package_selection.py', 'workstation_core/package_policy.py',
                'workstation_core/package_metadata.py',
                'workstation_core/review_metadata.py', 'workstation_core/home_transactions.py',
                'workstation_core/home_metadata.py', 'workstation_core/paths.py')


def engine_fingerprint():
    engine = Path(__file__).resolve().parents[1]
    return digest({name: hashlib.sha256(regular_bytes(engine, name)).hexdigest() for name in ENGINE_FILES})


@dataclass(frozen=True)
class Owner:
    uid: int
    gid: int
    home: Path


def job_directory(owner, directory):
    directory = Path(directory)
    if not owner.home.is_absolute() or not directory.is_absolute():
        raise ValueError('HOME e preparação têm de ser absolutos')
    relative = directory.relative_to(safe_path(owner.home, STATE + '/plans'))
    if len(relative.parts) != 1 or not re.fullmatch('[0-9a-f]{32}', relative.name):
        raise ValueError('Escolher uma preparação exata deste utilizador')
    safe_path(owner.home, str(directory.relative_to(owner.home)))
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != owner.uid or info.st_mode & 0o077:
        raise ValueError('A preparação não é um diretório privado do utilizador')
    return directory


def private_json(owner, directory, name):
    path = safe_path(directory, name)
    info = path.lstat()
    if info.st_uid != owner.uid or info.st_mode & 0o077:
        raise ValueError('Metadados da preparação não são privados do utilizador')
    return json.loads(regular_bytes(directory, name), object_pairs_hook=unique_object)


def write_review(path, data):
    descriptor, temporary = tempfile.mkstemp(prefix='.review-', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            json.dump(data, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        home_transactions.sync_directory(path.parent)
    finally:
        if os.path.lexists(temporary):
            os.unlink(temporary)


def git_data(root, *args, owner):
    env = dict(PATH='/usr/bin:/bin', HOME=str(owner.home), LANG='C', LC_ALL='C',
               GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null', GIT_OPTIONAL_LOCKS='0')
    credentials = dict(user=owner.uid, group=owner.gid, extra_groups=[]) if os.geteuid() != owner.uid else {}
    command = ['/usr/bin/git', '--no-pager', '--literal-pathspecs', '-c', 'core.fsmonitor=false',
               '-c', 'core.untrackedCache=false', '-C', str(root), *args]
    result = subprocess.run(command, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=10, **credentials)
    if result.returncode or len(result.stdout) > 2 * 1024 * 1024:
        raise ValueError('Referência/índice Git indisponível; preservar a preparação')
    return result.stdout.decode('utf-8')


def offline_state(root=Path('/')):
    try:
        marker = False
        for path in ('system-update', 'etc/system-update'):
            try:
                safe_path(root, path).lstat()
            except FileNotFoundError:
                continue
            marker = True
            break
        path = safe_path(root, OFFLINE_STATE)
        try:
            path.lstat()
        except FileNotFoundError:
            return dict(pending=marker, status='scheduled' if marker else 'absent')
        raw = regular_bytes(root, OFFLINE_STATE, limit=65536)
        value = tomllib.loads(raw.decode()).get('offline-transaction-state', {})
        status = value.get('status') if isinstance(value, dict) else None
        known = {'download-incomplete', 'download-complete', 'ready', 'transaction-incomplete'}
        return dict(pending=True, status=status if isinstance(status, str) and status in known else 'unknown')
    except (OSError, ValueError, UnicodeError):
        return dict(pending=True, status='unavailable')


def critical_effects(rows, manifest, metadata, capture_policy):
    validate_capture_policy(capture_policy)
    owners = {p: g for g, spec in manifest['grupos'].items() for p in spec['pacotes']}
    if len(owners) != sum(len(spec['pacotes']) for spec in manifest['grupos'].values()):
        raise ValueError('Um pacote tem vários grupos/responsáveis; conciliar antes de instalar')
    domains = metadata.get('package_domains', {})
    allowed = CRITICAL_DOMAINS | {'packages', 'desktop', 'development', 'automation'}
    if (not isinstance(domains, dict) or any(not isinstance(key, str) or not isinstance(value, str) or value not in allowed for key, value in domains.items())
            or not isinstance(capture_policy.get('packages'), list)):
        raise ValueError('Metadados de risco/domínio inválidos; não assumir ausência de impacto crítico')
    result = []
    for row in rows:
        domain = domains.get(owners.get(row['name']), 'packages')
        base = any(rule.get('kind') == 'base' and re.fullmatch(rule['pattern'], row['name'])
                   for rule in capture_policy.get('packages', []))
        if domain in CRITICAL_DOMAINS or base or row['action'] in {'Upgrade', 'Downgrade', 'Reinstall'}:
            result.append(dict(package=row['name'], action=row['action'], domain=domain,
                reason='Pacote base/boot' if base else 'Versão existente vai mudar' if row['action'] != 'Install'
                else 'Domínio crítico declarado'))
    return result


def load_inputs(owner, directory, *, inspect_rpm=None):
    directory = job_directory(owner, directory)
    native = private_json(owner, directory, 'plan.json')
    context = private_json(owner, directory, 'context.json')
    if (not isinstance(native, dict) or native.get('schema') != 1 or native.get('status') != 'prepared'
            or native.get('preparation_directory') != str(directory)
            or native.get('token') != digest({k: v for k, v in native.items() if k not in ('token', 'captured_at')})):
        raise ValueError('O plano DNF mudou ou não está preparado')
    keys = {'schema', 'checkout', 'revision', 'package_manifest_sha256', 'package_index', 'profile', 'engine_sha256',
            'intent', 'group', 'version_policy', 'purpose'}
    if (not isinstance(context, dict) or set(context) != keys or type(context['schema']) is not int or context['schema'] != 1
            or not isinstance(context['checkout'], str) or not isinstance(context['revision'], str)
            or not re.fullmatch('[0-9a-f]{40,64}', context['revision'])
            or not isinstance(context['package_manifest_sha256'], str)
            or not re.fullmatch('[0-9a-f]{64}', context['package_manifest_sha256'])
            or not isinstance(context['package_index'], dict)
            or context['intent'] not in ('experimental', 'permanent') or context['profile'] not in ('original', 'portable')):
        raise ValueError('A intenção/perfil da instalação é inválida')
    if context['engine_sha256'] != engine_fingerprint():
        raise ValueError('O código do gestor mudou desde a preparação; avaliar novamente antes de instalar')
    request = native['request']
    if not isinstance(request, dict) or set(request) != {'package', 'repository', 'candidate', 'protected'}:
        raise ValueError('Seleção RPM inválida')
    parsed = Request(request['package'], request['repository'], request['candidate'], tuple(request['protected']))
    if parsed.data() != request:
        raise ValueError('Seleção RPM não é canónica')
    inspected = inspect_directory(directory / 'transaction', request['package'], request['repository'],
        **({'inspect_rpm': inspect_rpm} if inspect_rpm else {}))
    if inspected != native['inspection'] or not inspected['rows']:
        raise ValueError('Artefactos/seleção mudaram ou não há uma transação a executar')
    selected = [row for row in inspected['rows'] if row['name'] == request['package'] and row['path']]
    if len(selected) != 1 or selected[0]['nevra'] != parsed.data()['candidate']:
        raise ValueError('A versão/arquitetura dos RPM difere da escolha explícita')
    if any(row['name'] in request['protected'] for row in inspected['rows']):
        raise ValueError('A transação afeta uma receita protegida')
    return native, context


def source_state(owner, context):
    root = Path(context['checkout'])
    if not root.is_absolute():
        raise ValueError('Checkout inválido')
    safe_path(root, AUTHORITIES[0])
    sources, values, indices = {}, {}, {}
    for relative in AUTHORITIES:
        path = safe_path(root, relative)
        info = path.lstat()
        if info.st_uid != owner.uid or info.st_mode & 0o022:
            raise ValueError('Fonte pública não pertence ao utilizador ou permite outros escritores')
        raw = regular_bytes(root, relative)
        sources[relative] = hashlib.sha256(raw).hexdigest()
        values[relative] = json.loads(raw, object_pairs_hook=unique_object)
        if not isinstance(values[relative], dict):
            raise ValueError('Fonte de política não é um objeto JSON')
        indices[relative] = git_data(root, 'ls-files', '--stage', '-z', '--', relative, owner=owner)
    if git_data(root, 'rev-parse', '--verify', 'HEAD', owner=owner).strip() != context['revision']:
        raise ValueError('A referência Git mudou; rever antes de instalar')
    if sources[AUTHORITIES[0]] != context['package_manifest_sha256']:
        raise ValueError('O manifesto mudou desde a preparação; preservar e conciliar')
    mode, oid, stage_and_path = indices[AUTHORITIES[0]].split(' ', 2)
    if dict(mode=mode, object=oid, stage=stage_and_path.split('\t', 1)[0]) != context['package_index']:
        raise ValueError('A proposta staged do manifesto mudou; rever a instalação')
    manifest = values[AUTHORITIES[0]]
    validate_requirements(manifest)
    return sources, indices, values


def review(owner, directory, *, root=Path('/'), state_reader=None, inspect_rpm=None, save=True):
    native, context = load_inputs(owner, directory, inspect_rpm=inspect_rpm)
    sources, indices, values = source_state(owner, context)
    manifest = values[AUTHORITIES[0]]
    if sorted(manifest.get('manual_packages', [])) != native['request']['protected']:
        raise ValueError('Os gestores/receitas protegidos mudaram')
    osinfo = platform.freedesktop_os_release()
    target = dict(fedora=manifest.get('fedora'), architecture=manifest.get('architecture'))
    compatible = (osinfo.get('ID') == 'fedora' and str(target['fedora']) == osinfo.get('VERSION_ID')
                  and target['architecture'] == platform.machine())
    state = state_reader() if state_reader else records_state(rpm_records(root=root))
    offline = offline_state(root)
    critical = critical_effects(native['inspection']['rows'], manifest, values[AUTHORITIES[1]], values[AUTHORITIES[2]])
    body = dict(schema=1, operation='execute-global-installation', preparation_directory=str(directory),
        native_token=native['token'], context_sha256=digest(context), sources=sources, index=indices,
        platform=target, platform_compatible=compatible, rpm_state=state, offline=offline, critical=critical)
    body['rpm_unchanged'] = state == native['rpm_state']
    body['ready'] = compatible and state == native['rpm_state'] and not offline['pending']
    body['token'] = digest(body)
    if save:
        write_review(Path(directory) / 'execution.json', body)
    return body
