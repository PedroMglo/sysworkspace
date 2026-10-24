# Consultar e alterar

**Guia de utilização sem fricção:** [DAILY-WORKFLOW](DAILY-WORKFLOW.md). Não é preciso versionar pastas pessoais ou cada experiência manual; a consulta não reverte nada. `inspect`, `paths`, `drift`, `plan`, `apply`, `history`, `rollback` e `recover` têm papéis diferentes. Os atalhos futuros de `edit`, `explain`, `impact`, `changes`, `cleanup` e `checkpoint` são propostas, **não** comandos que este documento afirme já estarem implementados. A revisão final de duplicações, symlinks e arranques é um requisito posterior à missão principal: [FINAL-CONFIGURATION-REVIEW](FINAL-CONFIGURATION-REVIEW.md).

| Pergunta | Comando / interpretação |
| --- | --- |
| Onde está o Tailscale? | `./sysworkspace inspect tailscale` |
| Que ficheiros controlam DNS? | `./sysworkspace inspect dns` |
| Que decisão de routing ocorre em IPv4/IPv6? | `./sysworkspace audit --probe routing_decisions --json` |
| Que opções globais o firewalld reporta, sem ler ficheiros privados? | `./sysworkspace audit --probe firewalld_configuration --json`; [âmbito e limites](../domains/networking/FIREWALL.md#oito-opções-globais-pela-cli) |
| Como consultar só a rede? | `./sysworkspace audit --domain networking --json` |
| O resolved carregou o LLMNR declarado? | `./sysworkspace drift --component check:resolved:llmnr --system-group network --check --json` |
| Porque existe o serviço de routing? | `./sysworkspace inspect routing` |
| Quem gere a unidade de montagem opcional do SSD? | `./sysworkspace inspect service:system:sdisk-ssd-ext-attach.service --json`; [autoridade manual e candidatos](../domains/storage/OPTIONAL-SSD.md#autoridade-manual-consultável--24-10-2026) |
| Que aplicação fornece um executável? | `./sysworkspace binary NOME --json` |
| Onde foi observado um executável sem fonte Git? | `./sysworkspace paths binary:NOME --json` → observed_executables; [âmbito datado](#localizar-executáveis-observados) |
| Quem gere o ficheiro de um executável? | `./sysworkspace inspect binary:NOME --json` → configuration_responsibilities |
| Um script próprio precisa de ter provider RPM? | Não; [writers declarados e proveniência](../domains/packages/README.md#ficheiros-próprios-e-fornecedor-observado--24-10-2026) são âmbitos distintos. |
| Quem é responsável pelo restante estado de uma aplicação? | `./sysworkspace inspect observed-config:Code --json` → remaining_configuration_policy |
| Quem gere a integração AI Local no anfitrião? | `./sysworkspace inspect ai-local --json`; [fronteiras e fontes](../domains/containers/AI-LOCAL.md) |
| Onde se configuram Docker, Podman e libvirt? | `./sysworkspace inspect docker-host --json`, `paths podman-host` e `inspect libvirt-host --live --origins`; [contratos e limites](../domains/containers/HOST.md) |
| Onde estão os argumentos de boot e quais foram lidos? | `./sysworkspace inspect boot`; `./sysworkspace boot --json` |
| De onde vem uma unidade gerada? | `./sysworkspace generated --json`; `inspect service:SCOPE:UNIDADE` |
| Onde altero o input de um autostart gerado? | `./sysworkspace paths service:user:app-Coucou@autostart.service --json`; [política declarada](../domains/services/README.md#política-dos-inputs-autostart-declarados) |
| Quais os fragmentos/drop-ins carregados que correspondem ao Git? | `./sysworkspace inspect COMPONENTE --live` |
| Qual o RPM do template carregado de uma instância? | `./sysworkspace owners --instance wayland-wm@hyprland.desktop.service --scope user --json`; [data própria e limites](../domains/desktop/UWSM.md#observar-uma-instância-sem-renovar-a-baseline-inteira) |
| Que relações estão comprovadas? | `./sysworkspace dependencies routing --json` |
| O que pode referenciar este recurso? | `./sysworkspace dependencies protonvpn --reverse` |
| Que recursos estão versionados? | `./sysworkspace list all --classification MANAGED` |
| O que foi apenas observado? | `./sysworkspace list all --classification OBSERVED` |
| O que está fora dos manifestos? | `./sysworkspace discover` |
| Que diferenças são determinísticas? | `./sysworkspace drift --grupo rede --json` |
| Onde altero o input de um verificador? | `./sysworkspace paths check:sysctl:vm.swappiness --json` ou `paths check:routing` |
| Como simular? | `./sysworkspace plan --layer system --system-group network` |
| Como verificar o artefacto manual do Coucou? | `./sysworkspace prepare coucou --rpm FILE`; [âmbito e ativação](../domains/desktop/COUCOU.md) |
| Como verificar um candidato RPM manual? | `./sysworkspace prepare dbeaver --rpm FILE`; [contrato e limites](../domains/packages/MANUAL-RPM.md) |
| Como recuperar? | `./sysworkspace rollback --layer system` mostra o comando; ver RECOVERY |

`inspect service:user:dms.service` localiza os drop-ins geridos sem inferir
ativação. `inspect command:ip` mostra o provider RPM declarado; `binary ip` consulta
os fornecedores observados em raízes globais explícitas. `list binaries` é offline;
`binary --catalog --json --output local/binary-provenance.json` guarda uma baseline
privada dos nomes catalogados. Acrescentar `--write` publica explicitamente a seleção
sanitizada em manifests/observed/executables.json; inspect/dependencies passam a
mostrar evidência datada, sem declarar instalações. O [contrato de proveniência](../domains/packages/README.md#origem-de-executáveis)
separa nomes, fontes revistas, metadados RPM/uv/pipx/npm/Python user, aliases e estado não verificado.
O [leitor pipx](../domains/development/PIPX.md) confere um recibo selecionado no
layout global da conta; não executa o programa nem exporta o JSON privado completo.
`inspect native-clis` reúne três lançadores com [preservação explícita de links](../domains/development/NATIVE-CLIS.md)
e um candidato Claude; não segue os destinos, gere autenticação ou amplia os
targets. prepare claude-native verifica apenas o ficheiro fornecido.
`inspect copilot-native` separa o programa/candidato das instruções HOME da
aplicação copilot-cli. `prepare copilot-cli --artifact ARQUIVO` confere o arquivo
completo sem o extrair; [versão atual desconhecida e recuperação manual](../domains/development/COPILOT.md).

`inspect binary:gitleaks --json` mostra manual_entry_preservation_review para a
decisão explícita de preservação da entrada global. O campo é separado dos
providers e writers declarados; não acrescenta instalação ou altera os hooks.
[Âmbito, validação e recuperação manual](../domains/development/NATIVE-TOOLS.md).

## Localizar executáveis observados

`paths binary:cloud-upload --json` mostra em observed_executables a entrada
HOME/.local/bin/cloud-upload e a data da observação publicada. O campo anchor
distingue HOME de filesystem-root; target conserva o caminho relativo à conta
ou absoluto do sistema. source=null, deployment=false e native_path_verified=false
separam esta referência de uma fonte Git ou destino de instalação selecionado.

A projeção reutiliza as seis raízes fixas do inventário; não abre o executável,
resolve links, consulta PATH ou executa programas. Uma entrada symlink mostra
só o seu nome e a categoria de target já publicada; directory_alias_of identifica
aliases de diretório, que não provam instalações independentes. Várias localizações
não escolhem o programa que a shell executaria. Entradas non-program-entry
mantêm esse tipo, sem as apresentar como programas executáveis.

Quando existe snapshot de metadados, a consulta usa essa captura datada sem
preencher ausências com nomes de outra captura. Sem metadados, os nomes antigos
podem localizar entradas com entry_type=unknown e execute_bits=null. Sem
observação não se afirma presença. Uma lista vazia não prova ausência na máquina;
ficheiros podem ter mudado desde a captura ou existir noutras raízes. Estes campos
não alteram membros do catálogo, managers, planos, classificações ou revisões.

Uma referência binary explícita de um componente pode conservar só o nome para
consulta, com query_reference=true e origem catalog.json, quando não há observação
ou declaração. O estado é unknown, sem paths, provider ou preservação comprovados;
construir essa vista não executa descoberta ou cria um requisito de instalação.

## Responsabilidades e seleção

`configuration_responsibilities` separa ficheiros/chaves declarados e restante
estado da aplicação. Uma política application-local é uma decisão de preservação
em applications.json; não prova autoria, presença, integridade ou instalação.
Em Code, keepassxc e BraveSoftware, o restante estado fica local; os subconjuntos
HOME e o tooling conservam os seus gestores. Outros namespaces permanecem por
rever. A [política por aplicação](adr/0013-application-local-state.md) não alarga
captura, deployment ou leitura de links externos.

`inspect observed-config:kdeglobals --json` mostra separadamente as chaves INI
HOME e a política unselected-fields para o restante ficheiro partilhado KDE.
`inspect app:dms` localiza a política da família Dux; `inspect dms` continua a
selecionar o componente funcional com os ficheiros autoritativos. Estas consultas
são offline e não iniciam aplicações, seguem aliases ou aprovam diferenças nativas.

`list packages` inclui pacotes declarados e observações datadas; `list network`
filtra o domínio. IDs exatos (`home:.zshrc`, `system:/etc/...`, `package:tailscale`)
eliminam ambiguidades. `inspect` mostra os membros declarados; `dependencies`
segue relações dirigidas transitivamente, preservando tipos e confiança.
`before` é ordenação e `zone-for` é associação; nenhuma significa por si só uma
dependência de execução. Impacto é uma lista de referências conhecidas, não uma
promessa de completude. Ausência de relação significa desconhecido.

Em plan/apply/capture, --json mostra apenas comandos estruturados, com
execute=false; não executa gestores nem compara alvos. Usar plan sem --json
para o plano efetivo. [Contrato e compatibilidade](WORKSTATION.md#reproduzir-num-novo-fedora).
Nas consultas, como drift e inspect, --json conserva o resultado de leitura.

`plan --component mime --layer home` deriva os alvos HOME do catálogo e delega
em manage.py plan. --layer home é obrigatório; outras camadas e recursos sem
alvos HOME são recusados. --home-target pode restringir esses membros, sem
acrescentar alvos externos. --json inclui catalog_selection e continua sem
executar gestores ou consultar HOME. A seleção por componente só foi acrescentada
ao plan; apply/capture conservam os seletores explícitos existentes.
[MIME, Qt e restantes âmbitos](../domains/desktop/PREFERENCES.md).

`prepare` delega no procedimento revisto e valida por omissão sem publicar a aplicação,
podendo usar temporários privados. No modo versioned-user-prefix, `--write`
publica apenas um prefixo novo; ativação/rollback dos launchers usa o gestor HOME.
`prepare --json` só mostra o comando e recusa a combinação com --write. A preparação
não prova registo/rebuild da fonte, dependências de runtime ou integração gráfica.
O modo rpm-artifact-review de DBeaver/Docker Sandbox recusa --write: verifica o RPM
explícito, sem downloads, instalação, extração ou hooks. [Procedimento](../domains/packages/MANUAL-RPM.md).
archive-artifact-review lê um único membro regular de tar.zst/tar.gz com os limites
do sandbox; file-artifact-review só verifica a impressão digital do ficheiro
completo. Ambos recebem um artefacto explícito, recusam --write/outro target-home
e não executam ou instalam programas. [Bruno](../domains/development/BRUNO.md),
[Lazydocker](../domains/containers/LAZYDOCKER.md) e
[compatibilidade dos leitores](adr/0026-manual-file-and-gzip-review.md).

Outputs DYNAMIC com installation_policy=create-only mostram em paths o
source_role=initial-seed e o application_writer. O gestor manage cria o ficheiro
apenas quando ausente; o seed não é uma paleta ou preferência a reaplicar.
Drift bootstrap-file verifica presença/tipo, preservando conteúdo e modo
regenerados. [Contrato e alteração dos inputs DMS](../domains/desktop/GENERATED.md).
`inspect dms` reúne as preferências declaradas, seeds, input persistente de
atalhos e integração de serviço. O âmbito é parcial: os restantes ficheiros da
aplicação não são adotados. `test --environment dms-outputs --scenario bindings`
pré-visualiza a prova de edição, captura e reconstrução num HOME temporário.

## Registar a CLI na conta

No checkout pretendido, preparar apenas os dois destinos da integração:

```sh
./sysworkspace plan --layer home --home-target .local/bin/sysworkspace --home-target .config/sysworkspace/repository
./sysworkspace apply --layer home --home-target .local/bin/sysworkspace --home-target .config/sysworkspace/repository
cd /tmp
sysworkspace paths --domain networking
sysworkspace inspect sysworkspace
```

O segundo comando instala só estes destinos, com os backups/journal/rollback HOME
existentes. Não aplica outras preferências. `--home-target` é repetível e exige
exclusivamente `--layer home`; alvos desconhecidos falham antes de ler destinos.
O gestor direto aceita `--target` para plan/apply/capture. Rollback usa o journal
completo, sem seleção parcial. Guardar o caminho de backup impresso para recuperar.

O apontador usa a origem `@REPOSITORY@`, renderizada com o caminho absoluto do
checkout instalador; não se captura esse caminho para o Git. Depois de mover o
checkout, rever e aplicar novamente só esses dois alvos. Se o checkout desaparecer,
o launcher falha com diagnóstico em vez de usar outra versão. Não remover um
worktree registado antes de apontar para uma versão suportada. `~/.local/bin`
tem de estar no PATH; não é necessário mudar shell, serviços ou rede.

Os dois launchers arrancam com /usr/bin/python3 -I e o launcher global preserva
esse modo ao invocar o motor do checkout. Ignoram PYTHONPATH, módulos do diretório
de trabalho e arranque do user site (.pth), permitindo consultar metadados sem
carregar esses pacotes. Não é uma sandbox: subprocessos dos gestores e comandos
legados executados diretamente têm os seus próprios contratos de ambiente.

## Contratos dos gestores

Cada destino tem um só gestor. `manage` gere fragmentos HOME e backups;
`system` resolve origens e delega a transação privilegiada a `system_root`;
`packages` gere DNF/Flatpak; `tooling` gere os tipos explicitamente selecionados.
`catalog`, `audit` e `drift` só consultam. `applications.json` liga apps a fontes já
existentes. `catalog.json` acrescenta domínio, finalidade, agrupamentos e evidência;
não se acrescentam aí conteúdos, pacotes desejados ou listas alternativas de destinos.

Para Atuin/OpenLogi, modificar a fonte em domains/*/fragments/ indicada por
`paths`; install_policy=toml-fragment seleciona as folhas dessa fonte. Rever
`plan --layer home --home-target .config/atuin/config.toml` antes da aplicação.
toml_initial_keys só fornece metadados de criação: não força esses campos num
ficheiro existente nem os captura da conta. Os outros valores ficam locais.
A captura é seletiva/tipada; o backup e rollback continuam a abranger o ficheiro
inteiro. Não editar cópias independentes em Ansible. [Contrato e migração](adr/0016-partial-toml-preferences.md).

MANAGED tem declaração num gestor (pode exigir seleção explícita); OBSERVED é
metadado sem adoção; EXTERNAL pertence a outra autoridade; DYNAMIC é runtime;
UNMANAGED é candidato sem gestão demonstrada; MANUAL precisa de procedimento;
SENSITIVE assinala uma fronteira de privacidade. Não são provas de presença nem
rótulos de segurança. Uma app pode ter preferências MANAGED e credenciais SENSITIVE.
Os nomes em `/usr/local/bin` no audit são candidatos: cruzar com o catálogo antes
de concluir que não têm gestor. Recursos descobertos nunca são adotados sozinhos.

Unidades reconciliadas por uma aplicação têm service_policies em applications.json.
`inspect openlogi` e `paths service:user:openlogi-agent.service` identificam a
preferência de ativação, o drop-in e o procedimento, mantendo o runtime desconhecido
no catálogo offline. Os antigos targets da unidade/link OpenLogi são recusados
para nova escrita HOME. [Migração e primeira ativação](../domains/hardware/OPENLOGI.md).

## Drift

O comando compara existência de pacotes nos grupos selecionados, IDs Flatpak por
instalação/branch, estado HOME através de `manage`, ficheiros/modo/owner através de
`system.diff` e enablement explicitamente declarado em `system.json`.
Por omissão usa o mesmo grupo de pacotes e grupos de sistema dos gestores; usar
`--todos` ou `--grupo` e `--system-group` para outro âmbito. `--todos` não seleciona
hardware. Um componente não ativa grupos automaticamente: os seus pacotes fora
dos grupos selecionados aparecem excluídos. `--component` filtra membros, sem
transferir propriedade por relações de dependência.

Atualizações de versão e execução de processos não são drift persistente.
Não se compara nftables/rotas transitórias com snapshots. ROOT?, erros e unidades
condicionantes desconhecidas dão `unknown`. HOME externo é `excluded`.
Ferramentas globais têm verificação independente de presença/origem; versões
atualizadas continuam informativas. Repos e chaves RPM declarados comparam
conteúdo/modo/owner, sem guardar URLs/configuração live. A política SELinux
efetiva precisa de leitura privilegiada e continua unknown, sem falso resultado limpo.
O êxito da leitura de um grupo não prova a leitura de todos os outros.
`drift --system-group performance --component check:sysctl:vm.swappiness --json`
compara só o escalar declarado com /proc/sys, sem executar sysctl. Valores efetivos
diferentes contam como runtime_differences; os ficheiros mantêm verificações
persistentes separadas. [Contrato e limites sysctl](../domains/hardware/README.md#parâmetros-efetivos-do-kernel).
Pacotes `manual_packages` mostram o pré-requisito e o limite de proveniência no
drift. O plano preserva-os; apply exige presença (e versão capturada com `--locked`)
antes de qualquer download/escrita. Não instala um upstream diferente sobre um fork.
`--check`: código 0 sem diferenças conhecidas, 1 com drift, 2 com verificações
incompletas (tem precedência). Sem `--check`, o relatório não falha por diferenças.
Não há reconciliação automática, timer novo ou monitor residente.

Se o plano estrito de um grupo de sistema falhar numa leitura, drift tenta
comparar individualmente os restantes alvos selecionados com o mesmo gestor.
Cada recusa de path ou falta de leitura permanece unknown nesse recurso. Não
pede sudo nem contorna recusas de paths, plan/apply, backups ou recuperação.
Um resultado parcialmente comparável não torna o grupo aplicável. O
[diagnóstico de rede](../domains/networking/DIAGNOSTICS.md) mostra o caso do alias
/usr/local/sbin nesta estação e a distinção entre erro de caminho e leitura root.

`list checks` mostra verificações derivadas das fontes de rede: regras próprias,
política permanente/carregada das zonas e listeners Cockpit. Podem ser filtradas
diretamente, por exemplo `drift --component check:routing --system-group network`.
`comparison_scope` e os subtotais `persistent_drift`/`runtime_differences` distinguem
estado persistente de kernel/runtime/unit efetiva; `summary.drift` continua a ser
o total. Os detalhes e limites estão no [domínio de rede](../domains/networking/README.md#verificação-das-políticas-próprias).

## Alterar e validar

Editar a origem mostrada por `inspect`, rever `plan`, aplicar apenas a camada/grupo
pretendido com o gestor responsável e comparar novamente. Captura é o sentido
inverso e requer revisão do diff para não substituir trabalho ainda não aplicado.
`system.py capture` escreve na origem declarada, incluindo o novo domínio de rede.
`plan` não valida disponibilidade futura de pacotes nem todos os efeitos de
serviços. `system.py apply --dry-run` constrói uma transação sem conteúdos;
não substitui preflight privilegiado. Nenhuma simulação garante uma rede funcional.

Para adicionar um componente, declarar primeiro recursos no gestor respetivo e
associações de app onde aplicável; acrescentar só metadados no catálogo. Relações
curadas exigem um caminho de evidência no Git e texto presente nesse ficheiro.
`check.py` valida referências e evidências. Seguir o padrão de testes em
`tests/test_catalog.py` e a migração em `tests/test_domain_sources.py`.
Para ensaiar o restauro fora do anfitrião, seguir o
[procedimento Fedora rootless](../automation/testing/README.md).

## Fontes, caminhos e cobertura real

```sh
./sysworkspace paths --domain networking --json
./sysworkspace paths tailscale
./sysworkspace paths home:.config/hypr/conf/ecras.lua --profile portable
./sysworkspace coverage --live --json
./sysworkspace owners --output local/owners.json
./sysworkspace owners --write --output local/owners.json
```

`paths` resolve o checkout atual, o domínio, a variante e o destino. Não depende
de /tmp nem de um nome/local fixo para o clone. Os caminhos obrigatórios do Linux
são destinos; fontes de HOME, /etc, perfis e pacotes são resolvidas pelos manifestos.
O fallback antigo é compatibilidade de leitura, não uma segunda árvore de fontes.
Componentes EXTERNAL com localizações documentadas, como boot, aparecem em
external_locations, separados dos resources que têm fonte de deployment no Git.
source=null exprime essa fronteira; os caminhos não são relocalizados nem adotados.

Para verificadores, paths inclui só os inputs das relações validated-by confirmadas
e apresenta source_references. Isso não muda catalog.members, seleção de grupos,
aplicação ou drift; outras dependências/relações inferidas não ganham fontes.
O filtro de domínio filtra também as referências, além das linhas de ficheiro.

Para unidades, paths acrescenta declared_links e request_sources. O primeiro
mostra os links declarados dos membros selecionados, incluindo máscaras; source
é null, manifest identifica a entrada autoritativa e link_target conserva o valor
Git, incluindo símbolos como @HOME@. Não resolve nem lê o target Linux.
O segundo mostra ficheiros/links geridos dos chamadores diretos com pedido
confirmado no catálogo, por exemplo um timer ou o lançador rede. Traz requester,
selected_service, relation, roles, evidência e deployment=false/effective=false.
É contexto de consulta; resources e catalog.members conservam a seleção anterior.
selected_member indica se o recurso já pertencia à seleção original, como pode
acontecer na consulta de um componente. deployment=false caracteriza a referência;
não retira recursos já selecionados nem acrescenta outros ao plano.
Não infere ativação desejada, permissão Polkit, estado carregado ou sucesso do pedido.
Não percorre outros pedidos desses chamadores, inputs privados ou repositórios externos.

`boot --json --output local/boot-policy.json` consulta tokens permitidos de runtime,
inputs kernel-install, literais GRUB e entradas BLS anonimizadas. `--check` devolve
2 se a leitura suportada ficar incompleta; 0 não prova capacidade de arrancar.
Não há modo de aplicação ou captura para configuração desejada. [Boot e recuperação](../domains/system/BOOT.md).

`coverage` reporta separadamente fontes em domínios, variantes, leituras disponíveis,
origens pendentes e relações não resolvidas. Não chama inventário completo à simples
migração de pastas. `--live` só observa e pode ter verificações indisponíveis.
Metadados que declaram complete_in_supported_scope=false conservam a leitura como
parcial; uma sonda disponível não a transforma em cobertura live completa.
`coverage --pending --json` lista IDs, disposições e evidência das pendências.
Diretórios observados, como `observed-config:Code`, ligam apenas as preferências
declaradas; o resto continua fora da gestão. O [contrato integral](DELIVERY.md)
define a aceitação para toda a plataforma, que excede o âmbito desse indicador.
configuration_responsibilities discrimina IDs, gestores e scope dos filhos:
file, link-only, ini-keys ou json-keys. remaining_configuration continua unknown.
Um domínio único desses filhos é contexto de navegação, identificado por
domain_basis=declared-configuration-subset; não classifica o restante estado.
Namespaces mistos conservam declared_configuration_domains e um fallback por rever.

No drift de ficheiros, difference_fields apresenta dimensões verificadas, sem
conteúdos ou valores adicionais na razão. Uma diferença de tipo não implica que
mode/uid/gid tenham sido comparados. ROOT? identifica conteúdo sem acesso suficiente;
não significa alvo ausente. Rever a causa antes de reconciliar um snapshot gerado.

`owners` normal consulta propriedades selecionadas do systemd e a base RPM; não lê conteúdo
de unidades nem ambientes. Unidades inválidas/geradas são isoladas para não ocultar
as restantes. O relatório local conserva metadados; a observação partilhável em
`manifests/observed/ownership.json` contém apenas unidade/scope/pacote/summary e data,
sem caminhos HOME/projetos. A lista units conserva origens únicas; ambiguous_units
é uma extensão opcional com os candidatos, sem eleger um proprietário. A origem
RPM não define intenção de ativação. `inspect service:system:systemd-network-generator.service`
mostra os candidatos publicados. A revisão opt-in owners --verify-shared UNIT
confirma o hash limitado de um fragmento vendor e todos os registos RPM; --write
acrescenta apenas essa prova datada à entrada existente. Não lê ambientes ou
atribui um instalador único. coverage separa rpm_origin_shared de
ambiguous_rpm_origins. [Contrato e compatibilidade](../domains/services/PROVENANCE.md#copropriedade-de-um-fragmento-vendor).
`--write` atualiza só esses metadados sanitizados; rever o diff antes do commit.
Uma falha na listagem de qualquer scope conserva a baseline publicada. Consultas
individuais indisponíveis ficam desconhecidas no relatório local.

`inspect protonvpn --live` relaciona FragmentPath/DropInPaths carregados com os
destinos declarados; mostra gestor/fonte base para correspondências e categorias
para caminhos não inspecionados. Reutiliza o adaptador de dependências efetivas,
sem ler corpos, ambientes ou projetos. `--json --output local/inspect.json` guarda
o resultado em 0600. `--check` exige live e pode devolver 2 por incompletude ou
reload pendente. Uma referência lexical não é prova de conteúdo e uma declaração
não reportada não é drift. [Contrato](../domains/services/README.md#ficheiros-carregados-versus-declarações).

`generated --json --output local/generated-units.json` consulta separadamente as
unidades enumeradas generated. SourcePath relaciona entradas públicas permitidas
ou IDs HOME declarados; Documentation atribui o generator documentado, não a sua
execução histórica. Só `--write` publica manifests/observed/generated-units.json.
Metadados incompletos preservam a baseline; metadados completos mas stale conservam
fresh=false. `--check` devolve 2 nos dois casos. Não há reload nem aplicação de
entradas. [Contrato, âmbito e recuperação](../domains/services/README.md#unidades-geradas-e-configurações-de-origem).

generation.input_policy mostra o gestor e intenção literal dos inputs HOME completos
suportados, com comando de plano exato e validação pelo drift HOME. A revisão é
da política declarada e do generator documentado; não prova condições satisfeitas,
conteúdo efetivo ou execução. paths encontra esses inputs reportados sem alargar
seleção de deployment; fontes parciais/variantes e metadados incompletos/stale ficam
por rever. O estado privado da aplicação conserva responsabilidade separada.

Templates sem instância também são procurados nos caminhos enumerados por
`systemd-analyze unit-paths`, pela ordem indicada, sem ler conteúdos. Um ficheiro
local existente impede atribuir indevidamente a origem ao vendor. A origem abaixo
de uma máscara é apenas evidência de instalação, nunca configuração efetiva. RPMs
de várias arquiteturas/versões com o mesmo owner são deduplicados.
Ver [caminhos de unidades upstream](https://www.freedesktop.org/software/systemd/man/261/systemd.unit.html).

## Diagnósticos privilegiados selecionados

```sh
sysworkspace audit-privileged --output local/security-policy.json
# Só quando for necessária autenticação local, com o diálogo nativo:
sysworkspace audit-privileged --authenticate --write --output local/security-policy.json
sysworkspace inspect ssh
sysworkspace inspect selinux
```

Sem `--authenticate`, usa apenas sudo -n, sem diálogos. Com essa opção, uma única
chamada sudo executa cinco comandos fixos de leitura: nft list tables, sshd -T,
nomes de ficheiros Polkit a um nível, visudo -c e semodule -lfull. O batch usa
Python isolado/biblioteca padrão; não importa módulos do checkout como root nem
aceita comandos do utilizador. Nenhuma política/unidade/configuração é alterada.
Erros brutos não são publicados e o relatório local usa modo 0600.

O frontend explicitamente definido em SUDO_ASKPASS é respeitado. Se a variável
estiver ausente e /usr/libexec/seahorse/ssh-askpass estiver instalado, só o processo
do diagnóstico recebe esse frontend nativo. Não instala programas, muda sudo/PAM,
exporta variáveis globais ou interfere com SSH_ASKPASS/assinatura. Sem frontend
disponível, ou perante recusa/timeout, a leitura fica indisponível; não há fallback
para pedir passwords no chat. Para outro frontend já instalado, definir
SUDO_ASKPASS apenas no comando pretendido.

`--write` publica só campos selecionados em manifests/observed/security.json;
módulos da distribuição são resumidos por contagem/prioridade. Uma sonda falhada
conserva a baseline publicada. Nomes de tabelas/módulos e sintaxe válida não provam
todas as regras efetivas ou fluxos de autenticação. Não há reconciliação automática.

Relações After/Before/Wants/Requires/PartOf e Install são extraídas de fontes revistas
com evidência literal. Têm scope declared-source e effective=false: drop-ins,
geradores e estado efetivo podem acrescentar ou substituir relações. Specifiers
não resolvidos ficam separados; nunca se inventa uma unidade concreta.

`dependencies COMPONENTE --live` acrescenta um snapshot efetivo das unidades do
componente. `--reverse` consulta relações inversas e `--mermaid` desenha o snapshot;
`--json --output local/dependencies.json` permite automação e registo privado.
Sem `--live`, a consulta anterior continua offline. O `--check` deste comando só
verifica leitura completa e NeedDaemonReload=no; devolve 2 se não houver essa prova.
Não ativa unidades, não percorre workloads e não transforma relações not-reported
em drift. Os [contratos, exemplos e limites](../domains/services/README.md#dependências-efetivas)
separam fontes Git, propriedades carregadas e instruções de enablement.

`inspect service:SCOPE:UNIDADE --json` também mostra `responsibilities`: gestor de
cada fragmento/drop-in/máscara, links de ativação, ações enable/disable declaradas,
runtime e origem RPM. Os links HOME já declarados são incluídos no âmbito do
componente, permitindo verificar o próprio link com drift. Isso não declara o
serviço em execução. [Responsabilidade por unidade](../domains/services/README.md#responsabilidade-por-unidade)
explica os campos, a evidência das descrições e as revisões ainda necessárias.

## Ensaiar em Fedora isolado

```sh
sysworkspace test --json
sysworkspace test --environment vm --json
# Só após rever/stage as fontes e validar o índice:
sysworkspace test --execute
sysworkspace test --environment vm --execute --fetch
```

O default mostra o comando sem criar ambientes. `--json` é apenas pré-visualização;
depois de executar, consultar o relatório privado em local/. O contentor corre
suite/restauro sem instalar os payloads; a VM prova HOME portable, aplicação real
de journald, dois reboots, rollback e recover após interrupção. `--build` pertence
ao contentor; `--fetch`, `--accel` e `--cleanup UUID` pertencem à VM. Opções de
ambientes diferentes são recusadas. A CLI delega nos adaptadores do projeto;
nenhuma destas opções aplica configurações críticas ao anfitrião.

Guias: [contentor](../automation/testing/README.md), [VM e limpeza por identidade](../automation/testing/VM.md).
A prova cobre só os âmbitos indicados, não a reinstalação integral do Fedora.
O `doctor --json` também distingue transação interrompida (`recovery_required`)
de avisos que pedem revisão do runtime (`runtime_review_required`), conforme
o [procedimento de recuperação](RECOVERY.md).
Inclui o histórico HOME de leitura; metadados indisponíveis mantêm
recovery_status_complete=false. history/recover aceitam --layer home; system
continua a omissão. --dry-run --execute valida a recuperação HOME sem escrever.
O cenário explícito VM home-recovery ensaia dois cortes abruptos em fixtures,
separadamente dos reboots normais do cenário journald.
VM network-routing usa um único arranque e namespace dummy para o helper IPv4
real. [Contrato de routing e limites externos](../domains/networking/ROUTING.md).

## Fontes de unidades e ficheiros vendor

`inspect service:user:perfil-sessao.service --json` mostra deployment_origin
derivado do Git, separado de installation_origin e configuração efetiva.
`inspect service:user:perfil-sessao.service --live --origins` acrescenta associação
RPM só aos caminhos públicos vendor reportados. --origins exige --live; --check
conserva os desconhecidos e exige associações únicas no âmbito pedido. Não prova
a unidade inteira ou integridade dos bytes. [Contrato](../domains/services/PROVENANCE.md).

`inspect service:user:ai-local-telemetry-authority.service --json` distingue
base_fragment (Stack), activation.policy_authority (Stack) e implementação
(Resource Governor), com referências commitadas e hashes. Isso não declara o
valor de ativação desejado, a revisão instalada ou os overrides restantes.
As relações de autoridade são consultáveis em dependencies --reverse sem
expandir a seleção dos gestores. [Fronteira](../domains/containers/AI-LOCAL.md).

O ensaio `test --environment vm --scenario storage-mounts --json` pré-visualiza
uma montagem Btrfs loop sintética dentro da VM; --execute inicia só esse guest.
O gestor system valida candidatos /etc/fstab com findmnt --verify antes de alterar
alvos, caso esse ficheiro venha a ser declarado. Isso não acrescenta uma declaração
nativa ou executa montagens no plan. [Contrato, recuperação e limites](../domains/storage/RECOVERY.md).


## Pedidos de ativação e guias associados

inspect service:system:netmap-dump.service --json mostra os pedidos condicionais
em responsibilities.activation.request_routes e os guias relacionados em
related_procedures. A intenção de enablement, autorização e runtime continuam
separados. Não se executam serviços para gerar estes campos e a seleção de
plan/apply não é ampliada. [Contrato e estado observado](../domains/networking/DIAGNOSTICS.md#pedidos-de-ativação-e-observação-de-22-10-2026).
