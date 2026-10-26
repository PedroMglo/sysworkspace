"""Read only the first public PEM certificate; never prefetch a following key."""
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess

from ..paths import safe_path
from .model import credential, digest, observation

BEGIN = b'-----BEGIN CERTIFICATE-----'
END = b'-----END CERTIFICATE-----'
LIMIT = 65536
OPTIONS = ('x509', '-noout', '-fingerprint', '-sha256', '-dates', '-dateopt', 'iso_8601', '-subject', '-issuer')


def permitted_input(value):
    if not isinstance(value, str) or len(value) > LIMIT or not value.startswith(BEGIN.decode() + '\n'):
        return False
    lines = value.splitlines()
    return (len(lines) >= 3 and lines[-1] == END.decode() and len(lines) <= 1024
            and all(re.fullmatch(r'[A-Za-z0-9+/=]{1,128}', line) for line in lines[1:-1]))


def public_pem(path):
    path = Path(path).absolute()
    if path.suffix.lower() not in ('.crt', '.cert', '.pem') or set(path.parts) & {'.ssh', '.gnupg', 'keyrings'}:
        raise ValueError('Selecionar um certificado PEM público, nunca ficheiros de chaves ou cofres')
    safe_path(Path(path.anchor), str(path.relative_to(path.anchor)))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        initial = os.fstat(fd)
        if (not stat.S_ISREG(initial.st_mode) or initial.st_uid not in (0, os.getuid())
                or initial.st_nlink != 1 or initial.st_mode & 0o022):
            raise ValueError('Certificado fora do contrato de ficheiro regular revisto')
        consumed = 0

        def byte():
            nonlocal consumed
            if consumed >= LIMIT:
                raise ValueError('Bloco público excede o limite')
            value = os.read(fd, 1)
            if not value:
                raise ValueError('Bloco público incompleto')
            consumed += 1
            return value

        # No buffered reader/readline: even a single prefetch could include a
        # legacy concatenated private key. Stop at the END marker itself.
        first = byte()
        for _ in range(64):
            if first not in (b' ', b'\t', b'\r', b'\n'):
                break
            first = byte()
        if first != BEGIN[:1] or any(byte() != bytes([part]) for part in BEGIN[1:]):
            raise ValueError('O primeiro bloco não é um certificado público; conteúdo não recolhido')
        newline = byte()
        if newline == b'\r':
            newline = byte()
        if newline != b'\n':
            raise ValueError('PEM público sem separador suportado')
        lines = []
        while True:
            first = byte()
            if first == b'-':
                if any(byte() != bytes([part]) for part in END[1:]):
                    raise ValueError('Fim do bloco público inválido')
                break
            if first not in b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=':
                raise ValueError('Conteúdo fora do bloco público suportado')
            line = first
            while True:
                value = byte()
                if value == b'\n':
                    break
                if value == b'\r':
                    if byte() != b'\n':
                        raise ValueError('Separador PEM inválido')
                    break
                if value not in b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=' or len(line) >= 128:
                    raise ValueError('Conteúdo fora do bloco público suportado')
                line += value
            if not re.fullmatch(rb'[A-Za-z0-9+/=]{1,128}', line):
                raise ValueError('Conteúdo fora do bloco público suportado')
            lines.append(line)
        final = os.fstat(fd)
        current = path.lstat()
        if (initial.st_dev, initial.st_ino, initial.st_size, initial.st_mtime_ns, initial.st_ctime_ns) != (
                final.st_dev, final.st_ino, final.st_size, final.st_mtime_ns, final.st_ctime_ns) or (
                current.st_dev, current.st_ino) != (initial.st_dev, initial.st_ino):
            raise ValueError('O ficheiro mudou durante a leitura pública')
        pem = BEGIN + b'\n' + b'\n'.join(lines) + b'\n' + END + b'\n'
        if not permitted_input(pem.decode('ascii')):
            raise ValueError('Bloco público fora dos limites')
        return pem, dict(path=str(path), uid=initial.st_uid, mode=oct(stat.S_IMODE(initial.st_mode)),
                         bytes_consumed=consumed, first_certificate_only=True, following_content_read=False,
                         public_pem_sha256=hashlib.sha256(pem).hexdigest())
    finally:
        os.close(fd)


def inspect(path, reader, *, now=None):
    try:
        pem, source = public_pem(path)
        code, output = reader('openssl', *OPTIONS, public_input=pem.decode('ascii'))
        if code:
            return observation('unknown', 'OpenSSL não validou o bloco público selecionado; valores omitidos.')
        fields = {}
        for line in output.splitlines():
            key, separator, value = line.partition('=')
            if separator and key.strip() in ('sha256 Fingerprint', 'SHA256 Fingerprint', 'notBefore', 'notAfter', 'subject', 'issuer'):
                if key.strip() in fields:
                    raise ValueError('Metadados do certificado ambíguos')
                fields[key.strip()] = value.strip()
        fingerprint = fields.get('sha256 Fingerprint', fields.get('SHA256 Fingerprint', '')).replace(':', '').upper()
        if not re.fullmatch(r'[0-9A-F]{64}', fingerprint):
            raise ValueError('Fingerprint público não validado')
        start = datetime.fromisoformat(fields['notBefore'].replace('Z', '+00:00'))
        end = datetime.fromisoformat(fields['notAfter'].replace('Z', '+00:00'))
        if start.utcoffset() is None or end.utcoffset() is None or end < start:
            raise ValueError('Datas de certificado não suportadas')
        clock = now or datetime.now(timezone.utc)
        if clock.utcoffset() is None:
            raise ValueError('Relógio de verificação sem fuso horário')
        data = dict(source=source, sha256_fingerprint=fingerprint, not_before=start.isoformat(), not_after=end.isoformat(),
                    validity='not-yet-valid' if clock < start else 'expired' if clock > end else 'within-validity',
                    checked_at=clock.isoformat(), subject=fields.get('subject'), issuer=fields.get('issuer'),
                    private_material_read=False, trust_chain='not-checked', revocation='not-checked',
                    deployed_consumer='not-checked', authorization_granted=False)
        return observation('confirmed', 'Primeiro certificado público validado pelo OpenSSL, sem ler blocos seguintes.', data,
            limits=('Datas/fingerprint de um ficheiro não provam configuração TLS efetiva, confiança, SANs ou acesso ao serviço.',
                    'Não consulta rede, abre chaves privadas, renova certificados ou ativa serviços.'))
    except FileNotFoundError:
        return observation('unknown', 'Certificado/ferramenta selecionado indisponível; não prova ausência do recurso.')
    except (OSError, ValueError, KeyError, UnicodeError, subprocess.TimeoutExpired):
        return observation('unknown', 'Leitura pública selecionada recusada ou indisponível; conteúdo e diagnósticos omitidos.')


def compare(record, observed):
    row = credential(record)
    if row['type'] != 'tls' or row['fingerprint'] is None or not re.fullmatch(r'[0-9A-Fa-f]{64}', row['fingerprint']):
        return dict(status='not-checked', summary='Comparação exige identidade TLS revista com fingerprint SHA-256 hexadecimal.')
    data = observed.get('data') or {}
    if observed.get('status') != 'confirmed' or not data.get('sha256_fingerprint'):
        return dict(status='unknown', summary='Sem certificado público validado para comparar.')
    return dict(status='confirmed', identity=row['id'],
                metadata_sha256=digest(row), metadata_reviewed_at=row['reviewed_at'],
                public_fingerprint_matches=row['fingerprint'].upper() == data['sha256_fingerprint'],
                validity=data['validity'], scope='Selected public file against reviewed private metadata only',
                remote_or_service_access_verified=False, trust_chain_verified=False, revocation_authorized=False)
