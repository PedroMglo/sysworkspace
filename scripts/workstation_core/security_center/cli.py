"""The security command belongs to sysworkspace, with no secret-writing executor."""
import json
import os
from pathlib import Path
import shlex
import stat
import subprocess
import uuid

from ..experience.model import safe_text
from ..paths import safe_path
from .audit import Center
from . import certificates, helpers
from .model import TYPES
from .planning import rotation_plan
from .presentation import EVIDENCE, STAGE_LABELS, TYPE_LABELS, details_text, yes_no
from .registry import Registry, metadata_file, review

LABELS = {'hardware': 'YubiKey', 'ssh-public-keys': 'Chaves públicas SSH', 'ssh-inputs': 'Inputs SSH',
          'ssh-agent': 'Agente SSH', 'git-signing': 'Assinatura Git', 'secret-service': 'Secret Service',
          'agents': 'Agentes GnuPG/SSH', 'keepass-preferences': 'KeePassXC', 'local-helpers': 'Helpers locais',
          'authentication': 'PAM/sudo/login', 'agent-configuration': 'Configuração de agentes e PKCS#11',
          'machine-credentials': 'Credenciais de serviços', 'tools': 'Ferramentas'}


def audit_text(report):
    lines = ['Segurança · sysworkspace', 'Leitura: ' + report['captured_at'],
             'Observação privada; nenhuma credencial ou configuração alterada.']
    for name, row in report['sections'].items():
        lines.append('\n' + LABELS.get(name, name) + ' [' + EVIDENCE[row['status']] + ']\n' + row['summary'])
        value = row.get('data')
        if isinstance(value, dict):
            if name == 'hardware':
                lines.append(str(value.get('model', 'Modelo desconhecido')) + ' · firmware ' + str(value.get('firmware', 'desconhecido')))
            elif name == 'ssh-public-keys':
                lines.append(str(len(value['keys'])) + ' chaves públicas selecionadas; conteúdo privado nunca lido.')
            elif name == 'git-signing':
                lines.append('Formato: ' + (value['format'] or 'por verificar') + ' · assinatura automática: ' + yes_no(value['commit_signing']))
            elif name == 'secret-service':
                lines.append('Fornecedor atual: ' + str(value.get('process_name')))
            elif name == 'keepass-preferences':
                lines.append('Secret Service KeePassXC ativado: ' + yes_no(value.get('FdoSecrets.Enabled')) +
                             ' · integração SSH Agent: ' + yes_no(value.get('SSHAgent.Enabled')))
    lines += ['', 'Próximos passos: rever as verificações desconhecidas e preparar um plano por tipo.',
              'Enrolment, distribuição, revogação e mudança de fatores não têm execução automática.',
              'Cofres, PINs e segredos não são consultados. FdoSecrets não é ativado.']
    return safe_text('\n'.join(lines), limit=40000)


def plan_text(plan):
    lines = ['Plano de segurança · ' + TYPE_LABELS[plan['kind']], plan['procedure'],
             'Só preparação: nenhum comando executado. Recuperação automática: não.']
    lines.extend(STAGE_LABELS[row['stage']] + ': ' + ('planeado' if row['status'] == 'planned' else 'bloqueado')
                 for row in plan['stages'])
    lines.extend(plan['blockers'])
    lines.extend(plan['limits'])
    for command in plan['commands']:
        lines.append('Comando proposto, não executado; exige confirmação nativa separada:\n' + shlex.join(command['argv']))
    return safe_text('\n'.join(lines), limit=40000)


def registry_text(data):
    lines = ['Registo privado · revisão ' + str(data['revision']), 'Autoridade: ' + data['authority'],
             'Metadados revistos; relações declaradas pelo utilizador, sem verificação independente.']
    records = data['state']['credentials']
    for key, row in records.items():
        lines.extend(('', key + ' · ' + TYPE_LABELS[row['type']], row['purpose'],
                      'Responsável: ' + row['owner'] + ' · fornecedor: ' + row['provider'],
                      'Estado declarado: ' + row['state'] + ' · revisão: ' + (row['reviewed_at'] or 'por fazer'),
                      'Dependências: ' + (', '.join(row['dependencies']) or 'não declaradas'),
                      'Destinos: ' + (', '.join(row['destinations']) or 'não declarados')))
    if not records:
        lines.append('Nenhuma identidade revista. O inventário observado não é importado automaticamente.')
    for key, operation in data['state']['rotations'].items():
        status = review(operation, records.get(operation['credential_id']))
        lines.extend(('', key + ' · ' + operation['credential_id'],
                      str(len(operation['events'])) + ' declarações privadas; execução nativa bloqueada.',
                      'Recuperação independente declarada: ' + yes_no(status['independent_recovery_reported']),
                      'Destinos por validar: ' + (', '.join(status['destinations_pending']) or 'nenhum declarado pendente'),
                      'Metadados alterados desde o plano: ' + yes_no(status['metadata_changed'])))
    lines.append('\nGuardar metadados não autoriza criar, distribuir ou revogar uma credencial.')
    return safe_text('\n'.join(lines), limit=60000)


def add_parsers(subs):
    parser = subs.add_parser('security', help='Centro de segurança: leitura privada e planos sem execução')
    parser.add_argument('security_action', nargs='?', choices=('audit', 'keys', 'helpers', 'plan', 'registry', 'rotations', 'certificates'), default='audit')
    parser.add_argument('--target-home', type=Path, default=Path.home())
    parser.add_argument('--json', action='store_true', help='Metadados privados schema=1; não publicar como inventário Git')
    parser.add_argument('--save', action='store_true', help='Guardar explicitamente o relatório em local/security, modo 0600')
    parser.add_argument('--kind', choices=TYPES, default='ssh-fido2')
    parser.add_argument('--reason', choices=('review', 'loss', 'compromise', 'access-removal', 'renewal'), default='review')
    parser.add_argument('--reference', type=Path, help='Novo ficheiro de referência proposto; não é criado')
    parser.add_argument('--algorithm', choices=('ed25519-sk', 'ecdsa-sk'), default='ed25519-sk',
                        help='Algoritmo explícito de SSH FIDO2; nunca há fallback silencioso')
    parser.add_argument('--recovery-reviewed', action='store_true', help='Registar declaração humana; não prova recuperação testada')
    parser.add_argument('--metadata', type=Path, help='JSON privado de uma identidade selecionada; só metadados')
    parser.add_argument('--credential', help='ID exato de identidade revista para um plano privado')
    parser.add_argument('--operation', help='ID exato de um plano de rotação já registado')
    parser.add_argument('--evidence', type=Path, help='JSON privado de declaração/prova; conteúdo da prova não é lido')
    parser.add_argument('--restore-revision', type=int, help='Preparar recuperação apenas de metadados; preserva todas as provas')
    parser.add_argument('--confirm', help='Token exato da proposta de metadados; nunca autoriza operações nativas')
    parser.add_argument('--public-certificate', type=Path, help='Certificado PEM público exato; ler só o primeiro bloco, sem chaves')


def certificate_text(data):
    row = data['certificate']
    lines = ['Certificado público · ' + EVIDENCE[row['status']], row['summary']]
    values = row.get('data') or {}
    if values:
        validity = {'expired': 'expirado', 'not-yet-valid': 'ainda não válido', 'within-validity': 'dentro do período de validade'}
        lines.extend(('Origem: ' + values['source']['path'], 'SHA-256: ' + values['sha256_fingerprint'],
                      'Subject: ' + (values['subject'] or 'por verificar'), 'Emissor: ' + (values['issuer'] or 'por verificar'),
                      'Início: ' + values['not_before'], 'Fim: ' + values['not_after'],
                      'Datas: ' + validity[values['validity']],
                      'Só o primeiro bloco público. Confiança, revogação e consumidor efetivo: por verificar.'))
    comparison = data.get('metadata_comparison')
    if comparison:
        lines.append('Comparação com metadados revistos: ' + EVIDENCE[comparison['status']])
        if 'public_fingerprint_matches' in comparison:
            lines.append('Fingerprint coincide: ' + yes_no(comparison['public_fingerprint_matches']))
        else:
            lines.append(comparison['summary'])
    lines.append('Nenhum serviço ativado, chave aberta ou certificado renovado.')
    return safe_text('\n'.join(lines), limit=40000)


def certificate_query(root, home, path, credential_id=None):
    center = Center(root, home)
    if path is None:
        if credential_id:
            raise ValueError('Selecionar um certificado público antes de comparar uma identidade')
        from .model import observation
        row = observation('not-checked', 'Selecionar --public-certificate com um ficheiro PEM público; não há pesquisa recursiva.')
    else:
        path = Path(path).absolute()
        if not center.native and not path.is_relative_to(center.home):
            raise ValueError('HOME alternativo não autoriza leitura de certificados do anfitrião real')
        row = certificates.inspect(path, center.reader)
    data = dict(schema=1, publication='private-only', read_only=True, certificate=row, credentials_changed=False)
    if credential_id:
        if not center.native:
            raise ValueError('HOME alternativo não consulta identidades privadas da conta real')
        records = Registry.for_repository(root).read()['state']['credentials']
        if credential_id not in records:
            raise ValueError('Selecionar uma identidade exata já revista no registo privado')
        data['metadata_comparison'] = certificates.compare(records[credential_id], row)
    return data


def registry_command(args, root):
    if not Center(root, args.target_home).native:
        raise ValueError('HOME alternativo não consulta nem altera o registo privado da conta real')
    if args.save or args.recovery_reviewed or args.kind != 'ssh-fido2' or args.algorithm != 'ed25519-sk':
        raise ValueError('O registo usa a sua autoridade privada e o tipo da identidade; não ignora seletores de auditoria')
    store = Registry.for_repository(root)
    if args.security_action == 'registry':
        if args.credential or args.operation or args.evidence or args.reference or args.reason != 'review':
            raise ValueError('Estes seletores pertencem a security rotations')
        if args.metadata and args.restore_revision is not None:
            raise ValueError('Selecionar edição ou recuperação de metadados, separadamente')
        request = ({'action': 'identity', 'metadata': metadata_file(args.metadata)} if args.metadata else
                   {'action': 'restore-metadata', 'revision': args.restore_revision}
                   if args.restore_revision is not None else None)
    else:
        if args.metadata or args.restore_revision is not None:
            raise ValueError('Edição/recuperação de identidades pertence a security registry')
        if args.credential:
            if args.operation or args.evidence:
                raise ValueError('Criar um plano ou registar provas no existente, separadamente')
            request = dict(action='rotation', credential_id=args.credential, reason=args.reason,
                           reference=str(args.reference.absolute()) if args.reference else None)
        elif args.evidence and args.operation:
            if args.reason != 'review' or args.reference:
                raise ValueError('Uma prova não redefine o motivo nem referência do plano original')
            request = dict(action='evidence', operation_id=args.operation, evidence=metadata_file(args.evidence))
        elif args.evidence or args.operation or args.reason != 'review' or args.reference:
            raise ValueError('Selecionar identidade para preparar plano, ou operação e prova exatas')
        else:
            request = None
    if request is None:
        if args.confirm:
            raise ValueError('A confirmação exige uma proposta exata de metadados')
        data = store.read()
        human = registry_text(data)
    elif args.confirm:
        from ..experience.operations import scan_projection
        data = store.record(request, args.confirm, scanner=scan_projection)
        human = registry_text(data)
    else:
        data = store.preview(request)
        from ..experience.operations import scan_projection
        scan_projection('security-metadata.json', json.dumps(data['state'], ensure_ascii=False))
        human = safe_text('Proposta privada de metadados · nenhuma escrita\n' +
            'Autoridade: ' + data['authority'] + '\n' + json.dumps(request, indent=2, ensure_ascii=False) +
            '\nToken da proposta: ' + data['token'] +
            '\nRepetir a seleção com --confirm TOKEN guarda só metadados. Credenciais reais permanecem intactas.', limit=60000)
    return data, human


def save_private(root, data):
    root = Path(root).absolute()
    directory = safe_path(root, 'local/security/report.json').parent
    ignored = subprocess.run(['git', '-c', 'core.fsmonitor=false', '-C', str(root),
                              'check-ignore', '--quiet', '--', 'local/security/'],
                             stdin=subprocess.DEVNULL, capture_output=True, timeout=3)
    if ignored.returncode:
        raise ValueError('local/security não está excluído do Git; não guardar o inventário')
    descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in ('local', 'security'):
            try:
                os.mkdir(part, mode=0o700, dir_fd=descriptor)
            except FileExistsError:
                pass
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
            info = os.fstat(descriptor)
            if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & (0o077 if part == 'security' else 0o022)):
                raise ValueError('Diretório de inventário não é privado')
        name = 'security-' + uuid.uuid4().hex + '.json'
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=descriptor)
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.fsync(descriptor)
        return str(directory / name)
    except OSError:
        raise ValueError('Diretório de inventário inseguro ou alterado; relatório não publicado') from None
    finally:
        os.close(descriptor)


def handle(args, root):
    from ..experience.runtime import require_normal_user
    require_normal_user()
    if args.public_certificate is not None and args.security_action != 'certificates':
        raise ValueError('--public-certificate exige security certificates; não é ignorado por outras consultas')
    if args.security_action == 'certificates':
        if (args.metadata or args.operation or args.evidence or args.restore_revision is not None or args.confirm
                or args.reference is not None or args.recovery_reviewed or args.reason != 'review'
                or args.kind != 'ssh-fido2' or args.algorithm != 'ed25519-sk'):
            raise ValueError('A consulta de certificados não executa nem ignora seletores de plano/escrita')
        data = certificate_query(root, args.target_home, args.public_certificate, args.credential)
        human = certificate_text(data)
        if args.save:
            path = save_private(root, data)
            data['saved_private_report'] = path
            human += '\nRelatório privado: ' + path
        print(json.dumps(data, indent=2, ensure_ascii=False) if args.json else human)
        return 0
    if args.security_action in ('registry', 'rotations'):
        data, human = registry_command(args, root)
        print(json.dumps(data, indent=2, ensure_ascii=False) if args.json else human)
        return 0
    if (args.metadata or args.credential or args.operation or args.evidence
            or args.restore_revision is not None or args.confirm):
        raise ValueError('Seletores de metadados exigem security registry/rotations; não são ignorados')
    if args.security_action != 'plan' and (args.reference is not None or args.recovery_reviewed
            or args.reason != 'review' or args.kind != 'ssh-fido2' or args.algorithm != 'ed25519-sk'):
        raise ValueError('Seletores de plano exigem security plan; não são ignorados na auditoria')
    center = Center(root, args.target_home)
    if args.security_action == 'plan':
        hardware = center.probe(center.hardware) if center.native and args.kind == 'ssh-fido2' else None
        data = rotation_plan(args.kind, args.reason, reference=args.reference,
            recovery_confirmed=args.recovery_reviewed,
            hardware=hardware.get('data') if hardware else None, algorithm=args.algorithm)
        human = plan_text(data)
    else:
        if args.security_action == 'keys':
            data = dict(schema=1, publication='private-only', **center.probe(center.ssh_keys))
            human = details_text({'sections': {'ssh-public-keys': data}}, 'keys')
        elif args.security_action == 'helpers':
            data = dict(schema=1, publication='private-only', helpers=helpers.inspect(center.home), executed=False)
            human = details_text({'sections': {'local-helpers': {'status': 'confirmed',
                'summary': 'Análise estática dos três ficheiros selecionados.', 'data': data['helpers']}}}, 'helpers')
        else:
            data = center.audit()
            human = audit_text(data)
    if args.save:
        saved = save_private(root, data)
        data = dict(data, saved_private_report=saved)
        human += '\nRelatório privado: ' + saved
    print(json.dumps(data, indent=2, ensure_ascii=False) if args.json else human)
    return 0
