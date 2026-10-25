"""One selected native record review, shared by CLI and TUI."""
import os

import packages
from .. import package_closure
from .model import MAX_REVIEW_CHARS, timestamp


class PackageReviews:
    def __init__(self, service, *, reviewer=None, executor=None):
        self.service = service
        self.reviewer = reviewer or package_closure.review
        self.executor = executor or packages.close_review

    def evaluate(self, journal):
        try:
            result = dict(self.reviewer(journal, os.getuid()), captured_at=timestamp())
            if len(review_text(result)) > MAX_REVIEW_CHARS:
                result.update(supported=False, reason='Plano excede o limite de revisão integral; usar o procedimento manual sem ocultar efeitos.')
            return result
        except (OSError, ValueError, TypeError, KeyError):
            return dict(schema=1, operation='review-native-rpm-record', evaluated=False, supported=False,
                captured_at=timestamp(), reason='Revisão indisponível: não foi possível comprovar os metadados e o estado RPM. '
                'Registos antigos sem localizadores nativos de lock exigem o procedimento manual; não apagar marcadores.')

    def execute(self, journal, token, acknowledge_review=False, acknowledge_critical=False):
        plan = self.evaluate(journal)
        if not plan['supported'] or plan['token'] != token:
            raise ValueError('A revisão mudou ou não é aplicável; comparar o registo escolhido novamente')
        if acknowledge_review is not True:
            raise ValueError('Confirmar a revisão manual dos efeitos antes de encerrar')
        if plan['critical'] and acknowledge_critical is not True:
            raise ValueError('Confirmar especificamente os efeitos críticos apresentados')
        try:
            return self.executor(journal, token, acknowledge_review, acknowledge_critical)
        finally:
            self.service.invalidate_observations()


def review_text(data):
    if not data.get('evaluated'):
        return data['reason']
    def yes(value):
        return 'sim' if value else 'não'
    lines = ['Revisão humana da operação ' + data['package'], 'Journal escolhido: ' + data['journal'],
        'Leitura: ' + data['captured_at'], 'Resultado registado: ' + data['status'],
        'Inventário atual igual ao anterior: ' + yes(data['matches_before']),
        'Inventário atual igual ao esperado: ' + yes(data['matches_expected']),
        'Igualdade de versões não prova ausência de efeitos de scriptlets ou recuperação de dados.',
        data['privileges'], 'Efeitos conhecidos que exigem confirmação específica:']
    lines.extend('  ' + row['package'] + ' · ' + row['action'] + ' · ' + row['domain'] for row in data['critical'])
    if not data['critical']:
        lines.append('  Nenhum identificado neste âmbito; ainda é necessária revisão manual dos efeitos.')
    lines.extend(['Pré-requisitos:', *['  ' + row for row in data['prerequisites']],
                  'Efeitos do encerramento:', *['  ' + row for row in data['effects']],
                  'Exclusões:', *['  ' + row for row in data['exclusions']], data['recovery']])
    if not data['affects_active_marker']:
        lines.append('O marcador ativo não é desta operação: será preservado, incluindo qualquer bloqueio distinto.')
    if not data['supported']:
        lines.append(data['reason'])
    lines.append('Token desta revisão: ' + data['token'])
    return '\n'.join(lines)
