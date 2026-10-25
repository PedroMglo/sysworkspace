"""Presentation-neutral read models. No deployment or terminal dependency."""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
import re
import unicodedata


DOMAINS = {'system': 'Sistema', 'networking': 'Rede', 'security': 'Segurança',
           'services': 'Serviços e arranque', 'packages': 'Aplicações e pacotes',
           'containers': 'Containers', 'storage': 'Discos e montagens',
           'hardware': 'Hardware', 'desktop': 'Ambiente de trabalho',
           'development': 'Desenvolvimento', 'automation': 'Automação'}
MANAGERS = {'manage': 'Preferências da conta', 'system': 'Configuração Fedora',
            'packages': 'Gestor de pacotes', 'tooling': 'Ferramentas globais',
            'external': 'Responsável externo', 'none': 'Não atribuído'}
CLASSES = {'MANAGED': 'Gerido', 'OBSERVED': 'Apenas observado', 'EXTERNAL': 'Externo',
           'DYNAMIC': 'Dinâmico', 'UNMANAGED': 'Sem gestão declarada',
           'MANUAL': 'Procedimento manual', 'SENSITIVE': 'Privado'}
RELATIONS = {'before': 'Ordenado antes de', 'after': 'Ordenado depois de',
             'zone-for': 'Zona de firewall para', 'uses-routing-table': 'Usa tabela de routing de',
             'wants': 'Pede a unidade', 'requires': 'Requer', 'includes': 'Inclui',
             'contains': 'Contém', 'uses-package': 'Usa pacote', 'configured-by': 'Configurado por',
             'validated-by': 'Verificado por', 'uses-repository': 'Usa repositório'}
ACTION_LABELS = {'apply-checkout': 'Aplicar proposta do checkout', 'restore-approved': 'Repor referência Git escolhida',
                 'adopt-local': 'Adotar campos locais na fonte Git', 'rollback': 'Desfazer esta transação',
                 'recover': 'Recuperar esta operação interrompida'}
SOURCE_STATES = {'approved-reference': 'Commit aprovado', 'checkout-proposal': 'Proposta do checkout',
                 'recorded-transaction': 'Transação registada'}
RESULTS = {'applied': 'Aplicado', 'unchanged': 'Sem alterações', 'applied-needs-review': 'Aplicado; rever resultado',
           'rolled-back': 'Desfeita', 'recovered': 'Interrupção recuperada', 'unknown': 'Desconhecido',
           'preparing': 'A preparar', 'prepared': 'Preparada', 'writing': 'A escrever',
           'recovery-required': 'Precisa de recuperação', 'reverted-after-error': 'Revertida após erro'}
CONFIDENCE = {'confirmed': 'confirmada', 'inferred': 'inferida', 'unknown': 'desconhecida', 'ambiguous': 'ambígua'}
SEVERITY = {'info': 'informação', 'warning': 'aviso', 'critical': 'crítica', 'error': 'erro'}
FINDING_CATEGORIES = {'problem': 'Problema confirmado', 'difference': 'Diferença por decidir',
    'improvement': 'Possível melhoria', 'unknown': 'Por verificar', 'excluded': 'Preservado ou externo',
    'unsupported': 'Sem operação suportada'}
_ANSI = re.compile(r'\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[[0-?]*[ -/]*[@-~]')
MAX_SELECTED_BYTES = 2 * 1024 * 1024
MAX_REVIEW_CHARS = 80000


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def safe_text(value, limit=16000):
    """Terminal data is literal: no CSI/OSC, controls or bidi overrides."""
    original = _ANSI.sub('', str(value))
    text = original[:limit]
    result = ''.join(c if c in '\n\t' or (unicodedata.category(c) not in ('Cc', 'Cf', 'Cs'))
                     else '\\u' + format(ord(c), '04x') for c in text)
    return result + ('\n[texto truncado]' if len(original) > limit else '')


def normalized(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(value).casefold())
                   if not unicodedata.combining(c))


@dataclass(frozen=True)
class Context:
    root: Path
    home: Path
    profile: str = 'original'

    def __post_init__(self):
        if not self.root.is_absolute() or not self.home.is_absolute() or self.profile not in ('original', 'portable'):
            raise ValueError('Contexto exige paths absolutos e perfil HOME suportado')


@dataclass(frozen=True)
class Finding:
    resource: str
    category: str
    title: str
    reason: str
    captured_at: str
    scope: str
    owner: str
    severity: str = 'info'
    confidence: str = 'confirmed'
    source: str | None = None
    target: str | None = None
    dimensions: tuple = ()
    recovery: str = 'Consultar o gestor e o backup da operação; não há rollback universal.'
    domain: str | None = None
    component: str | None = None
    consequence: str = 'A evidência só cobre o âmbito indicado; não demonstra saúde global.'
    proposal: str = 'Rever a evidência e o responsável antes de decidir.'
    risk: str = 'Nenhuma alteração efetuada por esta consulta.'
    decision: str = 'review-required'
    evidence: tuple = ()
    actions: tuple = ()

    def data(self):
        return asdict(self)
