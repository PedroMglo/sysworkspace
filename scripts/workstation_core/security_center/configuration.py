"""Selected agent/provider configuration, never keyrings, includes or native agents."""
import re
import shlex

from .helpers import selected_bytes
from .model import observation

FILES = {
    '.gnupg/gpg-agent.conf': {'enable-ssh-support', 'disable-scdaemon', 'pinentry-program', 'scdaemon-program'},
    '.gnupg/gpg.conf': {'use-agent', 'auto-key-retrieve', 'no-auto-key-retrieve', 'keyserver'},
    '.gnupg/scdaemon.conf': {'disable-ccid', 'pcsc-shared', 'pcsc-driver', 'reader-port'},
    '.ssh/config': {'pkcs11provider', 'securitykeyprovider', 'identityagent'},
}
FLAGS = {'enable-ssh-support', 'disable-scdaemon', 'use-agent', 'auto-key-retrieve',
         'no-auto-key-retrieve', 'disable-ccid', 'pcsc-shared'}
PATHS = {'pinentry-program', 'scdaemon-program', 'pcsc-driver', 'pkcs11provider',
         'securitykeyprovider', 'identityagent'}


def selected(home):
    files = []
    for relative, allowed in FILES.items():
        try:
            raw, _ = selected_bytes(home, relative, 65536)
            directives, unknown = [], 0
            for line in raw.decode().splitlines():
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                # Tabs, quotes and provider arguments are parsed as data only.
                try:
                    parts = shlex.split(line, comments=True)
                except ValueError:
                    unknown += 1
                    continue
                if not parts:
                    continue
                key = parts[0].lower()
                if key not in allowed:
                    unknown += 1
                    continue
                row = dict(directive=key)
                if key in FLAGS:
                    row['declared'] = True
                elif key in PATHS and len(parts) == 2 and len(parts[1]) <= 4096 and not any(ord(c) < 32 for c in parts[1]):
                    row['reference'] = parts[1]
                else:
                    # Keyserver URLs, reader selections and unknown parameters
                    # can reveal private identities; retain presence only.
                    row['value_omitted'] = True
                directives.append(row)
            files.append(dict(file=relative, status='confirmed', directives=directives[:64],
                              directives_truncated=len(directives) > 64,
                              other_directives_not_evaluated=unknown))
        except FileNotFoundError:
            files.append(dict(file=relative, status='unknown', reason='Selected conventional path unavailable'))
        except (OSError, ValueError, UnicodeError):
            files.append(dict(file=relative, status='unknown', reason='Selected path unreadable or unsupported'))
    return observation('confirmed' if any(row['status'] == 'confirmed' for row in files) else 'unknown',
        'Configurações selecionadas GnuPG/SSH lidas como dados; nenhum agente, token ou provider ativado.',
        dict(files=files, effective_configuration='not-checked'),
        limits=('GNUPGHOME alternativo, opções CLI, includes e configuração global não avaliados.',
                'Diretiva declarada não prova provider efetivo, chave carregada ou conflito entre agentes.',
                'Não executa gpg/card-status, gpgconf --launch, OpenSC ou módulos PKCS#11.'))


def authselect(reader):
    code, text = reader('authselect', 'current', '--raw')
    parts = text.strip().split()
    if code or not parts or len(parts) > 32 or any(not re.fullmatch(r'[A-Za-z0-9_./-]{1,128}', part) for part in parts):
        return observation('unknown', 'Seleção authselect não legível; PAM/sudo não alterados.')
    code, _ = reader('authselect', 'check')
    return observation('confirmed', 'Seleção e verificação nativas authselect, sem autenticar ou alterar o perfil.',
        dict(profile=parts[0], features=parts[1:], authselect_check='consistent' if code == 0 else 'unknown',
             pam_login_test='not-checked', sudo_policy='not-checked', recovery='not-checked'),
        limits=('Consistência authselect não prova acesso PAM/sudo/login ou recuperação funcional.',
                'Não lê inscrições U2F, sudoers, códigos de recuperação ou segredos.'))
