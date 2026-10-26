"""Bounded read-only probes. No vault API, helper execution or authenticator writes."""
import configparser
import json
import os
from pathlib import Path
import pwd
import re
import stat
import subprocess
import time

from ..paths import safe_path
from . import certificates, configuration, helpers, service_credentials
from .model import observation, timestamp

TOOLS = ('ykman', 'ssh', 'ssh-add', 'ssh-keygen', 'gpg', 'gpgconf', 'opensc-tool',
         'p11-kit', 'keepassxc', 'busctl', 'authselect', 'openssl', 'systemctl')
PUBLIC_TYPES = {'ssh-ed25519', 'ssh-rsa', 'ecdsa-sha2-nistp256', 'ecdsa-sha2-nistp384',
                'ecdsa-sha2-nistp521', 'sk-ssh-ed25519@openssh.com', 'sk-ecdsa-sha2-nistp256@openssh.com'}
LIMIT = 65536


class Reader:
    @staticmethod
    def allowed(program, arguments, public_input):
        fixed = {
            ('ykman', ('info',)), ('ssh-add', ('-l',)),
            ('authselect', ('current', '--raw')), ('authselect', ('check',)),
            ('ps', ('-u', str(os.getuid()), '-o', 'comm=')),
        }
        if (program, arguments) in fixed:
            return public_input is None
        if program == 'ssh-keygen' and arguments == ('-l', '-E', 'sha256', '-f', '/dev/stdin'):
            if not isinstance(public_input, str) or len(public_input) > 16384:
                return False
            fields = public_input.strip().split()
            return (len(fields) == 2 and fields[0] in PUBLIC_TYPES
                    and bool(re.fullmatch(r'[A-Za-z0-9+/]+={0,2}', fields[1])))
        if program == 'openssl' and arguments == certificates.OPTIONS:
            return certificates.permitted_input(public_input)
        if public_input is not None:
            return False
        if program == 'git':
            return (len(arguments) == 7 and arguments[:3] == ('-c', 'core.fsmonitor=false', '-C')
                    and Path(arguments[3]).is_absolute() and arguments[4:6] == ('config', '--get')
                    and arguments[6] in ('gpg.format', 'commit.gpgsign', 'tag.gpgsign', 'user.signingkey', 'gpg.ssh.program'))
        if program == 'systemctl':
            unit = arguments[-1] if arguments else ''
            return (bool(service_credentials.UNIT.fullmatch(unit)) and arguments in
                    (service_credentials.query_arguments('system', unit), service_credentials.query_arguments('user', unit)))
        if program == 'busctl':
            prefix = ('--user', 'call', 'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus')
            return (arguments == (*prefix, 'GetNameOwner', 's', 'org.freedesktop.secrets')
                    or (len(arguments) == 8 and arguments[:7] == (*prefix, 'GetConnectionUnixProcessID', 's')
                        and bool(re.fullmatch(r':\d+\.\d+', arguments[7]))))
        return False

    def __call__(self, program, *arguments, public_input=None):
        if not self.allowed(program, arguments, public_input):
            raise ValueError('Comando fora do contrato de leitura; nenhuma operação executada')
        path = Path('/usr/bin') / program
        if program not in (*TOOLS, 'git', 'ps') or not path.is_file():
            raise FileNotFoundError('Ferramenta nativa indisponível')
        environment = dict(os.environ, LC_ALL='C', LANG='C', GIT_TERMINAL_PROMPT='0', GIT_OPTIONAL_LOCKS='0')
        if program == 'git':
            from ..experience.read_service import git_environment
            environment = git_environment()
        elif program == 'openssl':
            # No user config/provider plugins or environment credential getters.
            environment = dict(PATH='/usr/bin:/bin', LC_ALL='C', LANG='C', OPENSSL_CONF='/dev/null')
        result = subprocess.run([str(path), *arguments],
            **({'input': public_input} if public_input is not None else {'stdin': subprocess.DEVNULL}),
            capture_output=True, text=True, timeout=3,
            env=environment)
        if len(result.stdout.encode()) > LIMIT:
            raise ValueError('Resposta excede o limite da consulta')
        return result.returncode, result.stdout


class Center:
    def __init__(self, root, home=None, *, reader=None):
        self.root = Path(root).absolute()
        self.home = Path(home or Path.home()).absolute()
        self.reader = reader or Reader()
        # HOME can be overridden by a test/launcher. It is not proof that the
        # selected account owns this host's agents or physical authenticator.
        try:
            self.native = self.home == Path(pwd.getpwuid(os.getuid()).pw_dir).absolute()
        except KeyError:
            self.native = False
        self.deadline = float('inf')

    def probe(self, callback):
        try:
            if time.monotonic() > self.deadline:
                raise ValueError('Orçamento de leitura atingido')
            return callback()
        except FileNotFoundError:
            return observation('unsupported', 'Ferramenta/ficheiro selecionado indisponível; não prova ausência do recurso.')
        except (OSError, ValueError, TypeError, UnicodeError, configparser.Error, subprocess.TimeoutExpired):
            return observation('unknown', 'Leitura selecionada indisponível; diagnósticos privados omitidos.')

    def hardware(self):
        code, text = self.reader('ykman', 'info')
        if code:
            return observation('unknown', 'YubiKey indisponível ou seleção ambígua; sem autenticação ou tentativa de PIN.')
        data = dict(applications={}, ed25519_resident_uv=None, ecdsa_resident_uv=None, pin_state='not-checked')
        for line in text.splitlines():
            key, separator, value = line.partition(':')
            if separator and key.strip() in ('Device type', 'Firmware version', 'Enabled USB interfaces'):
                data[{'Device type': 'model', 'Firmware version': 'firmware',
                      'Enabled USB interfaces': 'usb_interfaces'}[key.strip()]] = value.strip()
            match = re.fullmatch(r'\s*(FIDO2|FIDO U2F|PIV|OpenPGP|Yubico OTP|OTP|OATH|YubiHSM Auth)\s+(Enabled|Disabled|Not available)'
                                 r'(?:\s+(Enabled|Disabled|Not available))?\s*', line)
            if match:
                data['applications']['OTP' if match[1] == 'Yubico OTP' else match[1]] = dict(usb=match[2], nfc=match[3])
        firmware = data.get('firmware', '')
        if re.fullmatch(r'\d+\.\d+\.\d+', firmware) and 'YubiKey 5' in data.get('model', ''):
            if data['applications'].get('FIDO2', {}).get('usb') == 'Enabled':
                data['ecdsa_resident_uv'] = tuple(map(int, firmware.split('.'))) >= (5, 2, 3)
            if 'FIPS' not in data['model'] and data['applications'].get('FIDO2', {}).get('usb') == 'Enabled':
                data['ed25519_resident_uv'] = tuple(map(int, firmware.split('.'))) >= (5, 2, 3)
        return observation('confirmed', 'Modelo/firmware/aplicações pelo ykman info; serial e inscrições omitidos.', data,
            limits=('Não verifica PIN, credenciais residentes, slots, segredos ou posse de uma identidade.',
                    'Capacidade de firmware não prova configuração UV/PIN nem compatibilidade dos servidores.'))

    def ssh_keys(self):
        folder = safe_path(self.home, '.ssh')
        rows, unknown = [], 0
        if folder.is_symlink() or not folder.is_dir():
            return observation('unknown', 'Diretório convencional SSH indisponível; outras localizações não foram pesquisadas.')
        names = sorted(p.name for p in folder.iterdir() if p.name.endswith('.pub'))
        for name in names[:32]:
            if time.monotonic() > self.deadline:
                unknown += len(names) - len(rows) - unknown
                break
            try:
                raw, info = helpers.selected_bytes(self.home, '.ssh/' + name, 16384)
                parts = raw.decode().strip().split()
                if len(parts) < 2 or parts[0] not in PUBLIC_TYPES:
                    unknown += 1
                    continue
                # OpenSSH validates only these selected public bytes on stdin;
                # it cannot reopen a replaced path as a private key.
                code, text = self.reader('ssh-keygen', '-l', '-E', 'sha256', '-f', '/dev/stdin',
                                        public_input=' '.join(parts[:2]) + '\n')
                match = re.match(r'^\d+\s+(SHA256:[A-Za-z0-9+/]+)\s+', text)
                if code or not match:
                    raise ValueError('OpenSSH não validou o ficheiro público')
                fingerprint = match[1]
                reference = folder / name[:-4]
                # Metadata only: never open a private key or FIDO handle file.
                rows.append(dict(public_file=str(folder / name), type=parts[0], fingerprint=fingerprint,
                    public_mode=oct(info.st_mode & 0o777), reference_present=os.path.lexists(reference),
                    reference_content_read=False, hardware_backed_algorithm=parts[0].startswith('sk-')))
            except (OSError, ValueError, UnicodeError, subprocess.TimeoutExpired):
                unknown += 1
        return observation('confirmed', 'Só ficheiros .pub imediatos e referências por metadados.',
            dict(keys=rows, unreadable_or_unsupported=unknown, truncated=len(names) > 32),
            limits=('Comentários/contas omitidos. Algoritmo SK não prova residência, UV, backup ou posse física.',
                    'Não lê chaves privadas, certificados, known_hosts ou authorized_keys; inventário incompleto por desenho.'))

    def ssh_configuration(self):
        raw, _ = helpers.selected_bytes(self.home, '.ssh/config', LIMIT)
        hosts, references, includes = [], [], 0
        match_exec = False
        for line in raw.decode().splitlines():
            parts = line.strip().split(None, 1)
            if len(parts) != 2 or parts[0].startswith('#'):
                continue
            key, value = parts[0].lower(), parts[1]
            if key == 'host':
                hosts.extend(value.split())
            elif key == 'identityfile':
                references.append(value)
            elif key == 'include':
                includes += 1
            elif key == 'match' and re.search(r'\bexec\b', value):
                match_exec = True
        return observation('confirmed', 'Inputs SSH estáticos, sem avaliar Match exec ou ligar a destinos.',
            dict(host_patterns=hosts[:64], identity_references=references[:64], includes_not_followed=includes,
                 match_exec_present=match_exec, effective_configuration='not-checked'),
            limits=('Aliases/destinos permanecem privados. Não executa ssh -G, que pode avaliar Match exec.',))

    def ssh_agent(self):
        selected = os.environ.get('SSH_AUTH_SOCK')
        if not selected:
            return observation('unknown', 'SSH_AUTH_SOCK não selecionado nesta sessão.')
        try:
            info = Path(selected).lstat()
        except FileNotFoundError:
            return observation('unknown', 'O socket selecionado por este processo já não existe; não se arrancou ou trocou o agente.',
                               dict(socket=selected, present=False))
        if not stat.S_ISSOCK(info.st_mode):
            return observation('unknown', 'Referência de agente não é um socket direto; não seguida.')
        code, text = self.reader('ssh-add', '-l')
        if code not in (0, 1):
            return observation('unknown', 'Agente existente não respondeu à listagem pública.')
        identities = []
        for line in text.splitlines():
            match = re.match(r'^\d+\s+(SHA256:[A-Za-z0-9+/]+)\s+', line)
            if match:
                identities.append(match[1])
        return observation('confirmed', 'Consulta do agente já selecionado; nenhuma chave adicionada/removida.',
            dict(socket=selected, uid=info.st_uid, public_fingerprints=identities),
            limits=('Não prova autenticação, UV, posse física ou segurança de todas as identidades.',))

    def git_signing(self):
        values = {}
        for key in ('gpg.format', 'commit.gpgsign', 'tag.gpgsign', 'user.signingkey', 'gpg.ssh.program'):
            code, text = self.reader('git', '-c', 'core.fsmonitor=false', '-C', str(self.root), 'config', '--get', key)
            if code not in (0, 1):
                raise ValueError('Configuração Git indisponível')
            values[key] = text.strip() if code == 0 else None
        reference = values['user.signingkey']
        reference_path = (reference if reference and reference.startswith(('~/', '/'))
                          and len(reference) <= 4096 and not any(ord(c) < 32 for c in reference) else None)
        return observation('confirmed', 'Configuração Git consultada sem hooks, assinatura ou alteração de política.',
            dict(format=values['gpg.format'] if values['gpg.format'] in ('ssh', 'openpgp', 'x509') else None,
                 commit_signing=values['commit.gpgsign'] if values['commit.gpgsign'] in ('true', 'false') else None,
                 tag_signing=values['tag.gpgsign'] if values['tag.gpgsign'] in ('true', 'false') else None,
                 signing_reference=reference_path,
                 literal_public_reference_present=bool(reference and reference.startswith('key::')),
                 custom_program_present=values['gpg.ssh.program'] is not None),
            limits=('Referência não prova uso atual de YubiKey, assinatura válida ou identidade em todos os repositórios.',))

    def secret_service(self):
        code, text = self.reader('busctl', '--user', 'call', 'org.freedesktop.DBus',
            '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'GetNameOwner', 's', 'org.freedesktop.secrets')
        if code:
            return observation('unknown', 'Sem owner Secret Service legível; não se ativou qualquer fornecedor.')
        fields = text.strip().split()
        if len(fields) != 2 or fields[0] != 's' or not re.fullmatch(r'":\d+\.\d+"', fields[1]):
            raise ValueError('Owner D-Bus ambíguo')
        owner = json.loads(fields[1])
        code, pid_text = self.reader('busctl', '--user', 'call', 'org.freedesktop.DBus',
            '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'GetConnectionUnixProcessID', 's', owner)
        match = re.fullmatch(r'u (\d+)\s*', pid_text)
        if code or not match:
            raise ValueError('Owner D-Bus sem PID verificável')
        provider = (Path('/proc') / match[1] / 'comm').read_text().strip()
        return observation('confirmed', 'Owner atual do nome D-Bus, sem chamar o serviço/cofre.',
                           dict(process_name=provider, pid=int(match[1])))

    def keepass_preferences(self):
        raw, _ = helpers.selected_bytes(self.home, '.config/keepassxc/keepassxc.ini', 1024 * 1024)
        config = configparser.ConfigParser(interpolation=None)
        config.read_string(raw.decode())
        selected = {}
        for section, key in (('FdoSecrets', 'Enabled'), ('SSHAgent', 'Enabled'), ('General', 'BackupBeforeSave')):
            selected[section + '.' + key] = config.getboolean(section, key) if config.has_option(section, key) else None
        return observation('confirmed', 'Só três preferências selecionadas; cofre/fatores não consultados.', selected,
            limits=('Ausente não significa desativado. Não prova backups KDBX válidos, challenge-response, TOTP ou passkeys.',))

    def agents(self):
        code, text = self.reader('ps', '-u', str(os.getuid()), '-o', 'comm=')
        if code:
            raise ValueError('Processos de agentes indisponíveis')
        selected = {name: text.splitlines().count(name) for name in
                    ('ssh-agent', 'gpg-agent', 'scdaemon', 'gcr-ssh-agent', 'gnome-keyring-d', 'keepassxc')}
        return observation('confirmed', 'Nomes de processos, sem argumentos/ambiente ou arranque de agentes.', selected,
            limits=('Coexistência não prova conflito. GnuPG/smartcard/PKCS#11 efetivos continuam por verificar.',))

    def audit(self):
        self.deadline = time.monotonic() + 12
        local = {'ssh-public-keys': self.ssh_keys, 'ssh-inputs': self.ssh_configuration,
                 'keepass-preferences': self.keepass_preferences,
                 'agent-configuration': lambda: configuration.selected(self.home)}
        sections = {key: self.probe(callback) for key, callback in local.items()}
        sections['local-helpers'] = observation('confirmed', 'Três nomes selecionados: análise estática sem execução.', helpers.inspect(self.home))
        probes = {'hardware': self.hardware, 'ssh-agent': self.ssh_agent, 'git-signing': self.git_signing,
                  'secret-service': self.secret_service, 'agents': self.agents}
        for key, callback in probes.items():
            sections[key] = self.probe(callback) if self.native else observation('not-checked', 'HOME alternativo: não consultar agentes/hardware/configuração da sessão real.')
        tools = {name: (Path('/usr/bin') / name).is_file() for name in TOOLS}
        sections['tools'] = (observation('confirmed', 'Presença nos caminhos nativos; sem instalação ou execução adicional.', tools)
                             if self.native else observation('not-checked', 'HOME alternativo: ferramentas do anfitrião fora do âmbito.'))
        sections['authentication'] = (self.probe(lambda: configuration.authselect(self.reader)) if self.native else
            observation('not-checked', 'HOME alternativo: perfil authselect do anfitrião fora do âmbito.'))
        sections['machine-credentials'] = (self.probe(lambda: service_credentials.collect(self.root, self.reader, deadline=self.deadline, host_root=Path('/')))
            if self.native else observation('not-checked', 'HOME alternativo: não consultar serviços do anfitrião real.'))
        return dict(schema=1, kind='security-center-audit', captured_at=timestamp(), publication='private-only',
            read_only=True, sections=sections, credentials_changed=False,
            limitations=['Consultas limitadas, sem abrir cofres ou executar helpers; unknown não significa ausente.',
                         'Não executa geração, assinatura, PIN, recuperação de referências residentes, distribuição ou revogação.',
                         'Não altera agentes, Secret Service, PAM/sudo, slots OTP, OpenPGP/PIV ou o Git.'])
