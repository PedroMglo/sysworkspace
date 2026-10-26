"""Human views of private evidence, shared by CLI and terminal screens."""
from ..experience.model import safe_text

GROUPS = (('hardware', 'YubiKey · modelo e aplicações'), ('keys', 'SSH · chaves públicas e assinatura'),
          ('agents', 'Agentes · SSH, GnuPG e Secret Service'), ('helpers', 'Helpers · revisão estática'),
          ('services', 'Serviços e certificados · identidade e validade'),
          ('registry', 'Identidades · registo privado e rotações'), ('recovery', 'Recuperação · fatores e procedimentos'))
EVIDENCE = {'confirmed': 'consultado', 'unknown': 'desconhecido',
            'unsupported': 'indisponível', 'not-checked': 'por verificar'}
TYPE_LABELS = {'ssh-fido2': 'SSH com YubiKey / FIDO2', 'ssh': 'SSH · fornecedor por rever', 'openpgp': 'Chaves OpenPGP',
               'piv': 'Cartão PIV', 'tls': 'Certificados TLS / mTLS',
               'api-token': 'Tokens / API keys', 'service-password': 'Passwords de serviços'}
STAGE_LABELS = dict(zip(('discover', 'assess', 'plan', 'enroll', 'distribute', 'validate', 'revoke', 'verify', 'record', 'recovery'),
    ('Descobrir', 'Avaliar', 'Planear', 'Criar credencial', 'Distribuir', 'Validar', 'Revogar', 'Verificar', 'Registar', 'Recuperação')))
REASON_LABELS = {'review': 'Revisão', 'loss': 'Perda', 'compromise': 'Suspeita de compromisso',
                 'access-removal': 'Remoção de acesso', 'renewal': 'Renovação'}
RESULT_LABELS = {'pending': 'Pendente', 'reported-success': 'Declaro sucesso', 'reported-failure': 'Declaro falha'}


def yes_no(value):
    return 'sim' if value is True or value == 'true' else 'não' if value is False or value == 'false' else 'por verificar'


def overview_text(report):
    counts = {kind: sum(row['status'] == kind for row in report['sections'].values()) for kind in EVIDENCE}
    return (str(counts['confirmed']) + ' consultas com evidência · ' + str(counts['unknown']) + ' desconhecidas\n' +
            str(counts['not-checked']) + ' por verificar · ' + str(counts['unsupported']) + ' indisponíveis\n' +
            'Cobertura da leitura; não certifica saúde ou recuperação das identidades.')


def details_text(report, group):
    sections = report.get('sections', {})
    lines = []

    def section(name, title):
        row = sections.get(name, dict(status='not-checked', summary='Ainda não consultado.', data=None))
        lines.extend((title + ' · ' + EVIDENCE[row['status']], row['summary']))
        return row.get('data')

    if group == 'hardware':
        value = section('hardware', 'YubiKey')
        if value:
            lines.extend(('Modelo: ' + value.get('model', 'por verificar'),
                          'Firmware: ' + value.get('firmware', 'por verificar')))
            states = {'Enabled': 'ativa', 'Disabled': 'inativa', 'Not available': 'indisponível', None: 'por verificar'}
            for name, application in value.get('applications', {}).items():
                lines.append(name + ' · USB ' + states.get(application['usb'], 'por verificar') +
                             ' · NFC ' + states.get(application['nfc'], 'por verificar'))
            lines.append('Capacidade Ed25519/resident/UV: ' + yes_no(value.get('ed25519_resident_uv')))
        lines.extend(('', 'PIN, identidades residentes e fatores: não consultados.',
                      'Capacidade não prova enrolment, posse ou compatibilidade remota.'))
    elif group == 'keys':
        value = section('ssh-public-keys', 'Chaves públicas SSH')
        if value:
            for row in value.get('keys', []):
                lines.extend(('', row['public_file'], row['type'] + ' · ' + row['fingerprint'],
                              'Referência local presente: ' + yes_no(row['reference_present']) + ' · conteúdo privado não lido'))
                if not row['reference_present']:
                    lines.append('Só ficheiro público no par convencional; não prova que exista uma chave privada local.')
                elif row.get('hardware_backed_algorithm'):
                    lines.append('Algoritmo SK. A ligação à YubiKey física não é ensaiada por esta consulta.')
                else:
                    lines.append('Fornecedor por verificar: algoritmo sem SK não distingue software de OpenPGP/PIV. Não remover por inferência.')
            lines.append('\nOutras localizações/formatos e proprietário lógico: por rever.')
        if 'git-signing' in sections:
            signing = section('git-signing', '\nAssinatura Git')
            if signing:
                lines.extend(('Formato: ' + (signing.get('format') or 'por verificar'),
                              'Assinatura automática de commits: ' + yes_no(signing.get('commit_signing')),
                              'Referência: ' + (signing.get('signing_reference') or 'por verificar')))
        lines.append('Não gerar outra identidade nem mudar a assinatura por causa desta consulta.')
    elif group == 'agents':
        for name, title in (('ssh-agent', 'Agente SSH selecionado'), ('secret-service', '\nSecret Service'),
                            ('keepass-preferences', '\nKeePassXC'), ('agents', '\nProcessos visíveis')):
            value = section(name, title)
            if not value:
                continue
            if name == 'ssh-agent':
                if value.get('socket'):
                    lines.append('Referência desta sessão: ' + value['socket'])
                if 'public_fingerprints' in value:
                    lines.append(str(len(value['public_fingerprints'])) + ' identidades públicas no agente consultado.')
            elif name == 'secret-service':
                lines.append('Fornecedor: ' + value.get('process_name', 'por verificar'))
            elif name == 'keepass-preferences':
                lines.append('Secret Service ativado nesta preferência: ' + yes_no(value.get('FdoSecrets.Enabled')))
                lines.append('Integração SSH Agent: ' + yes_no(value.get('SSHAgent.Enabled')))
            else:
                lines.extend(name + ': ' + str(count) for name, count in value.items())
        lines.append('\nCoexistência não prova conflito. O centro não altera a configuração dos agentes.')
        config = section('agent-configuration', '\nConfiguração de agentes / providers')
        for row in (config or {}).get('files', []):
            lines.append(row['file'] + ' · ' + EVIDENCE[row['status']])
            for directive in row.get('directives', []):
                lines.append('  ' + directive['directive'] +
                             (': ' + directive['reference'] if 'reference' in directive else ' · presença declarada'))
        lines.append('Configuração efetiva e includes: por verificar; nenhum provider foi carregado.')
    elif group == 'helpers':
        rows = section('local-helpers', 'Três helpers locais') or []
        for row in rows:
            data = row.get('data') or {}
            lines.extend(('', data.get('name', 'helper indisponível'),
                          'Estado da leitura: ' + EVIDENCE[row['status']],
                          'Execução: bloqueada; origem histórica: por verificar.'))
            if data.get('writes_possible'):
                lines.append('O código contém operações de escrita; não é inventário puro.')
            if data.get('atomic_replacement_possible'):
                lines.append('Contém substituição de ficheiro; exige revisão dos fatores e recuperação.')
            if data.get('operation_references'):
                lines.append('Referências estáticas: ' + ', '.join(data['operation_references']))
        lines.append('\nNenhum helper foi executado. Leitura do código não comprova uso anterior ou fatores atuais.')
    elif group == 'recovery':
        lines = ['Antes de alterar ou revogar uma identidade:',
                 '• Confirmar acesso independente e recuperação privada do fornecedor/servidor.',
                 '• Segunda YubiKey FIDO2: identidade independente; não clonar a credencial privada.',
                 '• KeePassXC: backup KDBX e fator HMAC precisam de recuperação própria.',
                 '• Sem segredo HMAC confirmado, preservar a chave funcional e preparar migração numa cópia.',
                 '• PAM/sudo/login e assinatura Git mantêm os procedimentos e configurações atuais.',
                 '', 'Recuperação de identidades reais: não testada nesta leitura.',
                 'Não há reset, revogação ou rollback universal.',
                 'Abrir o guia para o procedimento nativo e limites de cada tipo.']
        auth = section('authentication', '\nSeleção authselect')
        if auth:
            lines.extend(('Perfil: ' + auth['profile'], 'Features: ' + ', '.join(auth['features']),
                          'PAM/sudo/login e recuperação funcionais: não testados nesta consulta.'))
    else:
        raise ValueError('Vista de segurança desconhecida')
    return safe_text('\n'.join(lines), limit=60000)
