# Consultar e alterar

| Pergunta | Comando / interpretação |
| --- | --- |
| Onde está o Tailscale? | `./sysworkspace inspect tailscale` |
| Que ficheiros controlam DNS? | `./sysworkspace inspect dns` |
| Porque existe o serviço de routing? | `./sysworkspace inspect routing` |
| Que aplicação fornece um executável? | `./sysworkspace binary NOME --json` |
| Onde estão os argumentos de boot e quais foram lidos? | `./sysworkspace inspect boot`; `./sysworkspace boot --json` |
| De onde vem uma unidade gerada? | `./sysworkspace generated --json`; `inspect service:SCOPE:UNIDADE` |
| Quais os fragmentos/drop-ins carregados que correspondem ao Git? | `./sysworkspace inspect COMPONENTE --live` |
| Que relações estão comprovadas? | `./sysworkspace dependencies routing --json` |
| O que pode referenciar este recurso? | `./sysworkspace dependencies protonvpn --reverse` |
| Que recursos estão versionados? | `./sysworkspace list all --classification MANAGED` |
| O que foi apenas observado? | `./sysworkspace list all --classification OBSERVED` |
| O que está fora dos manifestos? | `./sysworkspace discover` |
| Que diferenças são determinísticas? | `./sysworkspace drift --grupo rede --json` |
| Como simular? | `./sysworkspace plan --layer system --system-group network` |
| Como recuperar? | `./sysworkspace rollback --layer system` mostra o comando; ver RECOVERY |

`inspect service:user:dms.service` localiza os drop-ins geridos sem inferir
ativação. `inspect command:ip` mostra o provider RPM declarado; `binary ip` consulta
os fornecedores observados em raízes globais explícitas. `list binaries` é offline;
`binary --catalog --json --output local/binary-provenance.json` guarda uma baseline
privada dos nomes catalogados. Acrescentar `--write` publica explicitamente a seleção
sanitizada em manifests/observed/executables.json; inspect/dependencies passam a
mostrar evidência datada, sem declarar instalações. O [contrato de proveniência](../domains/packages/README.md#origem-de-executáveis)
separa nomes, fontes revistas, metadados RPM/uv/npm/Python user, aliases e estado não verificado.

`list packages` inclui pacotes declarados e observações datadas; `list network`
filtra o domínio. IDs exatos (`home:.zshrc`, `system:/etc/...`, `package:tailscale`)
eliminam ambiguidades. `inspect` mostra os membros declarados; `dependencies`
segue relações dirigidas transitivamente, preservando tipos e confiança.
`before` é ordenação e `zone-for` é associação; nenhuma significa por si só uma
dependência de execução. Impacto é uma lista de referências conhecidas, não uma
promessa de completude. Ausência de relação significa desconhecido.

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

MANAGED tem declaração num gestor (pode exigir seleção explícita); OBSERVED é
metadado sem adoção; EXTERNAL pertence a outra autoridade; DYNAMIC é runtime;
UNMANAGED é candidato sem gestão demonstrada; MANUAL precisa de procedimento;
SENSITIVE assinala uma fronteira de privacidade. Não são provas de presença nem
rótulos de segurança. Uma app pode ter preferências MANAGED e credenciais SENSITIVE.
Os nomes em `/usr/local/bin` no audit são candidatos: cruzar com o catálogo antes
de concluir que não têm gestor. Recursos descobertos nunca são adotados sozinhos.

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

`owners` consulta propriedades selecionadas do systemd e a base RPM; não lê conteúdo
de unidades nem ambientes. Unidades inválidas/geradas são isoladas para não ocultar
as restantes. O relatório local conserva metadados; a observação partilhável em
`manifests/observed/ownership.json` contém apenas unidade/scope/pacote/summary e data,
sem caminhos HOME/projetos. A lista units conserva origens únicas; ambiguous_units
é uma extensão opcional com os candidatos, sem eleger um proprietário. A origem
RPM não define intenção de ativação. `inspect service:system:systemd-network-generator.service`
mostra os candidatos publicados e coverage mantém a revisão pendente, com um
contador separado ambiguous_rpm_origins. [Contrato de origem](../domains/services/README.md#origem-rpm-e-ambiguidades).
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
SUDO_ASKPASS=/usr/libexec/seahorse/ssh-askpass sysworkspace audit-privileged --authenticate --write --output local/security-policy.json
sysworkspace inspect ssh
sysworkspace inspect selinux
```

Sem `--authenticate`, usa apenas sudo -n, sem diálogos. Com essa opção, uma única
chamada sudo executa cinco comandos fixos de leitura: nft list tables, sshd -T,
nomes de ficheiros Polkit a um nível, visudo -c e semodule -lfull. O batch usa
Python isolado/biblioteca padrão; não importa módulos do checkout como root nem
aceita comandos do utilizador. Nenhuma política/unidade/configuração é alterada.
Erros brutos não são publicados e o relatório local usa modo 0600.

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
