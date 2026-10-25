"""Native operation descriptions shared by CLI and the optional terminal UI."""

STATUS = {'applied': 'Aplicada e verificada na data registada', 'running': 'Execução registada; resultado por verificar',
          'needs-review': 'Revisão necessária; efeitos podem ter ocorrido', 'reviewed': 'Revisão encerrada; não significa rollback'}


def status_text(row):
    if row.get('finalization_pending'):
        return 'Instalação verificada; finalização dos registos pendente'
    return 'Revisão incompleta; reler e confirmar' if row.get('review_state') == 'prepared' else STATUS[row['status']]


def history_text(data, *, include_operations=True):
    lines = [data['scope'], 'Leitura: ' + data['captured_at']]
    active = data['active']
    if not active['available']:
        lines.append('Bloqueio RPM indisponível; não presumir que não há uma operação pendente.')
    elif active.get('blocked'):
        lines.append('Bloqueio RPM: operação ' + active['operation_id'] + ' exige revisão; novas aplicações ficam protegidas.')
    if data.get('unavailable'):
        lines.append(str(data['unavailable']) + ' registos indisponíveis ou fora do âmbito deste utilizador.')
    if data['truncated']:
        lines.append('Consulta limitada: a lista é parcial e pode não incluir as operações mais recentes.')
    for row in (data['operations'] or []) if include_operations else []:
        lines.append(row['updated'] + ' · ' + row['package'] + ' · ' + status_text(row) + '\n' + row['journal'])
    if data['available'] and not data['operations']:
        lines.append('Sem operações RPM legíveis neste âmbito; não é o histórico de todas as instalações DNF.')
    lines.append('Selecionar um registo exato. Não existe rollback universal de pacotes; o histórico HOME é separado.')
    return '\n'.join(lines)


def operation_text(data):
    lines = [data['package'] + ' · ' + status_text(data), 'Journal: ' + data['journal'],
             'Início: ' + data['started'] + ' · atualização: ' + data['updated'],
             'Versão escolhida: ' + data['candidate'] + ' · origem: ' + data['repository'],
             'Intenção: ' + ('Requisito permanente; adoção/Git separados' if data['intent'] == 'permanent' else 'Experiência sem requisito Git'),
             'Referência na preparação: ' + data['source_revision'], data['scope'], data['verification_scope'],
             'Efeitos declarados da transação:']
    actions = {'Install': 'Instalar', 'Upgrade': 'Atualizar', 'Downgrade': 'Reduzir versão',
               'Reinstall': 'Reinstalar', 'Replaced': 'Substituir versão anterior'}
    lines.extend('  ' + actions[row['action']] + ': ' + row['nevra'] for row in data['rows'])
    lines.extend(['Backup de ficheiros/dados: não criado por esta operação RPM.', data['recovery']])
    if data['requires_review']:
        lines.append('Rever os efeitos e confirmar o encerramento explícito, com exclusão nativa DNF/RPM. '
                     'Não apagar o marcador nem repetir a transação. Registos legados sem os metadados necessários exigem revisão manual.')
    return '\n'.join(lines)
