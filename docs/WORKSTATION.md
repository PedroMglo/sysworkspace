# Gerir e reproduzir o Fedora

O repositório `sysworkspace` inclui a estação Fedora: aplicações, pacotes,
configurações, serviços e desktop. Os gestores de
HOME, pacotes e sistema continuam a ser os responsáveis por aplicar as mudanças.
`scripts/workstation.py` oferece uma entrada comum e observa as peças que ainda
não estão declaradas.

## Checkout principal da estação

Na máquina ativa, /home/pmglo/sysworkspace contém a branch da entrega e as fontes
por onze domínios. A CLI global está registada para esse caminho, sem depender da
worktree técnica. Consultar [a migração local](reviews/2026-10-24-local-organization.md)
para o trabalho preservado noutra branch e os backups exatos. Não houve merge em
main ou deslocação de /etc/XDG. Mudar de branch muda fontes; não aplica essas
configurações ao Fedora automaticamente.

## Estado desejado e estado observado

| Informação | Fonte | É restaurada? |
| --- | --- | --- |
| Grupos de pacotes e versões capturadas | `manifests/packages.json` | sim, com DNF e os repositórios declarados |
| Aplicações Flatpak e remotes | `manifests/flatpak.json` | sim, pelas regras do gestor de pacotes |
| Ficheiros e preferências revistas | `manifests/files.json`, `domains/*/home/`, `domains/*/profiles/` | sim, com backup e rollback |
| Outputs com criação inicial | `manifests/files.json`, `domains/*/seeds/` | só quando ausentes; depois pertencem à aplicação |
| Configuração e ações do sistema | `manifests/system.json`, `domains/*/files/` | sim, pela transação privilegiada |
| Relação entre app, pacotes, ficheiros e passos locais | `manifests/applications.json` | catálogo, validado contra os outros manifestos |
| Todos os RPM, pedidos DNF, Flatpak e estados de unidades | `local/snapshots/*.json` | inventário para comparar e adotar |
| Inventário partilhável e decisões de cobertura | `manifests/observed/`, `manifests/capture-policy.json` | metadados e exclusões justificadas |
| Ferramentas e extensões | `manifests/tooling.json` | VS Code, uv e npm por tipo; Python user como referência |

Os grupos adicionais `seguranca`, `shell`, `dev-extra`, `virtualizacao`, `backup`
e `diagnostico` são opcionais. `desktop-base` e `gestao` são os grupos
selecionados por omissão. `--todos` seleciona todos os grupos declarados, não todos
os pacotes encontrados na máquina. Os grupos `hardware-*` ficam fora de
`--todos`; selecionar explicitamente com `--grupo` após rever o hardware.

Atuin mantém a fonte revista, mas config.toml não é capturado integralmente: o
[formato admite cabeçalhos de autenticação](https://docs.atuin.sh/latest/configuration/config/#extra_headers).
Editar as folhas revistas no fragmento TOML; o gestor HOME usa TOML Kit para
preservar os campos restantes e os metadados iniciais existentes. Históricos,
chaves, contas e cabeçalhos privados ficam locais. [Contrato e limites](adr/0016-partial-toml-preferences.md).

O manifesto declara 288 nomes de pacotes em 24 grupos e regista todos os RPM instalados,
os estados das unidades e uma decisão para cada pacote pedido explicitamente.
Imagem live, kernels antigos, providers de repositórios, CUDA e RPMs sem origem
reproduzível têm motivos explícitos no inventário.

## Antes e depois de alterar o sistema

```sh
python3 scripts/workstation.py status
python3 scripts/workstation.py snapshot --output local/snapshots/antes.json

# Instalar uma app ou fazer uma alteração pretendida no sistema.

python3 scripts/workstation.py snapshot --output local/snapshots/depois.json
python3 scripts/workstation.py diff local/snapshots/antes.json local/snapshots/depois.json
python3 scripts/workstation.py discover
python3 scripts/capture_inventory.py --write  # atualizar metadados versionados
```

O inventário lê a base RPM, os pedidos DNF com `--cacheonly`, os IDs das apps
Flatpak, os nomes/estados de unidades e os nomes das entradas de `.config` e
`.local/bin`. Só os ficheiros já declarados são lidos para comparar os hashes.
Não exporta os conteúdos das configurações descobertas, o ambiente dos serviços,
o dconf completo, perfis de browsers, keyrings ou dados das apps.
As listagens reutilizam a fronteira de auditoria que recusa symlinks no HOME ou
nos pais, antes de enumerar destinos. Um caminho externo deixa a captura incompleta.
O inventário de serviços publicado em Git omite unidades transitórias com
identificadores de processos/sessões; os snapshots locais conservam-nas para
diagnóstico. Unidades persistentes, mascaradas e de autostart continuam incluídas.

Falhas de recolha aparecem como **indisponível**, nunca como uma instalação vazia.
Por exemplo, um bus de sessão inacessível não significa que todos os serviços do
utilizador foram removidos. A comparação preserva arquiteturas RPM distintas,
múltiplos kernels e instalações Flatpak de utilizador/sistema.

`status --json`, `inventory --json`, `discover` e `diff --json` permitem alimentar
outras ferramentas. Os snapshots usam permissões `0600` e o diretório `local/`
está excluído do Git. `--target-home` muda apenas o HOME observado/gerido; os
pacotes e serviços continuam a ser os da máquina onde o comando corre. Em
plan/apply/capture, um HOME alternativo exige apenas --layer home; não pode
sugerir isolamento de operações noutras camadas. Inventário/status conservam
a observação global da máquina ativa.

Nomes observados de ficheiros já integralmente declarados resolvem a identidade
HOME existente. Por exemplo, inspect observed-config:user-dirs.dirs --json e paths
observed-config:user-dirs.dirs --json localizam home:.config/user-dirs.dirs, a fonte
e o gestor manage. Os IDs antigos continuam aceites por inspect, paths,
dependencies e drift --component. O JSON apresenta o ID canónico e query_aliases;
consumidores que guardavam um ID observado devem usar esse mapa. Os snapshots
históricos não são alterados. Fragmentos e diretórios continuam com gestão parcial.

## Adotar uma aplicação

1. Identificar o pacote e o repositório de origem. `discover` lista os pacotes com
   motivo DNF User, External User ou desconhecido ainda não declarados, para
   revisão; Group, Dependency e Weak Dependency mantêm-se separados. Nenhuma
   destas razões declara intenção de instalação. Identificadores opacos do
   instalador não são convertidos em origem Fedora; ver [origens observadas](../domains/packages/OBSERVED.md).
2. Pré-visualizar e depois acrescentar o pacote:

   ```sh
   python3 scripts/workstation.py track-package NOME --group apps
   python3 scripts/workstation.py track-package NOME --group apps --write
   # Grupo novo: --group produtividade --description "Apps de produtividade"
   ```

3. Rever/criar o `.repo` necessário nas origens declaradas em packages.json (`domains/packages/optional-repos/`) e associá-lo ao
   grupo em `manifests/packages.json`. Um RPM instalado por ficheiro pode precisar
   de um asset com origem e SHA-256; só declarar o nome não preserva esse RPM.
4. Acrescentar **ficheiros específicos** a `manifests/files.json`; criar as fontes
   revistas em `domains/DOMINIO/home/`, com domain/source e variantes explícitas. Usar `ini_keys: true` com um fragmento INI de chaves
   selecionadas, ou `json_keys` para selecionar campos JSON. A captura mantém
   apenas essas chaves e o restauro conserva o estado privado já existente.
5. Registar a app, os pacotes, os caminhos e os passos locais em
   `manifests/applications.json`. `scripts/check.py` verifica as referências.
6. Capturar versões e rever o diff antes de fazer commit:

   ```sh
   python3 scripts/packages.py capture
   python3 scripts/workstation.py capture --layer home    # só os comandos
   python3 scripts/workstation.py capture --layer home --write
   git diff
   ```

Não copiar `.config` recursivamente. As preferências do KeePassXC demonstram a
diferença: o ficheiro real também pode ter uma identidade privada KeeShare,
enquanto o fragmento versionado só contém preferências revistas. A cache da
seleção da YubiKey e o segredo de challenge-response ficam locais.

Capturar copia do sistema para o repositório: rever o diff primeiro para não
substituir melhorias que ainda não foram aplicadas à sessão.

`preserve_external: true` preserva um alvo cujo pai é um symlink, sem seguir a
ligação durante captura/restauro. O VS Code usa essa regra no armazenamento
externo. Num HOME novo, as preferências revistas são instaladas normalmente.

## Outputs escritos pelas aplicações

`install_policy: "create-only"` exige uma fonte completa, `capture: false` e
`application_writer`. O plano cria apenas destinos ausentes e preserva os
ficheiros regulares existentes, incluindo conteúdo e modo. Recusa links e tipos
especiais; a publicação é exclusiva, sem substituir um ficheiro criado depois do
plano. Preferências JSON/INI e links não podem usar esta política. A ausência do
campo conserva o comportamento replace dos manifestos anteriores.

O catálogo distingue o seed no Git do output DYNAMIC. `paths` identifica
source_role=initial-seed; `drift` usa comparison_scope=bootstrap-file e verifica
apenas a presença de um ficheiro regular. Não declara desejados o hash ou o modo
regenerados. Alterar um seed não atualiza uma instalação existente; modificar as
preferências da aplicação responsável. O primeiro uso são cores e cursor DMS:
[inputs e limites](../domains/desktop/GENERATED.md).

O journal continua a guardar estados normais antes/depois e o rollback exige que
não tenham mudado entretanto. Se a aplicação regenerar o output, conservar e rever
essa alteração antes de recuperar. `--force` pode apagá-la e exige decisão explícita.
Numa falha de apply, o rollback automático faz a mesma verificação global; se for
bloqueado, o journal conserva todos os alvos/fases, apply_failed e recovery-required.
O caminho do backup é mostrado para recuperação. O [protocolo HOME durável](adr/0009-durable-home-recovery.md)
acrescenta agora fases por alvo, exclusão de escritores novos e recover após
interrupção, mantendo os backups. [Decisão dos outputs](adr/0006-application-output-seeds.md).

## Regras DMS num ficheiro com responsabilidades distintas

dms_window_rules=true declara um fragmento persistente, com preservação dos IDs
automáticos confirmados pelo adaptador. A fonte vive em domains/desktop/fragments/;
capture exclui esses IDs, e plan/drift comparam só os blocos de utilizador e modo.
IDs repetidos, conteúdos sem marcador e formatos desconhecidos bloqueiam antes
da aplicação. O formato não pode ser combinado com INI/JSON, links ou create-only.
[Uso e prova nativa](../domains/desktop/GENERATED.md#regras-persistentes-e-regra-automática).
O rollback mantém snapshots completos e proteção de qualquer edição posterior;
[compatibilidade, concorrência e migração](adr/0007-dms-rule-fragments.md).

## Inputs xray e fallback inicial DMS

dms_layout_state=true usa o módulo Lua revisto apenas como fallback completo
quando ausente. Em ficheiros existentes, captura/compara os dois estados xray e
o modo; preserva geometria e alvos gerados. Uma mudança exige regeneração DMS,
indicada no plano, sem restart/reload automático. Uma geração posterior continua
a bloquear o rollback completo. [Uso e limites](../domains/desktop/GENERATED.md#estados-xray-e-layout-gerado)
e [decisão de migração](adr/0008-dms-layout-inputs.md).

## KeePassXC no ícone da barra

A fonte XDG genérica cria o autostart com `--minimized` apenas quando o alvo está
ausente; ficheiros existentes pertencem à escolha local e são preservados.
Em Hyprland, um drop-in da unidade gerada pelo systemd ordena o
arranque depois de `dms.service` e executa `keepassxc-tray-ready`. Este helper
espera até haver um host StatusNotifier registado, para evitar uma aplicação
oculta sem ícone quando o painel ainda estava a iniciar. Fora de Hyprland,
mantém o autostart normal. A espera tem limite e o serviço tenta recuperar de
uma falha; não lança duas instâncias.

Depois de aplicar estas fontes a uma sessão existente:

```sh
systemctl --user daemon-reload
systemctl --user restart app-org.keepassxc.KeePassXC@autostart.service
systemctl --user status app-org.keepassxc.KeePassXC@autostart.service
```

A configuração versionada não escolhe um cofre nem contém credenciais. A
base de dados, os fatores de desbloqueio e a seleção da YubiKey permanecem
locais. O arranque da aplicação e o desbloqueio do cofre são operações distintas.

## Ferramentas e extensões

```sh
python3 scripts/tooling.py capture --write
python3 scripts/tooling.py plan --locked
./sysworkspace plan --layer tooling --tool-kind uv --tool ms-fabric-cli --locked
python3 scripts/workstation.py apply --layer tooling --tool-kind vscode
python3 scripts/workstation.py apply --layer tooling --tool-kind uv
python3 scripts/workstation.py apply --layer tooling --tool-kind npm
```

O manifesto inclui 67 extensões, seis ferramentas uv, um pacote npm e os
metadados de 225 distribuições Python do utilizador. Não exporta contas, MCP,
armazenamento de extensões nem URLs privados dos receipts uv. Origens uv não
revistas ficam manuais. `tooling.py requirements` exporta o ambiente Python
observado para reconstruir e rever num ambiente virtual separado; não modifica
o Python do sistema nem usa `--break-system-packages`.

O [Microsoft Fabric CLI](../domains/development/FABRIC-CLI.md) tem uma preferência
JSON parcial neste domínio; autenticação, caches e recursos remotos conservam
gestão própria. O pedido Python portátil opcional de uma ferramenta uv vive em
tooling.json, separado da versão observada em pyvenv.cfg. Capture preserva pedidos
já declarados, sem promover paths ou versões observadas a requisitos. Drift
compara esse pedido apenas quando há metadados suficientes, sem executar a app.

--tool seleciona nomes/IDs exatos para plan/apply e exige apenas a camada tooling
e um --tool-kind explícito; também existe no gestor como --kind/--tool. --locked
do coordenador encaminha as versões capturadas para packages/tooling; nas outras
camadas não há seleção de versões. Plan não resolve downloads ou dependências.
O preview --json do coordenador só mostra comandos, sem executar os gestores;
o plano normal selecionado é necessário para a validação do manifesto.

## Reproduzir num novo Fedora

O [guia de restauro](RESTORE.md) é o percurso autoritativo por etapas e remete
para cada domínio. Selecionar pacotes, perfil HOME e grupos system separadamente;
portable só muda fontes HOME, não os drivers, boot ou defaults system. Não executar
uma aplicação global como ensaio nem usar o sistema ativo como instalação limpa.

```sh
./sysworkspace paths --domain networking
python3 scripts/packages.py grupos
./sysworkspace plan --layer packages --grupo dev
./sysworkspace plan --layer home --profile portable --component mime
./sysworkspace plan --layer system --system-group journald
```

Estes planos têm âmbitos diferentes. Os pacotes incluem os grupos default;
--component só seleciona HOME para plan. A aplicação de HOME exige os mesmos
--home-target explícitos revistos. Os passos de escrita e recuperação de cada
camada estão no guia; não os executar em lote para eliminar diferenças.

`apply` exige `--layer`; podem repetir-se camadas e são executadas na ordem
indicada. O erro de uma camada interrompe as seguintes. HOME e sistema têm as
suas próprias transações e rollback; não existe uma única transação que reverta
pacotes, serviços e ficheiros em conjunto. DNF/Flatpak mantêm os seus fluxos de
autenticação. `plan` e `capture` sem `--write` não executam captura nem instalação.

Para plan/apply/capture, `--json` devolve apenas os arrays de comandos com
execute=false: não chama os gestores, não valida os alvos e não compara o estado
real. Para ver o plano de alteração efetivo, usar plan sem --json. --json combinado
com --write é recusado antes da execução. Compatibilidade: esta flag era aceite
mas ignorada nestes três comandos, pelo que apply --json executava a aplicação
e nem sequer devolvia JSON válido. Passa agora a preview explícito, consistente
com recuperação. Fluxos que pretendem aplicar/capturar devem omitir --json;
apply sem --json e capture --write conservam os comandos e gestores existentes.
Nas consultas como status/drift/inventory, --json continua a selecionar apenas
o formato do resultado de leitura.

Passar `--grupo` para selecionar pacotes opcionais e `--system-group` para grupos
do sistema. Seletores sem a camada aplicável são recusados antes da delegação,
também em JSON. Capture não admite --grupo/--todos/--tool-kind porque esses filtros
não eram encaminhados; plan/apply recusam --write. --todos e --grupo passam juntos
ao gestor packages, preservando um grupo manual solicitado explicitamente.
[Contrato, incompatibilidades e migração](adr/0023-layer-selector-contract.md). A configuração PAM/YubiKey continua opt-in; a enumeração de serviços
num inventário não ativa unidades nem copia credenciais para outra máquina.

Para desfazer configurações, usar `manage.py rollback --backup DIR` ou
`system.py rollback`, conforme a camada, como descrito em [RESTORE](RESTORE.md).
Pacotes não são removidos pelo gestor HOME.

Para operações HOME interrompidas, consultar `sysworkspace history --layer home
--execute` e validar `sysworkspace recover --layer home --dry-run --execute` antes
de recuperar. --execute delega essa leitura no gestor; --json só mostra o comando.
O [guia de recuperação](RECOVERY.md) distingue journals novos e prepared antigos
que exigem revisão de propriedade. O motor HOME vive em
scripts/workstation_core/home_transactions.py; manage.py mantém planos, formatos e IO.

### Aplicar apenas os ficheiros revistos

O gestor HOME aceita `--only` repetido com alvos exatos do manifesto,
relativos ao HOME. Um nome desconhecido interrompe a operação antes de escrever.
Os restantes ficheiros nem são lidos para gerar o plano; isto permite preservar
preferências locais e configurações de outras sessões.

```sh
python3 scripts/manage.py plan --only .local/bin/ia-barra \
  --only .config/dms/plugins/IAStatus/IAStatusWidget.qml
python3 scripts/manage.py apply --only .local/bin/ia-barra \
  --only .config/dms/plugins/IAStatus/IAStatusWidget.qml
```

A transação guarda apenas os alvos selecionados, com os mesmos backups,
permissões, idempotência e verificações de symlinks do restauro completo.
`rollback --backup DIR` repõe essa transação inteira; não aceita `--only`.
Sem seleção explícita, `plan` e `apply` continuam a gerir todo o manifesto.

### Contextos SELinux HOME

O journal HOME schema=3 guarda ownership, contexto SELinux, ACL de acesso e
user.* dos alvos selecionados. Preserva-os na substituição do mesmo tipo; o modo
declarado controla a máscara ACL pelo kernel. Novos tipos/destinos usam lookup
lexical da política Fedora, com python3-libselinux no perfil desktop-base ou CLI
fixo para Python isolado. Sem regra/política visível, conserva o contexto de
criação e explicita esse âmbito. Uma falha não é ausência de atributos.

Os valores são backups privados 0600, nunca dados da captura ou configurações
Git. Não lê valores de capabilities, assinaturas ou outros namespaces que exigem
procedimento próprio. [Política, limites e compatibilidade](adr/0010-home-inode-metadata.md).
Journals antigos não tinham esses atributos e não provam o seu restauro histórico;
conservam metadata_warnings e o âmbito histórico incompleto.

Uma label existente personalizada é preservada, não reconciliada automaticamente
ao default. Para rever uma divergência, verificar o alvo exato com matchpathcon -V.
Se a política padrão for a pretendida, rever `restorecon -n -v /CAMINHO/DO/ALVO` e
corrigir só esse alvo com `restorecon -v /CAMINHO/DO/ALVO`. Não seguir symlinks,
usar recursão no HOME ou substituir labels personalizadas sem revisão.
[matchpathcon](https://man7.org/linux/man-pages/man8/matchpathcon.8.html) consulta
a política; [restorecon -n](https://man7.org/linux/man-pages/man8/restorecon.8.html)
mostra a correção sem alterar labels. Os comandos operam sobre a política instalada,
não sobre o contexto histórico guardado num backup de bytes.

Registar o contexto atual antes dessa correção explícita num relatório privado.
Uma edição posterior só de metadados bloqueia rollback novo por defeito; force
continua uma decisão revista. A prova enforcing/ACL/cortes em VM tem âmbito
específico; não autoriza aplicar configurações críticas na conta ativa.

## KeePassXC e autenticação

`python3 scripts/workstation.py apps keepassxc` mostra os requisitos e passos.
As preferências incluem início recolhido no ícone da barra, uma instância e
integração com o browser. O autostart não fixa o caminho do cofre: abrir uma vez
a base de dados privada no novo sistema permite ao KeePassXC recordar o caminho.

Na estação ativa, a revisão de 17/10/2026 encontrou um override local de autostart
que acrescenta o cofre ao `Exec` com `--minimized`. Foi preservado; o caminho
privado não foi copiado para a fonte genérica. Numa recuperação, se for necessário
manter essa escolha explícita, editar localmente `Exec=/usr/bin/keepassxc
--minimized /caminho/local/do/cofre.kdbx`, mantendo o caminho devidamente entre
aspas se contiver espaços. Rever este alvo antes de o aplicar; o desvio conhecido
é esperado. A seleção de fatores de autenticação continua exclusivamente local.
O autostart tem capture=false e create-only; uma captura não importa o caminho
privado e apply preserva o ficheiro regular existente, incluindo modo. A fonte
genérica vive em domains/security/seeds/autostart para novas instalações. O drift
verifica só presença, sem afirmar Exec/ativação efetivos. [Decisão e migração](adr/0019-private-autostart-seed.md).

A configuração INI mantém os valores privados através de `ini_keys`; o manifesto
exige modo 0600. O config do Atuin também usa 0600, preservando a permissão já
praticada pela aplicação. Históricos, bases de dados e cofres não são capturados.

### Preferências DMS e estado local

`settings.json` usa `json_keys`: os campos listados no manifesto são geridos
e capturados. A aplicação preserva outras chaves, incluindo `screenPreferences`
e extensões futuras. `barConfigs` e `dockConfigs` são preferências selecionadas por inteiro;
rever a sua disposição antes de aplicar. A forma dos widgets (objeto com
`id`/`enabled`) e as opções `island*` acompanham a serialização do DMS instalado.
Não copiar a pasta DMS nem os seus caches recursivamente.

As fontes Dux 2 vivem em .config/dms e .local/state/dms nos domínios responsáveis.
`json_initial_keys` identifica metadados da fonte usados na criação de um ficheiro
ausente. Ficam fora de json_keys: versões existentes não são reconciliadas e a
captura conserva o valor inicial revisto no Git, sem importar o valor da aplicação.
O contrato exige listas disjuntas e valores iniciais presentes na fonte. Settings
usa configVersion=42, session=7 e monitors version=1; clsettings seleciona apenas
os seis campos declarados. O marcador .firstlaunch é um seed sem captura/reconciliação.
Preservar uma versão mais recente não prova compatibilidade dos seus dados com
schemas futuros. [Migração, testes e aplicação](adr/0015-dux-namespace-migration.md).

`sysworkspace test --environment dms-preferences` mostra o comando; --execute
corre o ensaio e grava local/dms-preferences-report.json privado. A chamada direta
`python3 scripts/audit_dms_settings.py --roundtrip --output local/dms-store.json`
usa só bibliotecas públicas instaladas e valores sintéticos/revistos no Git,
em Bubblewrap sem HOME, rede ou sockets da sessão. Não usar --live para este
ensaio; esse modo separado interage com a aplicação e não foi executado nesta etapa.

`dms/cursor.lua` é gerado a partir de `cursorSettings`: neste estado,
`System Default`/24. A revisão encontrou um ficheiro Adwaita antigo, que o DMS
regenerou ao reler as preferências. Editar apenas o ficheiro gerado faria a
divergência regressar; a preferência deve ser alterada no DMS e revista na fonte.

O cofre, os backups do cofre, as identidades KeeShare e os scripts pontuais que
migraram credenciais não entram no repositório. Restaurar preferências não altera
os fatores de autenticação de uma base de dados nem configura slots da YubiKey.

## Limites de reprodução

### Compatibilidade com o nome anterior

O projeto chamava-se `fedora-hyprland`. Os caminhos existentes de transações
`/var/backups/fedora-hyprland`, `/var/lib/fedora-hyprland`, o respetivo lock e
`~/.local/state/hyprland-setup/` mantêm-se para preservar backups e recuperação
com versões atualizadas. O novo lock HOME coordena apenas escritores
que o adotem; as versões HOME antigas não tinham exclusão mútua. O comando `desktop-doctor` prefere
`~/sysworkspace` e aceita `SYSWORKSPACE_REPO`; a variável antiga
`FEDORA_HYPRLAND_REPO` continua suportada.

Os destinos lógicos /usr/local/sbin continuam válidos quando o SO fornece o
alias root exato para bin. A [política de resolução](adr/0012-fedora-local-sbin-alias.md)
conserva consumidores e backups; novos journals fixam o destino físico e os antigos
mantêm leitura/recuperação com avisos explícitos. Atualizar o gestor em conjunto
com o leitor privilegiado; não reescrever históricos para os novos caminhos físicos.

### O que precisa de outros procedimentos

Uma lista de pacotes não preserva versões que saíram dos repositórios. `--locked`
do gestor de pacotes exige as versões capturadas, mas pode falhar se deixaram de
estar disponíveis. Kernels, NVIDIA/CUDA, discos, utilizadores/grupos, Secure Boot,
imagens de VMs/containers, dados pessoais e inscrições de autenticação precisam
de procedimentos próprios. Os seus nomes podem aparecer no inventário sem que
sejam requisitos automaticamente restauráveis.

Consulta das opções DNF5: [documentação oficial de repoquery](https://dnf5.readthedocs.io/en/latest/commands/repoquery.8.html).

## Domínios e consulta central

Todas as fontes declaradas estão em domains; ver [ADR 0002](adr/0002-complete-source-domains.md).
`paths --domain NOME` resolve o mapeamento real de origens, variantes e destinos.
Os gestores mantêm fallback para manifestos antigos, sem manter cópias antigas no
Git. `coverage --live` expõe lacunas de adoção, probes e responsabilidades.
O catálogo é derivado dos manifestos; observações privadas continuam em local/.
[Operações](OPERATIONS.md) · [cobertura atual](COVERAGE.md).
