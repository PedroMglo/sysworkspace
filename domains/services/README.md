# Serviços

Unidades e drop-ins existem para sessão, hardware e rede. `list services` mostra
enable/disable declarados, relações com ficheiros de unidade/drop-ins e metadados
publicados de unidades ainda sem owner; `inventory` observa todas
as unidades instaladas e `audit` observa execução/timers, incluindo o utilizador.
Não se promove uma unidade observada a serviço desejado.

As sete [entradas locais preservadas como observação](LOCAL-OBSERVED.md) têm uma
decisão explícita do utilizador, consultável em inspect/coverage. Continuam sem
adoção ou reconstrução; as consultas de leitura mantêm-se disponíveis.

`system.json` é dono das ações de enable/disable do sistema. `files.json` é dono
dos links .wants/.requires e máscaras explicitamente declarados na conta. O
conteúdo vem da fonte mapeada; a simples presença de uma unidade ou de [Install]
não declara ativação. Estes mecanismos já existiam; o catálogo deriva os seus âmbitos.
`inspect routing` e `inspect cockpit` explicam as principais integrações; os
ficheiros de unidade comprovam ordenação e requisitos, sem inferência pelo nome.
Cockpit mantém o bind localhost existente e serve para diagnóstico/operações
interativas; mudanças feitas nele devem ser revistas/capturadas pelo gestor dono.

Alterar a fonte ou ação declarada, rever `plan --layer system --system-group G` e
os testes. Restarts usam watches dos destinos; não dependem da pasta de origem no
Git. [SYSTEM](../../docs/SYSTEM.md) descreve o journal, as falhas e [RECOVERY](../../docs/RECOVERY.md).
O catálogo declarado e as observações efetivas são camadas distintas, como descrito abaixo.

As observações publicadas são datadas pelo histórico Git, sem prometer que ainda
coincidem com a máquina. O campo observed mantém unknown até leitura ao vivo.
Unidades transitórias não entram no catálogo. configured-by prova um mapeamento
de ficheiro, não uma dependência systemd nem uma declaração de ativação.

## Responsabilidade por unidade

```sh
sysworkspace inspect service:user:protonvpn-app.service --json
sysworkspace inspect service:user:hyprpolkitagent.service --json
sysworkspace inspect service:system:netmap-dump.service --json
sysworkspace drift --component service:user:protonvpn-app.service --json
```

`responsibilities` separa configuração, ativação, runtime e origem de instalação.
Cada ficheiro gerido tem resource ID, gestor e papel: fragment, drop-in ou mask.
Os recursos relacionados fornecem source/target e o contrato do manifesto. O que
resta da configuração continua unknown: não se assume que os nossos overrides
são todos os ficheiros carregados. Origem RPM é observação datada, não propriedade
dos overrides; runtime pertence ao systemd no scope indicado e exige consulta live.

### Inputs privados de inicialização

Um input HOME com create-only, capture=false e application_writer explícito tem
um contrato de inicialização e retenção, independente da política literal atual.
Com metadados completos do generator XDG, o catálogo projeta esse contrato no
input e na unidade: manage só cria se o alvo faltar, e os valores existentes
permanecem na autoridade local declarada. Isso não lê preferências privadas,
declara ativação ou identifica o criador histórico. A revisão literal continua
separada. Se a declaração/evidência mudar, a projeção é descartada e reavaliada.

Para alterar, consultar source/target e o âmbito do gestor, rever o plano do alvo
e preservar os valores locais. Rollback cobre só a criação registada e protege
edições posteriores. O [caso KeePassXC](../security/KEEPASSXC.md) documenta fonte,
consultas e recuperação; outros componentes do mesmo tipo derivam dos seus
próprios campos do manifesto, sem regras por nome no código.

### Revisão das autoridades declaradas

`responsibilities.declaration_review` distingue a revisão dos writers declarados
do histórico de instalação e do serviço efetivo. `source` identifica um único
fragmento completo/máscara de files.json ou system.json, a autoridade externa
revista por função, ou a política da aplicação geradora já declarada. `activation`
identifica ações/links/máscara, a preferência da aplicação ou a autoridade externa
da ativação. Estes dados são derivados das fontes existentes, sem outra lista de
unidades ou preferências.

Para serviços próprios com pedidos declarados, uma decisão explícita
unit-request-activation-authority em catalog.json pode identificar a responsabilidade
do requester, mantendo independent_enablement=not-managed. A projeção exige
fragmentos completos, uma rota confirmada e ausência de outra autoridade de
ativação; a rota isolada não basta. [Dois casos de diagnóstico de rede](../networking/DIAGNOSTICS.md#responsabilidade-de-ativação-pelos-pedidos-declarados--24-10-2026)
têm esta revisão limitada, sem ações novas ou prova de autorização/execução.

`complete_in_scope=true` só fecha a triagem dessas duas autoridades quando ambas
estão identificadas. O gestor de runtime continua systemd; instalador histórico,
bytes/drop-ins efetivos, outros chamadores e estado da aplicação continuam
explicitamente não verificados. Não altera manager/classificação/declarative da
unidade agregadora, amplia membros de apply ou transfere workloads de projetos.
Os ficheiros e preferências conservam os respetivos gestores.

Pedidos may-request-restart com scope reviewed-project-command podem localizar
comandos de um projeto EXTERNAL, exigindo referências públicas fixadas ao seu
repositório. São rotas consultivas em activation.request_routes, sem autoridade
de ativação, enablement ou execução efetiva. O [Ollama global](OLLAMA.md) conserva
a revisão aberta apesar do pedido documentado pela Stack; não se executa nem
importa código do projeto para construir o catálogo.

Um drop-in isolado, source ambígua, papel externo inferido ou falta da política de
ativação mantém a revisão aberta. Rotas de pedido evidenciadas não se tornam
enablement/intenção de ativação. Outputs gerados conservam a revisão própria do
input/generator e não ficam geridos por esta regra. `missing` localiza a parte da
declaração ainda ausente; não interpreta falta de metadados como recurso ausente.

Para alterar uma unidade própria, consultar inspect/paths, editar a fonte/ação,
rever o plano do gestor e [recuperação](../../docs/RECOVERY.md). Para uma política
de aplicação, usar a preferência selecionada e o procedimento dessa aplicação;
para autoridade externa, seguir o repositório dono. A consulta é offline e não
chama systemctl ou os programas referenciados. O estado atual exige consulta
live/drift no âmbito suportado, sem afirmar que esses checks cobrem o serviço todo.

A ativação enumera ações enable/disable com grupo e gestor, links .wants/.requires
com o target de origem e máscaras /dev/null. Uma declaração de link não prova
que a unidade está instalada, carregada ou em execução; drift verifica o próprio
link pelo gestor HOME. `activation-configured-by` liga a unidade ao recurso HOME;
relações wants/requires de links têm scope declared-link e effective=false.
Os nomes de origem/destino têm de ser unidades válidas e o basename do link deve
coincidir: aliases ou caminhos não suportados não geram dependências inventadas.
Isto não converte [Install] numa ação nem acrescenta chamadas systemctl ao inventário.

activation.request_routes apresenta pedidos diretos evidenciados no grafo,
separados de activation.declared: triggers, wants/requires de fonte ou link,
on-failure e may-request-start condicional. Preserva fonte/condição/derivação,
sem converter ordenação After/Before, metadados [Install], inferências ou estados
live em pedidos declarados. Não é uma lista completa dos potenciais chamadores,
autorização, intenção de enablement ou prova de execução. Os links/ações continuam
nas fontes autoritativas, sem outra declaração de política ou novo escritor.
inspect acrescenta related_procedures dos componentes inclusivos diretos e
confirmados. Guias múltiplos ficam separados; não mudam procedures, ownership
ou seleção de apply. [Exemplo netmap e leitura nativa](../networking/DIAGNOSTICS.md#pedidos-de-ativação-e-observação-de-22-10-2026).

`declared_descriptions` extrai apenas Description de [Unit] das fontes revistas,
com evidência literal e effective=false. Uma descrição de fragmento próprio pode
explicar purpose; o summary RPM continua identificado separadamente quando existe.
Valores são literais, sem interpolar specifiers ou mesclar overrides efetivos.
Não lê unidades ativas, Environment ou ExecStart privados. Os consumidores partilham
o parser de linhas lógicas, que ignora comentários em continuações conforme
a [sintaxe upstream](https://www.freedesktop.org/software/systemd/man/latest/systemd.syntax.html).

`coverage` mostra os totais destes âmbitos e mantém as revisões de origem/responsabilidade.
As pendências das unidades distinguem instalação, configuração restante e intenção
de ativação. Ter uma origem ou link conhecido não fecha automaticamente a revisão,
não altera classificação e não transforma execução dinâmica em drift persistente.

### Quem pode ativar um serviço por timer

```sh
sysworkspace dependencies service:user:rede-vigiar.timer --json
sysworkspace dependencies service:user:rede-vigiar.service --reverse --json
sysworkspace dependencies service:user:rede-vigiar.timer --live --json
sysworkspace paths service:user:rede-vigiar.service --json
```

O grafo offline deriva `triggers` de Unit= na secção Timer. Numa fonte completa
com secção Timer e sem Unit=, deriva o serviço com o mesmo nome, segundo o
[contrato systemd.timer](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html).
A evidência conserva o ficheiro, linha e contrato. O default tem scope
declared-timer-default; uma atribuição explícita conserva declared-source.
Ambos têm effective=false: não são uma configuração mesclada ou prova de execução.
Um drop-in sem Unit= não cria outro default. Templates sem instância, specifiers,
atribuições vazias/repetidas e nomes inválidos ficam sem resolução estática;
não se aplica o default como fallback a um Unit= não suportado.

paths do serviço apresenta em request_sources o ficheiro do timer e o link
de ativação declarados, separados das fontes próprias em resources. Cada
referência identifica o gestor, manifesto, target e source ou link_target, com
deployment=false/effective=false. Para alterar a periodicidade, localizar a
fonte do timer nesse resultado; para alterar o link, rever a entrada do manifesto.
Isto não declara enablement independente do serviço ou execução do timer.
Os links próprios, incluindo máscaras, aparecem em declared_links; valores
como @HOME@ são simbólicos, sem resolver destinos nativos.

O mesmo mecanismo mostra o lançador de um pedido may-request-start, como rede
para netmap-dump. Apenas os ficheiros/links geridos do chamador direto entram
nessa consulta, com domínio/perfil respeitados; não se percorrem outros pedidos
ou workloads. Rotas inferidas, runtime, desconhecidas ou sem fonte gerida não
ganham paths. A seleção de plan/apply, as relações do grafo, os gestores e as
revisões de responsabilidade continuam iguais. Autorizar um pedido, desejar
ativação e observar execução são verificações separadas.

O adaptador live existente consulta Triggers/TriggeredBy ao systemd, mantendo
scope=effective-systemd separado. Um drop-in pode alterar o destino que a fonte
base sugere. A relação de trigger não ativa nem habilita unidades, não declara
enablement do serviço e não muda os gestores, classificação ou pendências de
propriedade. O ensaio VM compara o default, Unit= explícito e override com o
systemd real, sem iniciar timer/serviço. Não acrescenta outro timer à estação.

## Origem RPM e ambiguidades

Um template sem propriedades pode ser um alias runtime. Usar
generated --alias NOME --scope system --json para observar o link sem carregar
uma instância; o [caso SSH local](../security/SSH-LOCAL.md) reúne o gerador e os
inputs. Esta consulta não altera a baseline gerada nem declara instalação.

```sh
sysworkspace owners --output local/owners.json
sysworkspace inspect service:system:systemd-network-generator.service --json
sysworkspace dependencies service:system:systemd-network-generator.service --json
sysworkspace coverage --pending --json
```

A base RPM pode associar o mesmo caminho a vários nomes de pacote. O relatório
live conserva provider=null, provider_candidates e metadata-ambiguous. A captura
mantém as origens únicas em units e os casos múltiplos numa lista disjunta
ambiguous_units, opcional no schema 1. Baselines antigas continuam suportadas;
leitores atuais validam identidades, tipos, limites e campos permitidos. Respostas
indisponíveis ou malformadas não se tornam ausência de instalação.

O catálogo expõe origin_candidates e installation_origin.status=published-rpm-ambiguous.
As relações rpm-path-associated-with confirmam apenas a associação de caminho na
base RPM. Não escolhem origin_owner, domínio, finalidade, gestor, declaração de
instalação ou membros do componente. Os summaries dos candidatos ficam separados;
as declarações existentes mantêm a sua autoridade. coverage conserva a revisão e
conta ambiguous_rpm_origins; conhecer candidatos não resolve a responsabilidade.

Uma [revisão explícita de copropriedade](PROVENANCE.md#copropriedade-de-um-fragmento-vendor)
pode acrescentar shared_fragment com path vendor público, SHA256 e instâncias RPM
datadas. Quando todos coincidem, o catálogo mostra origin_owners e o estado
published-rpm-shared-fragment; coverage conta rpm_origin_shared sem fabricar um
instalador único ou intenção de ativação. Consultas normais não leem bytes de unidades.

`ownership.py` é o adaptador live; `ownership_observations.py` valida/publica o
contrato e projeta o grafo sem consultar o anfitrião. O relatório local fica em
0600, incluindo caminhos que não entram no Git. O snapshot publicado é datado e
não atómico. Para modificar a observação, repetir owners com --write e rever o
diff; para a recuperar, repor o JSON revisto em Git. Isso não altera unidades ou
pacotes. A API interna rpm_provider mantém o resultado único ou None para os
coletores existentes. [Testes](../../tests/test_ownership_observations.py).

## Ficheiros carregados versus declarações

```sh
sysworkspace inspect protonvpn --live
sysworkspace inspect service:user:openlogi-agent.service --live --json
sysworkspace inspect routing --live --check --output local/routing-inspect.json
```

Sem `--live`, inspect mantém-se offline. Com a opção, reutiliza exatamente a
seleção limitada e a consulta de dependências efetivas abaixo, sem novas sondas.
Cada unidade inclui configuration: o fragmento e os drop-ins reportados pelo
gestor são comparados lexicalmente com os destinos HOME/sistema dos manifestos.
Uma correspondência apresenta resource ID, gestor e default_source. Esse campo
identifica a fonte base no Git; para variantes usar `paths RESOURCE --profile
portable`. Máscaras podem ter fonte nula porque a intenção vive no manifesto.

Os caminhos sem correspondência ficam apenas em categorias e contagens, sem
nomes privados. Vendor significa caminho em /usr/lib, sem provar fornecedor RPM.
Não se abrem ficheiros, resolvem symlinks ou adota conteúdo. Drop-ins genéricos
podem corresponder a um destino declarado mesmo sem relação configurada no grafo
offline; a evidência é a propriedade carregada, sem transferir gestão por nome.
Ambiguidade de declarações, propriedades ausentes, caminhos não canónicos ou mais
de 128 drop-ins deixam a atribuição incompleta. Erros de parsing dos caminhos não
ocultam as relações systemd que puderam ser lidas.

declared_not_reported só é calculado para uma unidade loaded com ambos os campos
de caminhos disponíveis. É um pedido de revisão, sem concluir ausência ou drift:
aliases, symlinks, overrides, perfis e cache carregada podem precisar de análise.
Unidades mascaradas, não carregadas ou templates mantêm esse campo desconhecido.
Mesmo uma lista de caminhos completa não prova conteúdo ou configuração mesclada;
usar o drift do gestor para comparar os alvos declarados.

`--check` exige `--live` e verifica a completude/freshness das propriedades
selecionadas, incluindo dependências; devolve 2 em leitura parcial ou reload
pendente. Não testa saúde, ausência de overrides nem integridade. `--output` guarda
o mesmo resultado estruturado em 0600. Não altera o catálogo ou as baselines.
[test_unit_configuration.py](../../tests/test_unit_configuration.py) prova as
fronteiras; a VM confirma a atribuição de um fragmento HOME realmente restaurado,
mantendo a aplicação inativa. Configurações de daemon, como journald.conf.d,
não são drop-ins da unidade systemd e ficam fora dessas propriedades.
Recuperação continua pelo gestor dono da entrada, em [RECOVERY](../../docs/RECOVERY.md).
Contrato: [propriedades Unit](https://www.freedesktop.org/software/systemd/man/261/org.freedesktop.systemd1.html)
e [serialização upstream das listas](https://github.com/systemd/systemd/blob/v260/src/shared/bus-print-properties.c).

## Unidades geradas e configurações de origem

```sh
sysworkspace generated --json --output local/generated-units.json
sysworkspace generated --check
sysworkspace generated --write --json
sysworkspace inspect service:user:app-Coucou@autostart.service --json
sysworkspace dependencies service:system:dev-zram0.swap --json
```

`generated` seleciona as unidades que os gestores system/user enumeram com estado
generated, até 128, e consulta apenas propriedades escolhidas. Inclui tipos mount,
swap e socket; o tipo genérico service do catálogo identifica unidades systemd.
FragmentPath tem de corresponder à unidade num diretório runtime de generators e
Transient=no. Uma saída confirmada é DYNAMIC, salvo se já tiver gestão declarativa.
O drift exclui a saída não declarativa: não se instala uma cópia do fragmento em /run.

SourcePath liga a unidade à entrada reportada, sem abrir essa entrada: /etc/fstab,
autostarts globais selecionados ou um resource ID HOME já declarado. Outras entradas
ficam opacas; não se publicam caminhos privados. As ligações lexicais HOME não
provam igualdade de conteúdo. Os quatro autostarts completos e o seed privado KeePassXC
continuam no seu domínio e em files.json; `paths RESOURCE` resolve origem/destino.
O [contrato de armazenamento](../storage/README.md) trata a fronteira de fstab.

Documentation pode nomear quatro generators conhecidos. A relação documents-generator
comprova essa referência, sem provar execução histórica. A base RPM associa os
caminhos fixos desses generators e os autostarts globais aos pacotes, sem ler
binários ou ficheiros desktop. Essa origem não é transferida para a unidade gerada.
SourcePath vazio continua desconhecido: não se inventam configurações zram/SSH.
Os outros generators e tipos de entrada exigem um adaptador e evidência próprios.

Só `--write` publica o contrato fechado em manifests/observed/generated-units.json;
não altera a configuração desejada, unidades, inputs ou ativação. Leitura incompleta
preserva a baseline. Uma leitura completa mas desatualizada pode ser capturada com
fresh=false: continua pendente em coverage. `--check` devolve 2 para incompletude ou
NeedDaemonReload=yes; não executa daemon-reload. Os snapshots são datados e não
atómicos. A revisão de propriedade e intenção das entradas continua explícita,
mesmo quando o generator e o pacote são conhecidos.

Validar com [test_generated_units.py](../../tests/test_generated_units.py) e o
ensaio de leitura na VM. Recuperar alterações às entradas pelo seu gestor; esta
consulta não tem operação de escrita no sistema. Para reverter apenas a observação,
repor a versão revista do JSON no Git. Sem leitura de corpos de unidades,
Environment, ExecStart ou execução de generators, scripts ou workloads.
Referências: [SourcePath na API systemd](https://www.freedesktop.org/software/systemd/man/249/org.freedesktop.systemd1.html),
[generators](https://www.freedesktop.org/software/systemd/man/254/systemd.generator.html),
[fstab](https://www.freedesktop.org/software/systemd/man/262/systemd-fstab-generator.html) e
[autostart XDG](https://www.freedesktop.org/software/systemd/man/253/systemd-xdg-autostart-generator.html).

### Política dos inputs autostart declarados

Os [onze inputs autostart globais](PROVENANCE.md#inputs-autostart-globais-revistos--23-10-2026)
têm também uma revisão nativa de digest/metadados e papéis documentados. Conservam
DNF/RPM, com overrides/ativação separados, sem novos targets ou requisitos.

```sh
sysworkspace inspect service:user:app-solaar@autostart.service --json
sysworkspace paths service:user:app-solaar@autostart.service --json
sysworkspace drift --component home:.config/autostart/solaar.desktop --json
sysworkspace plan --layer home --home-target .config/autostart/solaar.desktop
```

generation.input_policy deriva gestor, fonte, target, hash e chaves literais do
ficheiro HOME completo no Git. Seeds create-only são recusados: a política de
criação inicial não declara o Exec/ativação de um ficheiro privado existente. Distingue pedido autostart, pedido condicionado e
supressão por Hidden/X-systemd-skip. OnlyShowIn, NotShowIn, TryExec e condições de
extensões permanecem literais, sem avaliar sessão, executáveis ou helpers.
X-GNOME-Autostart-enabled é registado sem assumir efeito em todos os gestores.
O parser stdlib só cobre essa seleção de chaves, sem implementar o Desktop Entry
completo. [Contrato XDG](https://specifications.freedesktop.org/autostart/latest/) e
[tratamento pelo generator](https://www.freedesktop.org/software/systemd/man/latest/systemd-xdg-autostart-generator.html).

A revisão administrativa pode fechar quando o input é integralmente declarado,
sem variantes, e a observação confirma metadata completo/fresh e um único generator
XDG com associação RPM. O âmbito fica em generated_input_policy_review. Não prova
conteúdo live, precedência XDG, execução histórica, instalação da aplicação ou
estado privado; uma diferença no input continua drift. Fontes parciais, dinâmicas,
links, variantes e sintaxe ambígua mantêm revisão. A política descreve o perfil
original; não presume intenção para outro perfil.

paths acrescenta a origem reportada à consulta e conserva a evidência datada.
Essa relação não muda membros, planos ou drift da unidade: consultar explicitamente
o recurso HOME para comparar/aplicar. O HOME continua a guardar/restaurar esse
ficheiro com os journals/locks existentes; não se cria uma cópia gerida em /run.
Rever o plano antes de qualquer aplicação. A reconciliação DMS/Coucou está excluída
por instrução do utilizador: não usar aquele autostart como exemplo de comparação
ou aplicação nativa nesta revisão. O exemplo acima só consulta/pré-visualiza Solaar;
não inicia o agente ou atua sobre dispositivos.

O desktop-file-validate disponível rejeita NotShowIn=Hyprland nos inputs imsettings
e Solaar por nome de ambiente não registado. O aviso permanece explícito: não se
renomeia o identificador para satisfazer a ferramenta. Um teste isolado do helper
systemd confirma aceitação/rejeição dos nomes literais em quatro ambientes
sintéticos; não valida a sessão, precedência ou geração completa dos ficheiros.
[Implementação do helper](https://github.com/systemd/systemd/blob/main/src/xdg-autostart-generator/xdg-autostart-condition.c).

### Restante namespace autostart

autostart-local-state preserva administrativamente as entradas restantes na
aplicação/utilizador, com a política única em applications.json. O
[contrato XDG](https://specifications.freedesktop.org/autostart/latest/) descreve
diretórios, precedência, supressão e condições; não prova consumidores, ativação
ou escritores efetivos desta conta. Não percorrer/copiar a pasta, avaliar Exec ou
TryExec, iniciar sessões/aplicações ou transformar entradas privadas em fontes.

Os sete recursos HOME associados a observed-config:autostart conservam os seus
gestores e os papéis de ficheiro integral/seed; KeePassXC continua privado após
a criação. As unidades geradas mantêm revisão própria. inspect/paths dessa
observação mostram os subconjuntos, sem aumentar a seleção do agrupamento novo,
que não tem targets ou pacotes. Selecionar só inputs autorizados, mantendo a
exclusão DMS/Coucou e a fronteira dos projetos.

Uma preferência nova exige input publicável, consumidor/condições revistos, plano,
backup e recuperação apropriada. Restaurar ficheiros pode alterar o próximo login,
sem reverter processos já iniciados. O restante conteúdo usa backup privado da
aplicação/utilizador; retirar a política só reabre a revisão e não limpa a pasta.

## Dependências efetivas

```sh
sysworkspace dependencies routing
sysworkspace dependencies tailscale --live
sysworkspace dependencies routing --live --reverse --mermaid
sysworkspace dependencies protonvpn --live --check --json --output local/proton-dependencies.json
sysworkspace dependencies service:user:dms.service --live --json
```

Sem `--live`, a consulta mantém o grafo offline e não executa diagnósticos.
Com `--live`, [effective_units.py](../../scripts/workstation_core/effective_units.py)
consulta propriedades selecionadas do systemd para as unidades membros do componente
ou a unidade pedida. O resolvedor de caminhos de unidades é o mesmo do catálogo e do
parser de fontes. Dependências não transferem propriedade: os destinos das relações
não são consultados recursivamente. Há um limite de 64 unidades e quatro consultas
concorrentes, cada uma com timeout. Templates precisam de instância concreta.

Os componentes Tailscale, NetworkManager, firewall e DNS incluem os seus serviços
com origem RPM confirmada. Proton inclui a unidade HOME cujo ExecStart usa o wrapper
versionado. Estas associações ajudam a consulta, sem acrescentar nova ativação desejada;
os links HOME já declarados são apresentados no contrato acima.
O systemd continua responsável pelo estado de execução; sysworkspace só gere os
ficheiros/ações explicitamente declarados pelos gestores existentes.

JSON conserva `resources`/`relations` do grafo declarado e acrescenta
`effective_systemd`, com timestamp inicial/final, unidades, disponibilidade por
propriedade, relações efetivas e comparação. Nodos observados nunca recebem
`desired` nem passam a declarativos. Texto mostra um resumo e as relações;
`--live --mermaid` desenha apenas o snapshot efetivo, com comentário de âmbito.
`--output` guarda sempre JSON privado em modo 0600, mesmo quando o ecrã mostra texto
ou Mermaid. Não existe publicação automática desses snapshots nos manifestos.

After/Before, Wants/Requires/Requisite, PartOf/BindsTo, Conflicts/OnFailure e
Triggers/TriggeredBy são observados por propriedades explícitas. O modo inverso
usa as propriedades correspondentes, preservando a direção e o tipo: um Before
reportado pela unidade permite observar quem está After dela; não transforma
ordenação em requisito de arranque. Triggers mostra ativação por sockets/timers.
Há dependências implícitas e relações originadas por overrides carregados; o snapshot
não atribui cada uma a um ficheiro concreto nem cobre todos os tipos de relação.

Uma propriedade vazia é conhecida; uma ausente, inválida, negada ou indisponível é
unknown. Falha numa unidade não oculta as outras. Unidades mascaradas/não carregadas
não provam ausência de dependências. Aliases são normalizados apenas quando conhecidos
nesta seleção. Caminhos privados de fragmentos/drop-ins ficam reduzidos a categoria
e contagem; ambientes, argumentos de processos, perfis e erros brutos não são guardados.
Não se executam sudo, reload, start/stop, scripts das unidades ou código de workloads.

`complete` refere-se às propriedades/unidades selecionadas, não ao Fedora inteiro.
`fresh` exige NeedDaemonReload=no em todas elas; um reload pendente é mostrado como
STALE e não é executado. `--check` exige `--live` e devolve 2 se a leitura estiver
incompleta ou houver cache de configuração desatualizada. Não é um teste de saúde
ou conectividade e não falha por diferenças de versão/execução.

A comparação marca present, not-reported, unknown ou excluded. O not-reported pede
revisão: pode envolver unidades não conhecidas pelo gestor, aliases fora da seleção,
resets noutras fontes ou reload pendente. Não é drift automaticamente. As leituras
são por unidade, sem atomicidade entre elas. WantedBy/RequiredBy de [Install] são
instruções de enablement e ficam fora da comparação com dependências runtime.
O grafo declarado continua útil para relações de unidades que o gestor não reporta.

Validar alterações neste adaptador com [test_effective_units.py](../../tests/test_effective_units.py),
fixtures/mocks e a suite normal; não iniciar serviços para testar relações.
Recuperação continua pelos gestores de origem em [RECOVERY](../../docs/RECOVERY.md).
Contrato upstream: [API Unit e propriedades systemd](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.systemd1.html)
e [semântica de dependências e Install](https://www.freedesktop.org/software/systemd/man/261/systemd.unit.html).

## Unidades geradas pela própria aplicação

OpenLogi0.8.3 escreve/remove a unidade user e reconcilia enablement a partir de
launch_at_login. Essas duas saídas foram retiradas do gestor HOME; preferências
e o drop-in da sessão conservam esse gestor. A política service_policies referencia
o input Git, sem duplicar o valor. `inspect openlogi` reúne os recursos e
`paths service:user:openlogi-agent.service` encontra o input sem alargar apply.
Origem histórica, outros drop-ins e runtime continuam separados/desconhecidos.
[Contrato, validação e recuperação](../hardware/OPENLOGI.md).

## Autoridade Git e caminhos vendor carregados

A origem de deployment do fragmento/máscara é derivada dos manifestos e fica
separada do instalador histórico. `inspect UNIDADE --live --origins` acrescenta
associação RPM opt-in aos caminhos vendor carregados; não lê conteúdos nem
atribui overrides privados. Ambiguidades, falhas e limites ficam explícitos.
[Consulta, âmbito de --check e validação](PROVENANCE.md).

## Runtimes globais manuais

[Ollama](OLLAMA.md) reúne binário/bibliotecas, serviço, afinação e fronteira AI Local.
A receita upstream permite conferir um candidato e um membro regular em sandbox;
não instala ou atribui ao sysworkspace os modelos e workloads externos.
O [ensaio VM](../../automation/testing/VM.md#serviço-ollama-com-bundle-público-e-conta-descartável)
passou bundle root/SELinux, conta sintética, unidade pelo gestor system e API vazia,
com reboot/rollback/recover. É uma prova delimitada, sem adoção ou instalação nativa.

## Restante namespace systemd da conta

A política administrativa app:systemd-user preserva o restante .config/systemd
sem targets/pacotes ou escritor exclusivo. Cada ficheiro, link e unidade conserva
o seu gestor e âmbito; unidades de aplicações/projetos não passam para HOME ou
Ansible. A decisão não resolve as revisões de origem, configuração e ativação
individuais. [Contrato de preservação](../../docs/adr/0013-application-local-state.md).

```sh
sysworkspace inspect observed-config:systemd --json
sysworkspace paths systemd-user --json
# Escolher uma unidade exata para a consulta de leitura, sem a iniciar:
sysworkspace inspect service:user:perfil-sessao.service --live --json
```

A [hierarquia de unidades](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)
inclui caminhos de conta, vendor, configurações externas e outputs runtime.
Esta referência não confirma o caminho efetivo ou a escrita de um ficheiro nativo;
XDG/SYSTEMD_UNIT_PATH e geradores precisam de verificação própria. Não capturar
o diretório, Environment, credenciais, identidades ou recursos dos workloads.

Recuperar cada ficheiro declarado pelo seu journal; para recursos externos,
usar o responsável e backup/procedimento privado do projeto/aplicação. A política
não executa daemon-reload, geradores, enable, start ou alteração de sessão.
Restaurar fontes não recupera automaticamente processos ou configurações runtime.

## Saúde pontual de serviços e evidência de backups (#34/#35/#39)

`sysworkspace health --json` consulta os escopos user/system sem autenticação,
sem iniciar/reiniciar serviços e sem notificações. Auto-restart e Result de falha
são atenção; NRestarts histórico é informativo. Inactive/dead de oneshot não é
falha nem prova de backup. Uma fonte indisponível permanece desconhecida.
#78 — decisão de fronteira: sysworkspace administra apenas a integração de
anfitrião explicitamente declarada; unidades e workloads de projeto são
observados, nunca adotados ou iniciados por uma falha. A aplicação conserva
código, ambientes, dados, credenciais, lifecycle, backups e recuperação no
respetivo projeto. O estado atual de uma unidade systemd não prova saúde da aplicação.
A saída health mantém os resultados unitários e distingue `ownership`:
`host-declared-fragment` para um fragmento direto declarado no âmbito da consulta,
`project-name-hint` para os prefixos históricos da PIF e da antiga Knowledge Base,
e `unknown` quando falta evidência. As sondas e unidades específicas do PostgreSQL
local estão excluídas do SysWorkspace. A instância Contabo pertence ao seu gestor.
Prefixo não confirma ownership. `management=observe-only` e
`application_health=not-assessed` são explícitos, mesmo em estado healthy.
Usar inspect para confirmar as autoridades do catálogo; não inferir ownership,
nem autorizar enable/start/restart por diagnóstico. Recuperar apenas entradas
de anfitrião pelo journal do respetivo gestor; para recursos de projeto usar
o procedimento do owner e os seus recibos, nunca começar por reiniciar.

O comando pode receber `--backup-summary CAMINHO` com uma lista JSON sanitizada
fornecida/revista pelo projeto, por exemplo:

```json
[{"id":"example","local_verified":true,"offsite_verified":false,"restore_verified":true,"overdue":false}]
```

Os booleanos são alegações do produtor segundo os seus recibos/limites de idade,
não uma validação independente pelo comando. Sem resumo, backup_evidence é
not-provided. Offsite ausente não apaga o sucesso local; timer ativo não prova
captura. Uma falha da pré-condição continua a bloquear backup. A deduplicação é
por scope/unit na saída pontual; não há alertas recorrentes novos. O código de
saída é não zero para atenção/fonte indisponível. O diagnóstico não substitui
RPO, verificação de recibos ou restauro. Integrar recibos nativos reais e ensaiar
reconexão do SSD/recuperação permanece trabalho dos produtores (#34/#35).
