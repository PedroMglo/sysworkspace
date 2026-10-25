"""DNF5 stored transactions: strict public contract, not a package solver.

DNF owns resolution, downloaded artifacts, RPM transactions and native history.
These adapters review that exact scope and never parse human DNF output.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

from .package_selection import name
from .paths import safe_path

LIMIT = 2 * 1024 * 1024
RPM_LIMIT = 2 * 1024 * 1024 * 1024
TOTAL_LIMIT = 4 * RPM_LIMIT
MAX_PACKAGES = 512
RPM_OPTIONS = ['--noplugins', '--rcfile', '/usr/lib/rpm/rpmrc', '--macros', '/usr/lib/rpm/macros']
INBOUND = {'Install', 'Upgrade', 'Downgrade', 'Reinstall'}
OUTBOUND = {'Replaced'}
REASONS = {'User', 'Dependency', 'Weak Dependency', 'Group', 'External User', 'Clean', 'None'}
REPOSITORY = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.:+-]{0,199}')
NEVRA = re.compile(r'(?P<name>[A-Za-z0-9][A-Za-z0-9+_.-]*)-'
                   r'(?:(?P<epoch>[0-9]+):)?(?P<version>[A-Za-z0-9_+.~^]+)-'
                   r'(?P<release>[A-Za-z0-9_+.~^]+)\.(?P<arch>[A-Za-z0-9_]+)')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def identity(nevra):
    if not isinstance(nevra, str) or len(nevra) > 512 or not (match := NEVRA.fullmatch(nevra)):
        raise ValueError('Identidade NEVRA inválida; não aceitar padrões, caminhos ou provides')
    row = match.groupdict()
    row['epoch'] = row['epoch'] or '0'
    row['evra'] = row['epoch'] + ':' + row['version'] + '-' + row['release'] + '.' + row['arch']
    row['nevra'] = row['name'] + '-' + row['evra']
    return row


def repository(value):
    if not isinstance(value, str) or not REPOSITORY.fullmatch(value):
        raise ValueError('Selecionar um ID de repositório exato, sem URL ou padrão')
    return value


def stored_repository(value):
    if value == '@System':
        return value
    if not isinstance(value, str) or not value.startswith('@stored_transaction(') or not value.endswith(')'):
        raise ValueError('A origem não corresponde a uma transação guardada pelo DNF5')
    return repository(value[len('@stored_transaction('):-1])


def unique_object(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError('Campos JSON duplicados na transação nativa')
        data[key] = value
    return data


def parse_transaction(raw, requested, origin):
    """Normalize supported schema 1.0; removals/obsoletions need another review."""
    name(requested)
    repository(origin)
    if not isinstance(raw, bytes) or len(raw) > LIMIT:
        raise ValueError('Transação DNF ausente ou demasiado grande')
    data = json.loads(raw, object_pairs_hook=unique_object)
    if (not isinstance(data, dict) or set(data) != {'version', 'rpms'} or data['version'] != '1.0'
            or not isinstance(data['rpms'], list) or len(data['rpms']) > MAX_PACKAGES):
        raise ValueError('Schema DNF não suportado; preservar a preparação e rever a versão nativa')
    rows, seen = [], set()
    for spec in data['rpms']:
        if not isinstance(spec, dict) or not {'nevra', 'action', 'reason', 'repo_id'} <= spec.keys():
            raise ValueError('Registo DNF incompleto')
        action = spec['action']
        if not isinstance(action, str) or action not in INBOUND | OUTBOUND:
            raise ValueError('A transação inclui remoção/ação que exige revisão separada')
        inbound = action in INBOUND
        expected = {'nevra', 'action', 'reason', 'repo_id'} | ({'package_path'} if inbound else set())
        if set(spec) != expected or not isinstance(spec['reason'], str) or spec['reason'] not in REASONS:
            raise ValueError('Campos/razão DNF não suportados')
        item = identity(spec['nevra'])
        repo = stored_repository(spec['repo_id'])
        if (item['nevra'], action) in seen or (repo == '@System') == inbound:
            raise ValueError('Registo DNF duplicado ou origem incompatível com a ação')
        seen.add((item['nevra'], action))
        relative = None
        if inbound:
            value = spec['package_path']
            if not isinstance(value, str):
                raise ValueError('Caminho RPM não é texto')
            path = Path(value)
            if (path.is_absolute() or '..' in path.parts or len(path.parts) != 2 or path.parts[0] != 'packages'
                    or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:+~^-]{0,511}\.rpm', path.name)):
                raise ValueError('RPM tem de ser um ficheiro imediato do diretório packages da transação')
            relative = path.as_posix()
        rows.append(dict(name=item['name'], nevra=item['nevra'], evra=item['evra'], arch=item['arch'],
            action=action, reason=spec['reason'], repository=repo, path=relative))
    requested_rows = [r for r in rows if r['name'] == requested and r['action'] in INBOUND]
    if rows and (len(requested_rows) != 1 or requested_rows[0]['repository'] != origin):
        raise ValueError('O solver mudou o pacote/origem explicitamente escolhidos')
    incoming = {r['name'] for r in rows if r['action'] in {'Upgrade', 'Downgrade', 'Reinstall'}}
    if any(r['action'] == 'Replaced' and r['name'] not in incoming for r in rows):
        raise ValueError('Substituição de outro pacote/obsoletion exige revisão de remoção separada')
    paths = [r['path'] for r in rows if r['path']]
    if len(paths) != len(set(paths)):
        raise ValueError('Dois registos apontam ao mesmo RPM')
    return rows


def regular_bytes(root, relative, *, limit=LIMIT):
    path = safe_path(root, relative)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > limit or before.st_nlink != 1:
        raise ValueError('Artefacto tem de ser regular, limitado e sem hardlinks')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        if (before.st_dev, before.st_ino, before.st_ctime_ns) != (opened.st_dev, opened.st_ino, opened.st_ctime_ns):
            raise ValueError('O artefacto mudou durante a abertura')
        data = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
        if after.st_ctime_ns != opened.st_ctime_ns or len(data) > limit:
            raise ValueError('O artefacto mudou durante a leitura ou excede o limite')
    return data


def artifact_fingerprint(root, relative):
    """Hash without loading a large RPM into memory; no links or recursion."""
    path = safe_path(root, relative)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > RPM_LIMIT:
        raise ValueError('RPM inválido, com hardlinks ou demasiado grande')
    h = hashlib.sha256()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev, opened.st_ino, opened.st_ctime_ns) != (info.st_dev, info.st_ino, info.st_ctime_ns):
            raise ValueError('RPM mudou durante a abertura')
        total = 0
        while chunk := stream.read(1024 * 1024):
            total += len(chunk)
            if total > RPM_LIMIT:
                raise ValueError('RPM excede o limite')
            h.update(chunk)
        if os.fstat(stream.fileno()).st_ctime_ns != opened.st_ctime_ns or total != opened.st_size:
            raise ValueError('RPM mudou durante a leitura')
    return dict(path=relative, bytes=total, sha256=h.hexdigest())


def rpm_identity(path, *, run=subprocess.run):
    command = ['/usr/bin/rpm', *RPM_OPTIONS, '-qp', '--qf', '%{NAME}\t%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n', str(path)]
    result = run(command, capture_output=True, stdin=subprocess.DEVNULL, timeout=15)
    if result.returncode or len(result.stdout) > 4096:
        raise ValueError('Não foi possível verificar a identidade do RPM preparado')
    fields = result.stdout.decode('utf-8').strip().split('\t')
    if len(fields) != 2:
        raise ValueError('Metadados RPM inválidos')
    return identity(fields[0] + '-' + fields[1])['nevra']


def rpm_records(*, run=subprocess.run, root=Path('/')):
    arguments = ['--root', str(root)] if root != Path('/') else []
    result = run(['/usr/bin/rpm', *RPM_OPTIONS, *arguments, '-qa', '--qf',
                  '%{NAME}\t%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n'],
                 capture_output=True, stdin=subprocess.DEVNULL, timeout=20)
    if result.returncode or len(result.stdout) > LIMIT:
        raise ValueError('Estado RPM indisponível; não autorizar instalação por dados antigos')
    rows = []
    for line in result.stdout.decode('utf-8').splitlines():
        fields = line.split('\t')
        if len(fields) != 2:
            raise ValueError('Metadados RPM globais incompletos')
        if fields[0] == 'gpg-pubkey' and re.fullmatch(r'0:[0-9a-f]+-[0-9a-f]+\.\(none\)', fields[1]):
            rows.append(line)
        else:
            try:
                rows.append(identity(fields[0] + '-' + fields[1])['nevra'])
            except ValueError:
                # RPM can contain third-party VERSIONs outside DNF's supported
                # selectable NEVRA contract. Preserve their exact observation
                # in the global fingerprint; never reinterpret it as a candidate.
                if (len(line) > 512 or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9+_.-]{0,199}', fields[0])
                        or not re.fullmatch(r'[0-9]+:[A-Za-z0-9_+.~^-]+-[A-Za-z0-9_+.~^]+\.[A-Za-z0-9_]+', fields[1])):
                    raise
                rows.append(line)
    if not rows or len(rows) != len(set(rows)):
        raise ValueError('Consulta RPM vazia ou ambígua; não presumir ausência de pacotes')
    return sorted(rows)


def records_state(rows):
    return dict(sha256=digest(rows), count=len(rows))


def inspect_directory(directory, requested, origin, *, inspect_rpm=rpm_identity):
    """Validate the stored transaction against actual RPM headers and bytes."""
    raw = regular_bytes(directory, 'transaction.json')
    rows = parse_transaction(raw, requested, origin)
    artifacts, total = [], 0
    for row in rows:
        if not row['path']:
            continue
        artifact = artifact_fingerprint(directory, row['path'])
        total += artifact['bytes']
        if total > TOTAL_LIMIT:
            raise ValueError('A preparação excede o limite de espaço suportado')
        if inspect_rpm(directory / row['path']) != row['nevra']:
            raise ValueError('O cabeçalho RPM difere da identidade avaliada pelo DNF')
        # A parser opening the package must see the same bytes as this review.
        if artifact_fingerprint(directory, row['path']) != artifact:
            raise ValueError('RPM mudou durante a validação do cabeçalho')
        artifacts.append(artifact)
    return dict(schema=1, native_schema='1.0', rows=rows, artifacts=artifacts,
        transaction_sha256=hashlib.sha256(raw).hexdigest(), download_bytes=total)
