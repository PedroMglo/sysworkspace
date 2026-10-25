"""Privileged side of the package manager: freeze, verify, strict DNF replay.

Uses the existing system lock and native RPM/DNF history. Package operation
records are separate from reversible file journals and never claim a backup.
"""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile

from . import home_transactions
from .package_review import (Owner, job_directory, load_inputs, offline_state, private_json,
                             review, source_state)
from .package_transactions import RPM_OPTIONS, digest, records_state, regular_bytes, rpm_records
from .paths import safe_path
from .package_records import ACTIVE, STATE, marker, read as read_record
from . import package_native_locks

TERMINAL = {'applied', 'reviewed'}


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def durable(api, path, value, mode=0o644):
    api.no_symlink_parents(path, include_self=False)
    api.write_json(path, value, mode)
    home_transactions.sync_directory(path.parent)


def guard(api, env):
    api.package_guard(env)


def expected_records(before, rows):
    after = set(before)
    for row in rows:
        if row['action'] == 'Replaced':
            if row['nevra'] not in after:
                raise ValueError('A versão a substituir não corresponde ao estado RPM')
            after.remove(row['nevra'])
    after.update(row['nevra'] for row in rows if row['path'])
    return sorted(after)


def check_signatures(directory, inspection, *, root=Path('/'), run=subprocess.run):
    root_option = ['--root', str(root)] if root != Path('/') else []
    for artifact in inspection['artifacts']:
        result = run(['/usr/bin/rpmkeys', *RPM_OPTIONS, *root_option, '--define', '_pkgverify_level all',
                      '--checksig', str(directory / artifact['path'])],
                     capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
        if result.returncode:
            raise ValueError('Um RPM não tem assinatura/digests confiáveis no sistema; não importar chaves automaticamente')


def freeze(source, destination, inspection):
    destination.mkdir(mode=0o700)
    (destination / 'packages').mkdir(mode=0o700)
    raw = regular_bytes(source, 'transaction.json')
    if hashlib.sha256(raw).hexdigest() != inspection['transaction_sha256']:
        raise ValueError('A transação mudou antes do snapshot privado root')
    with (destination / 'transaction.json').open('xb') as output:
        output.write(raw)
        os.fchmod(output.fileno(), 0o600)
        output.flush()
        os.fsync(output.fileno())
    for artifact in inspection['artifacts']:
        selected = safe_path(source, artifact['path'])
        info = selected.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size != artifact['bytes']:
            raise ValueError('O RPM mudou antes do snapshot root')
        descriptor = os.open(selected, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        target = destination / artifact['path']
        h, total = hashlib.sha256(), 0
        with os.fdopen(descriptor, 'rb') as stream, target.open('xb') as output:
            opened = os.fstat(stream.fileno())
            if (opened.st_dev, opened.st_ino, opened.st_ctime_ns) != (info.st_dev, info.st_ino, info.st_ctime_ns):
                raise ValueError('O RPM mudou durante a abertura do snapshot')
            while chunk := stream.read(1024 * 1024):
                total += len(chunk)
                if total > artifact['bytes']:
                    raise ValueError('RPM excede o tamanho revisto')
                h.update(chunk)
                output.write(chunk)
            if (total != artifact['bytes'] or h.hexdigest() != artifact['sha256']
                    or os.fstat(stream.fileno()).st_ctime_ns != opened.st_ctime_ns):
                raise ValueError('Os bytes do RPM diferem da revisão')
            os.fchmod(output.fileno(), 0o600)
            output.flush()
            os.fsync(output.fileno())
    home_transactions.sync_directory(destination / 'packages')
    home_transactions.sync_directory(destination)


def replay_command(directory, manifest, *, root=Path('/'), native_locks=None):
    root_option = ['--installroot=' + str(root)] if root != Path('/') else []
    persist = ['--setopt=persistdir=' + native_locks['dnf_persistdir']] if native_locks else []
    return ['/usr/bin/dnf5', '--no-plugins', *root_option, *persist, '--releasever=' + str(manifest['fedora']),
            '--setopt=reposdir=' + str(directory / 'empty-repositories'),
            '--setopt=logdir=' + str(directory / 'logs'), '--setopt=cachedir=' + str(directory / 'cache'),
            '--setopt=gpgcheck=True', '--setopt=localpkg_gpgcheck=True', '--setopt=keepcache=True', '--cacheonly',
            'replay', str(directory / 'artifacts'), '--assumeyes']


def result(journal, path, *, unchanged=False):
    return dict(schema=1, operation='install-global-rpm', status='already-applied' if unchanged else journal['status'],
        verification_scope='Native DNF result and complete RPM inventory; application runtime and scriptlet data effects not audited',
        operation_id=journal['operation_id'], journal=str(path), package=journal['package'],
        intent=journal['intent'], machine_changed=False if unchanged else journal.get('machine_changed'),
        original_machine_changed=journal.get('machine_changed'), verified=journal.get('verified', False),
        versioning='pending' if journal['intent'] == 'permanent' else 'not-requested',
        native_returncode=journal.get('native_returncode'),
        message=('Instalação já verificada; a transação nativa não foi repetida.' if unchanged else
                 'Instalação verificada; adotar/versionar o requisito continua pendente.' if journal['status'] == 'applied' and journal['intent'] == 'permanent' else
                 'Instalação experimental verificada; nenhum requisito Git foi criado.' if journal['status'] == 'applied' else
                 'Resultado RPM exige revisão; não presumir rollback ou ausência de alterações.'),
        recovery='Consultar este registo e o histórico DNF pela data/pacote; recuperar scriptlets/dados e versões indisponíveis pode exigir intervenção manual. Não usar rollback HOME.')


def execute(api, env, owner, directory, token, acknowledge_critical=False, *, run=subprocess.run, inspect_rpm=None,
            native_locations=package_native_locks.locations, native_locked=package_native_locks.locked):
    """Only the root entrypoint calls this on the host; tests inject a private Env."""
    directory = job_directory(owner, directory)
    envelope = private_json(owner, directory, 'execution.json')
    if (not isinstance(envelope, dict) or envelope.get('token') != token or token != digest({k: v for k, v in envelope.items() if k != 'token'})
            or envelope.get('preparation_directory') != str(directory)):
        raise ValueError('A revisão de execução mudou; avaliar e confirmar novamente')
    operation = env.p(STATE) / directory.name
    path = operation / 'journal.json'
    with api.locked(env):
        # Idempotence is a verified recorded outcome, never an ignore-installed
        # retry of a stale DNF transaction.
        if os.path.lexists(path):
            existing = read_record(path, owner.uid, root=env.root)
            if existing.get('user_uid') != owner.uid or existing.get('token') != token:
                raise ValueError('Este registo pertence a outra revisão; preservar e escolher a operação correta')
            native, context = load_inputs(owner, directory, inspect_rpm=inspect_rpm)
            sources, indices, _ = source_state(owner, context)
            if (existing.get('status') == 'applied' and existing.get('verified') is True
                    and type(existing.get('native_returncode')) is int and existing['native_returncode'] == 0
                    and existing.get('after') == existing.get('expected_after')
                    and records_state(rpm_records(run=run, root=env.root)) == existing['after']
                    and sources == envelope['sources'] and indices == envelope['index']):
                active = marker(env.root)
                finish = bool(active and active['operation_id'] == directory.name
                              and active['status'] in ('running', 'needs-review'))
                if finish:
                    # The journal is durable before the final pointer. Repair
                    # that narrow crash window without invoking DNF again.
                    with native_locked(env.root, package_native_locks.validate(existing.get('native_locks'))):
                        sources, indices, _ = source_state(owner, context)
                        if (read_record(path, owner.uid, root=env.root) != existing or marker(env.root) != active
                                or records_state(rpm_records(run=run, root=env.root)) != existing['after']
                                or sources != envelope['sources'] or indices != envelope['index']):
                            raise ValueError('A finalização RPM mudou; rever o journal sem repetir DNF')
                        durable(api, env.p(ACTIVE), dict(operation_id=directory.name, status='applied'))
                return dict(result(existing, path, unchanged=True), operation_records_changed=finish,
                            finalization='finished' if finish else 'not-needed')
            raise ValueError('Operação já registada ou estado posterior alterado; rever o journal, sem repetir automaticamente')
        guard(api, env)
        previous = api.last(env)
        if previous and previous.get('status') not in api.FINAL:
            raise ValueError('Há uma transação de ficheiros interrompida; usar a recuperação existente primeiro')
        current = review(owner, directory, root=env.root,
            state_reader=lambda: records_state(rpm_records(run=run, root=env.root)), inspect_rpm=inspect_rpm, save=False)
        if current != envelope or not current['ready']:
            raise ValueError('Estado, fontes, plataforma ou atualização offline não permitem aplicar esta revisão')
        if current['critical'] and not acknowledge_critical:
            raise ValueError('Confirmar especificamente os pacotes/ações críticos apresentados nesta revisão')
        native, context = load_inputs(owner, directory, inspect_rpm=inspect_rpm)
        before = rpm_records(run=run, root=env.root)
        expected = expected_records(before, native['inspection']['rows'])
        _, _, values = source_state(owner, context)
        api.no_symlink_parents(operation, include_self=False)
        operation.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
        with tempfile.TemporaryDirectory(prefix='.freeze-', dir=operation.parent) as folder:
            staging = Path(folder)
            freeze(directory / 'transaction', staging / 'artifacts', native['inspection'])
            check_signatures(staging / 'artifacts', native['inspection'], root=env.root, run=run)
            (staging / 'empty-home').mkdir(mode=0o700)
            locks = native_locations(env.root, staging / 'empty-home', run=run)
            package_native_locks.validate(locks)
            # Revalidate authority, index, target and the explicit review after
            # authentication/copying. DNF only sees the verified root snapshot.
            sources, indices, _ = source_state(owner, context)
            if (sources != current['sources'] or indices != current['index'] or offline_state(env.root)['pending']
                    or records_state(rpm_records(run=run, root=env.root)) != native['rpm_state']
                    or private_json(owner, directory, 'execution.json') != envelope):
                raise ValueError('A revisão mudou antes da execução; nenhum comando de instalação iniciado')
            operation.mkdir(mode=0o755)
            os.rename(staging / 'artifacts', operation / 'artifacts')
        for name in ('empty-repositories', 'empty-home', 'logs', 'cache'):
            (operation / name).mkdir(mode=0o700)
        home_transactions.sync_directory(operation.parent)
        durable(api, operation / 'before-rpm.json', before, 0o600)
        durable(api, operation / 'intent.json', context, 0o600)
        journal = dict(schema=1, kind='native-rpm-operation', operation_id=directory.name, status='running',
            started=timestamp(), updated=timestamp(), user_uid=owner.uid, process_id=os.getpid(),
            package=native['request']['package'], candidate=native['request']['candidate'],
            repository=native['request']['repository'], intent=context['intent'], profile=context['profile'],
            critical=current['critical'], critical_acknowledged=bool(acknowledge_critical),
            source_revision=context['revision'], source_hashes=current['sources'],
            token=token, before=records_state(before), expected_after=records_state(expected),
            native_locks=locks,
            rows=native['inspection']['rows'], machine_changed=None, verified=False)
        durable(api, path, journal)
        durable(api, env.p(ACTIVE), dict(operation_id=directory.name, status='running'))
        try:
            with api.shielded(), (operation / 'logs/native-output.log').open('xb') as output:
                os.fchmod(output.fileno(), 0o600)
                native_result = run(replay_command(operation, values['manifests/packages.json'], root=env.root, native_locks=locks),
                    stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT, timeout=900,
                    env=dict(PATH='/usr/bin:/bin', HOME=str(operation / 'empty-home'), LANG='C', LC_ALL='C'))
                output.flush()
                os.fsync(output.fileno())
            after = records_state(rpm_records(run=run, root=env.root))
            verified = native_result.returncode == 0 and after == records_state(expected)
            journal.update(status='applied' if verified else 'needs-review', after=after,
                native_returncode=native_result.returncode, machine_changed=True if verified or after != records_state(before) else None,
                verified=verified)
        except Exception:
            # A failed/terminated command may have run scriptlets even when RPM
            # versions are unchanged. Preserve the uncertainty and native log.
            journal.update(status='needs-review', reason='native-execution-or-verification-unavailable',
                           machine_changed=None, verified=False)
        journal['updated'] = timestamp()
        durable(api, path, journal)
        durable(api, env.p(ACTIVE), dict(operation_id=directory.name, status=journal['status']))
        return result(journal, path)


def root_owner():
    import pwd
    value = os.environ.get('SUDO_UID', '')
    if not value.isdecimal() or int(value) == 0:
        raise ValueError('Esta operação exige sudo do utilizador da estação, com identidade nativa preservada')
    user = pwd.getpwuid(int(value))
    return Owner(user.pw_uid, user.pw_gid, Path(user.pw_dir))


def completed_installation(owner, journal_path, *, root=Path('/')):
    """Read a selected root proof; never authenticate or select the last one."""
    path = Path(journal_path)
    relative = path.relative_to(root / STATE.lstrip('/'))
    if len(relative.parts) != 2 or relative.parts[1] != 'journal.json':
        raise ValueError('Escolher o journal exato da instalação')
    job = job_directory(owner, owner.home / home_transactions.STATE / 'packages/plans' / relative.parts[0])
    safe_path(root, str(path.relative_to(root)))
    info = path.lstat()
    expected_uid = 0 if root == Path('/') else os.geteuid()
    if info.st_uid != expected_uid or info.st_mode & 0o022:
        raise ValueError('O registo não é uma prova do gestor privilegiado')
    record = json.loads(regular_bytes(path.parent, path.name))
    if (record.get('schema') != 1 or record.get('kind') != 'native-rpm-operation'
            or record.get('status') != 'applied' or record.get('verified') is not True
            or record.get('user_uid') != owner.uid or record.get('operation_id') != job.name):
        raise ValueError('O journal não comprova uma instalação concluída deste utilizador')
    from .package_closure import pending_record
    active = marker(root)
    pending = pending_record(path, owner.uid, root=root)
    if (active and active['operation_id'] == job.name and active['status'] != 'applied'
            or pending and pending['status'] == 'prepared'):
        raise ValueError('Finalizar os registos desta operação antes de continuar a adoção')
    context = private_json(owner, job, 'context.json')
    envelope = private_json(owner, job, 'execution.json')
    if (envelope.get('token') != record['token']
            or digest({k: v for k, v in envelope.items() if k != 'token'}) != record['token']
            or envelope.get('context_sha256') != digest(context) or context.get('intent') != 'permanent'):
        raise ValueError('A intenção da instalação mudou; não adotar silenciosamente outra proposta')
    return dict(record=record, context=context)
