# Ativação pelos requesters declarados — 24-10-2026

netmap-dump.service e rede-vigiar.service tinham fragmentos completos e pedidos
com evidência, mas a responsabilidade administrativa da ativação continuava por
decidir. As duas novas relações em manifests/catalog.json registam a decisão:
o comando rede conserva o pedido condicional do exportador e o timer conserva
o pedido do serviço da conta. [Contrato, fontes e recuperação](../../domains/networking/DIAGNOSTICS.md#responsabilidade-de-ativação-pelos-pedidos-declarados--24-10-2026).

## Âmbito e implementação

unit-request-activation-authority é uma decisão explícita, com data, motivo e
referências públicas. A projeção exige um fragmento completo do serviço, uma
rota declarada confirmada, a fonte completa do requester e nenhuma autoridade
concorrente de ativação. Recusa máscaras como fonte de execução, fragmentos
parciais/ambíguos, generators, templates, pedidos inferidos/runtime/After,
duplicações e cruzamento de scopes entre duas unidades systemd. A evidência da
rota continua nas fontes anteriores, sem copiar comandos ou configurações.

inspect mostra request_activation_review e activation.policy_authority com
requester, gestor/fonte, pedido e limites. independent_enablement=not-managed,
activation.declared vazio e activation_intent=not-declared preservam a ausência
de um enablement independente. Autorização, sucesso, bytes/drop-ins carregados,
outros pedidos, runtime e estado das aplicações continuam desconhecidos. A decisão
não altera manager/classificação/declarative da unidade agregadora, cria um
provider, transfere o writer dos ficheiros ou executa comandos.

O catálogo tem os mesmos 2472 recursos, 245 referências/242 fontes e onze domínios,
com duas relações novas: 2218. São 14 revisões de autoridades declaradas de unidades,
incluindo a preservação manual SSD e estes dois casos; isso não comprova o serviço
efetivo. A fila tem 28 entradas reportadas/27 em âmbito: dois pacotes, sete unidades,
dezoito nomes executáveis e a configuração Coucou excluída. Ollama, generators,
templates, helpers Beszel/cloud, dados e recursos de projetos mantêm revisão própria.

## Provas e limites

Uma leitura nativa limitada a seis propriedades públicas de cada serviço encontrou
Id exato, loaded, static, inactive/dead e NeedDaemonReload=no. Não se leu ExecStart,
conteúdo de unidades, ambiente, credenciais ou dados; não se solicitou execução,
autorização, enablement ou reload. Essa observação ficou privada e não é a fonte
da decisão de gestão nem demonstra todas as rotas/efeitos.

A CLI global foi consultada em /tmp com SYSWORKSPACE_REPO explícito, distinguindo
o checkout em revisão. O preview JSON de plan para rede-vigiar.service mantém
somente .config/systemd/user/rede-vigiar.service e execute=false. É uma lista de
comandos, sem invocar o gestor ou validar os alvos ativos. Os testes comparam
members, paths e seleção antes/depois: referências a requesters não entram em apply.

A árvore dfe24888d852778b4a074e0ee54d8ca6f083d6bf passou:

- 72 testes dirigidos, incluindo seis novos. Cobrem os dois contratos, retirada
  das decisões reabrindo exatamente as duas revisões, fonte/rota incompletas,
  hipóteses, conflitos, máscaras, scope, schema fechado e validação do catálogo.
- Suite nativa: 1724 testes em 167,990 s, sem dispensas. Fedora 44 isolado:
  1724 testes em 125,339 s, com as mesmas 30 dispensas; restauro HOME, segunda
  aplicação/idempotência, rollback e construção de 34 payloads; system_applied=false.
- check.py, Ruff, política de segurança, Gitleaks do índice/histórico, Bandit,
  Actionlint, Zizmor e ShellCheck pelos gates existentes, sem bypasses.
- Benchmark: restauro mediano 2,3923 s e diff mediano 0,0632 s, dentro do contrato.

O teste dirigido inicial identificou a aceitação indevida de uma máscara como
fonte do requester; passou a exigir full-fragment. A primeira suite completa,
na árvore 23e0e3bd7e562c3e363f1af51145ff2e340e272d, encontrou depois um teste
antigo que assumia ausência da nova decisão explícita, nos dois ambientes. Esse
teste mantém a asserção original de revisão pendente numa fixture sem a decisão
e verifica também que a decisão atual não gere enablement. O teste anterior de
fragmento/pedido isolado usa igualmente a condição sem decisão, com as mesmas
asserções. Nenhum teste foi removido ou dispensado; os seis novos verificam
também a retirada real dos metadados no build. As duas suites completas foram
repetidas com sucesso; relatórios iniciais e finais ficam em local/.

## Compatibilidade e recuperação

Executaram-se os dois leitores Python anteriores da árvore e88d0e4166eebec90ec13010c60fc1dd84664c4c
contra os dados atuais, com os restantes módulos inalterados: aceitam as relações
novas e mantêm as revisões conservadoramente abertas, sem mudar membros ou
enablement. É prova desses leitores, não de todas as versões históricas.
Atualizar código/metadados em conjunto torna a decisão consultável; retirar
as duas relações reabre as revisões sem alterar o anfitrião.

As fontes dos serviços, comando, timer, manifesto HOME/system e destinos Linux
mantêm-se. Backups, journals, locks e caminhos legados não foram migrados.
Recuperação de uma alteração futura continua com os gestores dos ficheiros e
os procedimentos do domínio. Depois da árvore testada só se acrescentaram este
relatório e a entrada de validação. HEAD permanece 9d9808c, sem commits/push,
configuração persistente ou aplicação crítica no Fedora. P1/P2 e entrega integral
continuam abertos.
