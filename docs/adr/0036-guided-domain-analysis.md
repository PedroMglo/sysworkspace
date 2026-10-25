# ADR 0036 — Análise guiada com evidência selecionada

Estado: implementação em validação; não adotada globalmente.

## Problema e decisão

A comparação HOME não cobre o percurso «Analisar máquina». O inventário já tem
sondas e verificadores, mas um resultado observado não prova uma falha nem
autoriza reconciliação. Reutilizar esses leitores e o catálogo através de uma
camada de seleção/interpretação independente de Textual e dos writers.

`experience/analysis_plan.py` seleciona recursos, pré-requisitos e sondas do
domínio; `observations.py` adapta os leitores existentes; `analysis_rules.py`
produz achados com evidência e intenção identificadas. `analysis.py` coordena
até quatro leituras em simultâneo, com orçamento de 12 s para a verificação
rápida ou 30 s por domínio. CLI e TUI usam esse resultado `schema=1`.

Não há um segundo solver ou gestor. Ações de um achado encaminham para planos
HOME, preparação DNF, histórico/revisão RPM ou fonte/procedimento existentes.
Uma seleção visual nunca aplica um grupo inteiro. A evidência em cache nunca
é precondição suficiente para uma escrita.

## Âmbito e classificação

- Separar problema confirmado, diferença por decidir, possível melhoria,
  desconhecido, exclusão e operação não suportada. Sem pontuação de saúde.
- Um pacote obrigatório ausente só é um problema confirmado quando a intenção
  vem de fontes aprovadas em Git. Fontes propostas, versões observacionais,
  grupos opcionais e atualizações normais não permitem essa conclusão.
- Alias, unidades estáticas/geradas e máscaras são estados legítimos, não
  falhas automáticas de ativação. `NeedDaemonReload` exige revisão própria.
- Valores efetivos de routing/kernel não provam drift persistente ou a sua
  origem. Sondas sem intenção desejada geram evidência, não alarmes inventados.
- Dependências, membros e exclusões vêm do catálogo; nomes não provam owners.
  Um pré-requisito ausente preserva o grupo opcional, sem o instalar.
- Grupos visuais reúnem categoria/descrição iguais. Não afirmam causa comum
  nem permitem correção em massa; a decisão continua por recurso exato.

A leitura real encontrou um pacote alheio à seleção com `VERSION` não canónica
para o contrato NEVRA do executor. O fingerprint global preserva esse registo
NAME/EVRA validado sem o tornar um candidato selecionável. Tal como os
pseudorregistos de chaves públicas, o valor continua no fingerprint antes/depois;
o parser estrito da transação escolhida permanece inalterado. Um pacote não
selecionado não deve inutilizar a leitura de todos os outros. Entradas vazias,
duplicadas, controlos e caminhos continuam recusados.

## Leituras e limites

As leituras não pedem sudo. Firewalld pode pedir Polkit no servidor mesmo numa
consulta: zonas/API/configuração ficam indisponíveis nesta análise automática;
ficheiros declarados continuam comparados quando legíveis. O comportamento foi
confirmado no [decorador oficial firewalld 2.4.4](https://github.com/firewalld/firewalld/blob/v2.4.4/src/firewall/server/decorators.py).
O teste efetivo SSH também exige o procedimento próprio. Não ler chaves privadas.

Energia consulta apenas `ActiveProfile`, com `busctl --auto-start=no` e
`--allow-interactive-authorization=no`; não inicia o daemon. Unidades usam
metadados systemd, ferramentas usam recibos/metadata globais existentes e
ficheiros do sistema têm limite de leitura explícito. Não iniciar aplicações,
modelos, ambientes de projetos ou workloads para os observar.

DNS usa também `Properties.Get` passivo, apenas a propriedade `DNS` com assinatura
`a(iiay)` da [API oficial resolve1](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.resolve1.html).
Retém índice de interface e endereços IPv4/IPv6; não resolve nomes nem recolhe
domínios/TLS/fallback, e não prova ausência de fugas. O leitor comum protege
também o inventário técnico legado contra getters firewalld como utilizador
normal e consultas `resolvectl dns`/`powerprofilesctl get` que podem ativar daemons.
Nesses casos, a disponibilidade passa a desconhecida, preservando o schema
legado; a análise nova usa o seu contrato estruturado, sem raspar texto humano.
Leitores dos gestores já privilegiados mantêm os contratos das operações
explicitamente autorizadas. Uma consulta normal nunca autentica para obter dados.

A alternativa de executar um inventário completo em cada ecrã foi rejeitada:
duplica leituras, dificulta cancelamento e mistura âmbitos. Não introduzir um
daemon, scanner externo obrigatório ou heurística que «corrige» rotas dinâmicas.

## Cancelamento, cache e apresentação

Abrir a escolha de domínio não recolhe a máquina. A recolha explícita entrega
resultados incrementais; ajuda/voltar/cancelar continuam disponíveis. Cancelar
descarta o resultado e impede novas sondas; uma leitura já iniciada pode
terminar em segundo plano dentro do timeout do leitor. Não há escrita cancelável.

Resultados em memória têm data, âmbito e geração de observação. Após uma ação
suportada ou 60 s, são assinalados como desatualizados. Filtros e navegação não
recolhem novamente. «Ler novamente» é explícito; ausência de evidência não é
ausência de recurso. Um resultado parcial mantém as leituras indisponíveis.

A CLI `analyze --domain networking --json` expõe a mesma evidência, sem Textual.
Códigos: 1 se há problemas confirmados; 2 se a leitura é parcial/indisponível
sem problema confirmado; 0 se terminou no âmbito selecionado. Diferenças por
decidir não são erros. Os contratos antigos de `status`, `drift` e previews de
argv não mudam.

## Validação

Fixtures HOME/Git e observadores injetados verificam decisões, grupos opcionais,
máscaras, cache, dados antigos, orçamento de tempo e fronteiras de autenticação.
O percurso de interação escolhe domínio/achado, consulta evidência, repõe uma
referência com o gestor HOME e backup, preserva dados pessoais/índice alheio e
relê o resultado a 80x24. Não demonstrar escritas críticas na máquina ativa.

Falta a auditoria final de cobertura do objetivo completo e a adoção global.
Os commits desta continuação permanecem suspensos por ordem do utilizador.
