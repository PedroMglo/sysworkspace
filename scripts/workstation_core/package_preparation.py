"""Prepare a native DNF5 plan in a bounded writable area, never the active OS.

Metadata/RPM downloads are an explicit action. Bubblewrap keeps the host root
read-only even if a future DNF accidentally stops honoring --store. No sudo.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import uuid

from . import home_transactions
from .package_selection import name
from .package_transactions import LIMIT, digest, identity, inspect_directory, records_state, repository, rpm_records
from .paths import safe_path

STATE = home_transactions.STATE + '/packages'


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def rpm_state(*, run=subprocess.run):
    return records_state(rpm_records(run=run))


@dataclass(frozen=True)
class Request:
    package: str
    repository: str
    candidate: str
    protected: tuple = ()

    def validate(self):
        name(self.package)
        repository(self.repository)
        selected = identity(self.candidate)
        if (selected['name'] != self.package or not isinstance(self.protected, tuple)
                or len(self.protected) > 64 or len(self.protected) != len(set(self.protected))):
            raise ValueError('Candidato não corresponde ao nome RPM exato escolhido')
        for package in self.protected:
            name(package)
        if self.package in self.protected:
            raise ValueError('O pacote pertence a um gestor/receita protegido')
        return selected

    def data(self):
        self.validate()
        return dict(package=self.package, repository=self.repository, candidate=identity(self.candidate)['nevra'],
                    protected=sorted(set(self.protected)))


class Preparation:
    def __init__(self, home, *, runner=subprocess.run, state_reader=rpm_state):
        self.home, self.runner, self.state_reader = home, runner, state_reader

    def allocate(self):
        if not shutil.which('bwrap') or not Path('/usr/bin/dnf5').is_file():
            raise ValueError('Preparação isolada exige bubblewrap e DNF5; usar o gestor técnico sem fingir uma simulação')
        with home_transactions.locked(self.home):
            base = safe_path(self.home, STATE)
            home_transactions.makedirs(base)
            for folder in (base, base / 'cache', base / 'plans'):
                if not folder.exists():
                    folder.mkdir(mode=0o700)
                info = folder.lstat()
                if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                    raise ValueError('Diretório de preparação inseguro; preservar e rever permissões')
            job = safe_path(self.home, STATE + '/plans/' + uuid.uuid4().hex)
            job.mkdir(mode=0o700)
            (job / 'logs').mkdir(mode=0o700)
            (job / 'persist').mkdir(mode=0o700)
        return base / 'cache', job

    def command(self, cache, job, arguments, network):
        argv = ['bwrap', '--ro-bind', '/', '/', '--tmpfs', '/tmp', '--bind', str(cache), str(cache),
            '--bind', str(job), str(job), '--dev', '/dev', '--proc', '/proc',
            '--unshare-pid', '--unshare-ipc', '--die-with-parent', '--new-session']
        if not network:
            argv.append('--unshare-net')
        argv += ['/usr/bin/dnf5', '--no-plugins', '--setopt=cachedir=' + str(cache),
            '--setopt=logdir=' + str(job / 'logs'), '--setopt=persistdir=' + str(job / 'persist'),
            '--setopt=build_cache=False']
        if not network:
            argv.append('--cacheonly')
        return argv + arguments

    def run(self, cache, job, arguments, network=False, timeout=30):
        environment = dict(os.environ, LC_ALL='C', LANG='C')
        # No credential/input prompt is possible in a planning query.
        return self.runner(self.command(cache, job, arguments, network), stdin=subprocess.DEVNULL,
            capture_output=True, env=environment, timeout=timeout)

    def candidates(self, package, origin, *, download_metadata=False):
        name(package)
        repository(origin)
        cache, job = self.allocate()
        result = self.run(cache, job, ['--repo=' + origin, 'repoquery', '--available',
            '--qf', '%{name}\t%{evr}.%{arch}\t%{repoid}\n', package], download_metadata)
        if result.returncode:
            return dict(schema=1, status='metadata-unavailable', candidates=[], captured_at=timestamp(),
                metadata_download_authorized=download_metadata,
                reason='Não foi possível consultar esta origem no âmbito autorizado. Ausência de dados não prova ausência da aplicação.')
        if len(result.stdout) > LIMIT:
            raise ValueError('Lista de candidatos excede o limite; escolher uma origem mais específica')
        candidates = {}
        for line in result.stdout.decode('utf-8').splitlines():
            fields = line.split('\t')
            if len(fields) != 3 or fields[0] != package or fields[2] != origin:
                raise ValueError('Consulta de candidatos não devolveu identidades/origem exatas')
            row = identity(fields[0] + '-' + fields[1])
            candidates[row['nevra']] = dict(package=package, candidate=row['nevra'], evra=row['evra'],
                architecture=row['arch'], repository=origin)
        return dict(schema=1, status='queried', candidates=[candidates[key] for key in sorted(candidates)],
            captured_at=timestamp(), metadata_download_authorized=download_metadata,
            scope='Metadados desta origem; versões não ordenadas por preferência e nenhuma escrita no sistema')

    def repositories(self):
        cache, job = self.allocate()
        result = self.run(cache, job, ['repo', 'list', '--enabled', '--json'])
        if result.returncode:
            return dict(schema=1, status='repositories-unavailable', repositories=[], captured_at=timestamp(),
                reason='Não foi possível consultar as origens configuradas; nenhuma foi acrescentada ou ativada.')
        if len(result.stdout) > LIMIT:
            raise ValueError('Lista de origens demasiado grande')
        data = json.loads(result.stdout)
        if not isinstance(data, list) or len(data) > 512:
            raise ValueError('Formato da lista de origens não suportado')
        repositories, seen = [], set()
        for item in data:
            if (not isinstance(item, dict) or item.get('is_enabled') is not True
                    or not isinstance(item.get('name'), str) or len(item['name']) > 1024):
                raise ValueError('Metadados de origem inválidos')
            identifier = repository(item.get('id'))
            if identifier in seen:
                raise ValueError('ID de origem duplicado')
            seen.add(identifier)
            repositories.append(dict(id=identifier, name=item['name'], enabled=True))
        return dict(schema=1, status='queried', repositories=repositories, captured_at=timestamp(),
            scope='Origens atualmente configuradas/ativas, sem consultar a rede nem exportar URLs ou credenciais')

    def save_context(self, directory, context):
        directory = Path(directory)
        relative = directory.relative_to(safe_path(self.home, STATE + '/plans'))
        if len(relative.parts) != 1 or not re.fullmatch('[0-9a-f]{32}', relative.name):
            raise ValueError('Escolher uma preparação exata criada por este gestor')
        safe_path(self.home, str(directory.relative_to(self.home)))
        descriptor = os.open(directory / 'context.json', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, 'w') as stream:
            json.dump(context, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        home_transactions.sync_directory(directory)

    def prepare(self, request, *, download=False, inspect_rpm=None):
        selected = request.validate()
        cache, job = self.allocate()
        before = self.state_reader()
        arguments = ['--setopt=gpgcheck=True', '--setopt=localpkg_gpgcheck=True',
            *['--exclude=' + package for package in request.data()['protected']],
            'install', selected['nevra'], '--from-repo=' + request.repository,
            '--no-allow-downgrade', '--store=' + str(job / 'transaction'), '--assumeyes']
        # --assumeyes only consents to preparing/downloading this explicit job;
        # the surrounding read-only mount prevents actual host installation.
        try:
            result = self.run(cache, job, arguments, download, timeout=180)
        except subprocess.TimeoutExpired:
            return dict(schema=1, status='preparation-timeout', execute=False, machine_changed=False,
                preparation_directory=str(job), download_authorized=download, captured_at=timestamp(),
                reason='A preparação excedeu o prazo; o processo isolado terminou. Cache/descargas parciais podem ficar na área privada; nada foi instalado.')
        if result.returncode:
            return dict(schema=1, status='preparation-unavailable', execute=False, machine_changed=False,
                preparation_directory=str(job), download_authorized=download, captured_at=timestamp(),
                reason='DNF não conseguiu preparar a transação no âmbito autorizado. Metadados/cache/origem podem estar indisponíveis; nada foi instalado.')
        after = self.state_reader()
        if before != after:
            raise ValueError('A lista RPM mudou durante a preparação; preservar artefactos e avaliar novamente')
        if not os.path.lexists(job / 'transaction/transaction.json'):
            return dict(schema=1, status='no-stored-transaction', execute=False, machine_changed=False,
                preparation_directory=str(job), download_authorized=download, captured_at=timestamp(),
                reason='DNF não gerou uma transação guardada. Verificar se a versão já está instalada; não assumir instalação ou ausência sem essa prova.')
        inspection = inspect_directory(job / 'transaction', request.package, request.repository,
            **({'inspect_rpm': inspect_rpm} if inspect_rpm else {}))
        incoming = [row for row in inspection['rows'] if row['name'] == request.package and row['path']]
        if incoming and incoming[0]['nevra'] != selected['nevra']:
            raise ValueError('DNF não preservou a versão/arquitetura escolhidas')
        if any(row['name'] in request.protected for row in inspection['rows']):
            raise ValueError('A transação afeta um pacote protegido; usar o responsável declarado')
        plan = dict(schema=1, operation='install-global-rpm', manager='packages-dnf5', status='prepared',
            execute=False, captured_at=timestamp(), preparation_directory=str(job),
            request=request.data(), rpm_state=before, inspection=inspection, download_authorized=download,
            machine_changed=False, private_preparation_changed=True,
            effects=['DNF resolveu a seleção e guardou os RPM em área privada; não instalou pacotes.',
                'A execução futura pode correr scriptlets e ativar integrações dos RPM.'],
            recovery='DNF mantém o seu histórico. Não há rollback universal: dados/scriptlets e versões retiradas dos repositórios podem exigir recuperação manual.',
            exclusions=['Sem remoções/obsoletions', 'Sem instalar repositórios ou chaves', 'Sem alterações a projetos ou dados de workloads'])
        plan['token'] = digest({key: value for key, value in plan.items() if key != 'captured_at'})
        descriptor = os.open(job / 'plan.json', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, 'w') as stream:
            json.dump(plan, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        home_transactions.sync_directory(job)
        return plan
