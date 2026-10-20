# Serviços

Unidades e drop-ins existem para sessão, hardware e rede. `list services` mostra
enable/disable declarados, relações com ficheiros de unidade/drop-ins e metadados
publicados de unidades ainda sem owner; `inventory` observa todas
as unidades instaladas e `audit` observa execução/timers, incluindo o utilizador.
Não se promove uma unidade observada a serviço desejado.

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

A ativação enumera ações enable/disable com grupo e gestor, links .wants/.requires
com o target de origem e máscaras /dev/null. Uma declaração de link não prova
que a unidade está instalada, carregada ou em execução; drift verifica o próprio
link pelo gestor HOME. `activation-configured-by` liga a unidade ao recurso HOME;
relações wants/requires de links têm scope declared-link e effective=false.
Os nomes de origem/destino têm de ser unidades válidas e o basename do link deve
coincidir: aliases ou caminhos não suportados não geram dependências inventadas.
Isto não converte [Install] numa ação nem acrescenta chamadas systemctl ao inventário.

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

## Origem RPM e ambiguidades

```sh
sysworkspace owners --output local/owners.json
sysworkspace inspect service:system:systemd-network-generator.service --json
sysworkspace dependencies service:system:systemd-network-generator.service --json
sysworkspace coverage --pending --json
```

A base RPM pode associar o mesmo caminho a vários nomes de pacote. O relatório
live conserva provider=null, provider_candidates e metadata-ambiguous. A captura
mantém as origens únicas em units e os casos múltiplos numa lista disjunta
ambiguous_units, opcional no schema 1. Leitores antigos ignoram essa extensão;
leitores atuais validam identidades, tipos, limites e campos permitidos. Respostas
indisponíveis ou malformadas não se tornam ausência de instalação.

O catálogo expõe origin_candidates e installation_origin.status=published-rpm-ambiguous.
As relações rpm-path-associated-with confirmam apenas a associação de caminho na
base RPM. Não escolhem origin_owner, domínio, finalidade, gestor, declaração de
instalação ou membros do componente. Os summaries dos candidatos ficam separados;
as declarações existentes mantêm a sua autoridade. coverage conserva a revisão e
conta ambiguous_rpm_origins; conhecer candidatos não resolve a responsabilidade.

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
provam igualdade de conteúdo. As fontes autoritativas dos cinco autostarts HOME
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
