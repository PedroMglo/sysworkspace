"""Human summaries of guided evidence, without the optional terminal dependency."""
from .model import CONFIDENCE, DOMAINS, FINDING_CATEGORIES, MANAGERS, SEVERITY


def summary_text(data, *, compact=False):
    counts = data['counts']
    scope = DOMAINS.get(data['domain'], 'Verificação rápida')
    if data.get('component'):
        scope += ' · ' + data['component']
    state = ('cache desatualizada; repetir leitura' if data['stale'] else
             'cache em memória' if data['cached'] else 'leitura desta execução')
    coverage = data['coverage']
    if compact:
        return '\n'.join((
            str(counts['problem']) + ' problemas · ' + str(counts['difference']) + ' diferenças · ' + str(counts['unknown']) + ' por verificar',
            'Leitura: ' + data['captured_at'] + ' · ' + state,
            'Tarefas: ' + str(coverage['tasks_finished']) + '/' + str(coverage['tasks_total']) +
            (' · cancelada' if data.get('cancelled') else ' · parcial' if data['status'] != 'complete-in-selected-scope' else ' · só o âmbito selecionado'),
        ))
    return '\n'.join((
        scope + ' · ' + state,
        'Leitura: ' + data['captured_at'],
        str(counts['problem']) + ' problemas confirmados · ' + str(counts['difference']) + ' diferenças por decidir',
        str(counts['unknown']) + ' por verificar · ' + str(counts['excluded']) + ' preservados/externos · ' +
            str(counts['unsupported']) + ' sem operação suportada · ' + str(counts['improvement']) + ' possíveis melhorias',
        'Tarefas concluídas: ' + str(coverage['tasks_finished']) + '/' + str(coverage['tasks_total']) +
            (' · leitura cancelada' if data.get('cancelled') else
             ' · limite de tempo atingido' if data.get('budget_exhausted') else ''),
        data['scope'],
    ))


def finding_text(row):
    return '\n'.join((FINDING_CATEGORIES[row['category']] + ' · ' + row['title'],
        row['reason'], 'Recurso: ' + row['resource'],
        'Responsável: ' + MANAGERS.get(row['owner'], row['owner']),
        'Gravidade: ' + SEVERITY.get(row['severity'], row['severity']) +
            ' · Confiança: ' + CONFIDENCE.get(row['confidence'], row['confidence']),
        'Consequência: ' + row['consequence'], 'Proposta: ' + row['proposal'],
        'Risco: ' + row['risk'], 'Recuperação: ' + row['recovery'],
        'Leitura: ' + row['captured_at'] + ' · ' + row['scope']))


def analysis_text(data):
    lines = [summary_text(data)]
    for row in data['findings']:
        lines.extend(('', finding_text(row)))
        lines.extend('  Próximo passo: ' + action['label'] for action in row['actions'])
    lines.append('\nAbrir sysworkspace ui → Analisar máquina para escolher um achado e preparar a ação. '
                 '--json inclui evidência estruturada; esta consulta não aplica correções.')
    return '\n'.join(lines)
