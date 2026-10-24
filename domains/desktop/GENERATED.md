# DMS: configuração persistente e ficheiros gerados

Revisão inicial de 21-10-2026 da instalação DMS/dms-cli 1.6.3-1.fc44; a secção
final regista a revisão posterior do pacote 2.0.0/Dux Shell. A origem RPM
identifica os pacotes; não prova integridade do código nem execução histórica de
um generator. Foram lidos apenas fontes públicas do pacote e ficheiros já
declarados no Git, sem abrir perfis autenticados ou executar a sessão.

## O que está confirmado

O módulo versionado hyprland.lua exige os cinco módulos base de dms/ no arranque.
Carrega agora também o input persistente binds-user.lua depois de binds.lua,
quando o ficheiro existe; a ausência mantém compatibilidade numa migração parcial.
A reprodução precisa de disponibilizar esses destinos antes de serem carregados;
removê-los da conta sem substituição pode quebrar a sessão. Alterar fontes no
repositório não altera por si só esses destinos.
Os ficheiros versionados têm cabeçalhos gerados; isso não demonstra que todo o
conteúdo seja descartável ou que tenha sido produzido no último arranque.

A inspeção de /usr/share/quickshell/dms/Services/HyprlandService.qml confirmou:

| Recurso | Capacidade do código instalado | Contrato de gestão |
| --- | --- | --- |
| cursor.lua | generateCursorConfig usa cursorSettings e systemDefaultCursorTheme; escreve o ficheiro ou um cabeçalho vazio | manage cria o seed apenas quando ausente. O DMS gere conteúdo e modo posteriores; cursorSettings já faz parte da seleção JSON revista. systemDefaultCursorTheme e restantes preferências não são adotados por esta mudança. |
| colors.lua | O template RPM hyprland.toml mapeia hypr-colors.lua para CONFIG_DIR/hypr/dms/colors.lua; Theme.qml chama dms matugen queue | manage cria apenas o seed inicial. A aplicação gera as cores; o seed não impõe uma paleta a uma instalação existente. |
| layout.lua | doGenerateLayoutConfig usa preferências de raio, gaps, borda, bar e frame; loadLayoutXrayState lê o próprio ficheiro antes de regenerar | manage compara/captura só dois estados xray e modo; a fonte completa é fallback inicial. Geometria e alvos gerados permanecem sob gestão DMS. |
| binds.lua | Fragmento base lido pela integração; a edição CLI testada não o alterou | Conserva a gestão HOME existente; não foi classificado como output descartável. |
| binds-user.lua | dms keybinds set escreve os overrides neste ficheiro; show segue o include | Input persistente MANAGED, com captura explícita e fonte revista; não é seed nem cache. |
| windowrules.lua | ensureWindowrulesConfig cria o ficheiro ausente; CompositorService usa dms config windowrules add/remove para dms-floating-windows | manage reconcilia/captura só os blocos persistentes; preserva a regra automática da aplicação. Fonte parcial em fragments/hypr/dms/. |

SHA-256 do módulo inspecionado:
b00b403175ececd984e5a7b988d001b5a9a97a9062d3af2f81ac92cb5bc75857.
Uma versão/ficheiro diferente exige repetir a inspeção.

O template e a configuração Matugen pertencem ao RPM dms; a CLI pertence a
dms-cli 1.6.3-1.fc44 e Matugen é 4.2.0-1.fc44. Os ficheiros públicos inspecionados:

| Fonte instalada | SHA-256 |
| --- | --- |
| matugen/configs/hyprland.toml | 38f6afec1840719c300810f614bdb1c4f9bf3a1b20b8cfced04edea0188c43fb |
| matugen/templates/hypr-colors.lua | 353b18ba266a9ea44fc1739b5486e6875a6ffe854293ca297089226c59f5ded4 |
| Common/Theme.qml | 6081226a8a69ae35a99773e3afd30b3c547659cb49213020495d97f624db005c |

Os cabeçalhos de binds.lua não foram usados como prova de geração descartável.
KeybindsService.qml referencia binds.lua e binds-user.lua. A CLI instalada confirmou
que set escreve o segundo. O código CompositorService.qml confirma também a escrita
automática da regra dms-floating-windows; SHA-256
bbea8aff8c8a5d257153ad413b41336f1e97398b91d446acebd2f3f2572d53f0.

## Como consultar e alterar

Usar inspect/paths para os recursos home:.config/hypr/dms/NOME.lua e para
home:.config/dms/settings.json. O manifesto files.json conserva as
fontes e a seleção JSON revista; os restantes campos da aplicação ficam locais.
Comparar o plano antes de qualquer aplicação. O restauro HOME não reinicia DMS ou
Hyprland, mas uma escrita num ficheiro observado pela sessão pode ser consumida
pela aplicação; não testar essa alteração na sessão ativa.

As fontes iniciais de cursor.lua/colors.lua ficam em seeds/hypr/dms/ deste domínio,
com install_policy=create-only e capture=false no manifesto. O catálogo marca o
output DYNAMIC e explicita a responsabilidade inicial do manage e o writer posterior.
paths identifica source_role=initial-seed; drift verifica apenas presença/tipo no
âmbito bootstrap-file. Não captura nem reconcilia conteúdo/modo desses outputs.
Alterar cursorSettings na fonte JSON revista para configurar o cursor; usar as
preferências e o generator DMS/Matugen para o tema. Alterar o seed só afeta destinos
ausentes, sem forçar defaults num perfil existente.

Uma diferença nos restantes snapshots completos exige revisão: pode corresponder a preferência
persistente, output atualizado ou fonte Git ainda por aplicar. O diagnóstico não
atribui a causa só pelo hash.

## Prova de criação, regeneração e recuperação

Os testes HOME isolados verificam criação, segunda aplicação, preservação de
conteúdo/modo e exclusão da captura; recusam links/FIFO e uma criação concorrente.
O journal mantém os estados normais que as versões anteriores de rollback leem.
Se a aplicação regenerar um output criado pelo gestor, o rollback recusa removê-lo
até revisão explícita. Uma falha posterior também o conserva e deixa as escritas
concluídas recuperáveis, em vez de apagar a regeneração.

O gerador DMS/Matugen real foi executado com um tema hexadecimal sintético num
sandbox Bubblewrap, sem rede, HOME, sessões, sockets ou credenciais do anfitrião.
/usr estava read-only; só um diretório de teste temporário estava ligado com escrita.
A geração alterou colors.lua; a reaplicação conservou o resultado; o rollback
normal bloqueou e um force explícito apenas nesse fixture recuperou a ausência.
Os outros outputs produzidos pelo programa ficaram no mesmo HOME temporário.
Repetir com `sysworkspace test --environment dms-outputs` para pré-visualizar
e acrescentar `--execute` para executar o ensaio descartável. O comando direto
é `python3 -I automation/testing/dms_outputs.py --run`. Requer os programas públicos
DMS/Matugen e Bubblewrap já instalados; nunca instala dependências nem recua para
execução sem isolamento. O relatório privado é local/dms-output-sandbox-report.json,
0600; conserva hashes das fontes utilizadas. Isto prova o percurso
generate testado, não todos os percursos da UI, a geração real do cursor ou o
arranque completo da sessão. Não se executaram scripts de configuração capturados.

## Atalhos editados pela UI

A configuração anterior carregava binds.lua, mas não binds-user.lua. Num HOME de
ensaio, set confirmou a escrita sem que show conseguisse encontrar o novo atalho.
A fonte revista carrega o ficheiro de overrides depois do base e o manifesto
declara-o como input persistente, capturável. O default explícito é vazio;
nenhum atalho local observado foi promovido a intenção. A inspeção de metadados
confirmou a ausência deste ficheiro na máquina nesse momento.
O manifesto instala esse input antes do ficheiro principal e o rollback remove-o
depois de repor o principal. Numa seleção parcial, package.searchpath permite
omitir um ficheiro ausente; um ficheiro existente com Lua inválido continua a
produzir erro. O teste do loader usa Lua 5.4 com os restantes imports simulados.

`inspect dms` reúne os recursos declarados, com âmbito parcial explícito.
`paths home:.config/hypr/dms/binds-user.lua` localiza a fonte. Depois de uma
edição intencional na UI, pré-visualizar apenas a captura desse input:

```sh
sysworkspace capture --layer home --home-target .config/hypr/dms/binds-user.lua
```

Rever ações/argumentos para excluir segredos antes de usar --write e versionar.
Uma diferença neste input persistente é uma alteração a rever, ao contrário da
regeneração legítima de cores/cursor. Antes do primeiro restauro, preservar/rever
um ficheiro já existente e selecionar conjuntamente o include e o input no plano.
Não testar a migração na sessão ativa. As fontes estão preparadas; a configuração
Hyprland da máquina não foi alterada nesta etapa.

O ensaio `sysworkspace test --environment dms-outputs --scenario bindings`
pré-visualiza. Com --execute, a CLI DMS escreve um atalho sintético, show confirma
a sua inclusão, o gestor captura-o num repositório temporário, reconstrói outro
HOME e confirma novamente a inclusão, idempotência e rollback. Copia apenas
fontes/variantes Hyprland declaradas e os módulos do gestor; não usa perfis privados
nem executa ações dos atalhos. O relatório privado é
local/dms-bindings-sandbox-report.json, 0600. A suite simula só o programa externo;
o ensaio opcional usa os programas reais. Isto prova o parser/include e a reprodução
do input, sem provar um evento físico de teclado ou toda a sessão gráfica.

## Regras persistentes e regra automática

CompositorService.applyDmsWindowFloatingRule mantém o ID dms-floating-windows.
Esse ID pertence à aplicação; os restantes blocos DMS-RULE são inputs do editor.
O manifesto declara dms_window_rules=true e mapeia o fragmento
fragments/hypr/dms/windowrules.lua para o mesmo destino da conta. A fonte revista
começa vazia: o snapshot anterior só tinha a regra automática e nenhuma regra
observada foi adotada. O módulo vazio continua a ser Lua válido antes de o DMS
acrescentar a sua regra, segundo dmsWindowsFloating.

```sh
sysworkspace paths home:.config/hypr/dms/windowrules.lua
sysworkspace plan --layer home --home-target .config/hypr/dms/windowrules.lua
sysworkspace capture --layer home --home-target .config/hypr/dms/windowrules.lua
sysworkspace test --environment dms-outputs --scenario rules --json
```

Editar pela UI/CLI DMS e rever a captura antes de --write; critérios e ações
versionados não devem conter segredos. O gestor conserva blocos automáticos,
reconcilia a ordem dos inputs e gere o modo do ficheiro. Uma alteração isolada da
regra automática não é drift. paths e drift identificam o âmbito
dms-user-window-rules. IDs repetidos, Lua sem marcador e formatos desconhecidos
bloqueiam; o adaptador não interpreta/executa Lua nem tenta adivinhar autoria.

O cenário rules, com --execute, usa a CLI nativa para criar regras sintéticas,
capturar só o input persistente, reconstruir outro HOME, consultar o include,
preservar uma regra automática e reconciliar uma edição do input. Os programas do
gestor ficam fora do mount gravável da aplicação. Relatório
local/dms-rules-sandbox-report.json, 0600. Não prova efeitos em janelas reais nem
o arranque completo da sessão. O plano nativo selecionado passou sem escritas.

Backup/rollback continuam por ficheiro completo: uma mudança posterior da regra
automática também bloqueia a reposição; --force pode apagá-la. Aplicar sem edição
ou regeneração concorrente do DMS; o check entre preview e escrita não constitui
um lock partilhado com a aplicação. Não há reconciliação periódica nem restart
automático. Código, manifesto e fragmento devem evoluir juntos; um gestor antigo
não conhece a política. [Decisão e migração](../../docs/adr/0007-dms-rule-fragments.md).

## Estados xray e layout gerado

O manifesto dms_layout_state=true mapeia fragments/hypr/dms/layout.lua para o
destino habitual. Os bytes iniciais revistos não mudaram. A fonte fornece o módulo
completo quando ausente; num ficheiro existente só os inputs xray/bar_xray e o modo
são desejados. Com inputs iguais, o gestor preserva geometria e todos os alvos
atuais, mesmo que diferirem do fallback. Capture modifica só os inputs na fonte,
conservando o fallback revisto, sem adotar raio/gaps ou namespaces observados.

```sh
sysworkspace paths home:.config/hypr/dms/layout.lua
sysworkspace plan --layer home --home-target .config/hypr/dms/layout.lua
sysworkspace capture --layer home --home-target .config/hypr/dms/layout.lua
sysworkspace test --environment dms-outputs --scenario layout --json
```

Preferir editar xray na aplicação e rever a captura antes de --write. O estado
global é a presença da regra ^dms:.*$; a preferência das barras é o marcador
bar-xray off. O adaptador aceita apenas o formato do generator revisto, sem avaliar
Lua; tipos especiais, duplicações e sintaxe desconhecida bloqueiam para revisão.
paths identifica persistent-state-and-initial-fallback e drift usa dms-layout-state.

Uma mudança de inputs preserva a geometria existente e exige regeneração pelo
DMS, indicada no plano. Ao reativar barras sem alvos existentes, serializa só a
barra base; a aplicação regenera island/frame conforme o contexto. O gestor não
reinicia nem recarrega DMS/Hyprland e não promete efeito visual imediato.
Para importar inputs do Git, aplicar numa janela de manutenção com o DMS parado
e iniciá-lo depois: uma instância em execução conserva os estados em memória.
Alterar a geometria do fallback só afeta instalações novas. Para raio/gaps/borda,
rever as preferências da aplicação e a seleção JSON declarada; os campos não
selecionados continuam fora dessa gestão.

doGenerateLayoutConfig deriva geometria de Theme.windowRadius, barConfigs e dos campos
hyprlandLayoutRadiusOverride, hyprlandLayoutGapsOverride,
hyprlandLayoutGapsOutOverride, hyprlandLayoutBorderSize e hyprlandResizeOnBorder.
No Dux 2, Theme usa radiusStrength ou radiusMode/fixedRadius antes do override
do compositor. Esta relação estática foi revista nas fontes públicas; o probe
de geometria fornece Theme sintético e não prova o rendering desse cálculo.
Os alvos dependem também de dankIslandEnabled, frameEnabled e frameMode. A seleção
JSON é parcial; estas relações não adotam automaticamente todos esses campos.

O cenário layout, com --execute, chama loadLayoutXrayState, generateLayoutConfig,
doGenerateLayoutConfig, setLayoutXray e setLayoutBarXray do módulo instalado, em Qt
offscreen dentro do sandbox. Settings/compositor/Proc são dependências sintéticas;
os comandos de escrita e reload são interceptados e nunca executados. O resultado
é escrito só no HOME do fixture. As quatro combinações passam edição, captura,
reconstrução e regeneração nativa com outro raio/gaps e contexto de frame/island.
A reaplicação preserva o output e o rollback bloqueia a geração posterior.
Relatório local/dms-layout-sandbox-report.json, 0600, com hashes e casos.
Os programas do gestor ficam fora do mount gravável. Não inicia o serviço completo
nem prova arranque gráfico ou o efeito de um controlo numa janela real.
[Decisão e migração](../../docs/adr/0008-dms-layout-inputs.md).

## Ensaios restantes

O contrato inicial de criação está implementado para cores/cursor, com
[migração explícita](../../docs/adr/0006-application-output-seeds.md).
Os inputs xray têm prova nas funções da versão instalada; a sessão gráfica
completa e os controlos fora dos subconjuntos declarados continuam por validar,
sem executar scripts capturados nem depender de dados privados da sessão.
Atalhos têm contrato comprovado no percurso Lua da versão instalada; formatos e
migrações de outras versões/compositores mantêm-se fora dessa prova.

Esta revisão não introduz um novo generator, reconciliador ou ferramenta de
descoberta. A [documentação upstream](https://danklinux.com/docs/dankmaterialshell/installation/)
explica o setup inicial; as conclusões acima são da versão instalada inspecionada.

## Revisão posterior: terminais e Dux Shell 2.0

A instalação observada passou a dms/dms-cli 2.0.0-1.fc44, com origem RPM indicada
como Dux Shell; Matugen continua em 4.2.0-1.fc44. Isso não atualiza automaticamente
as versões/fontes desejadas nem prova origem do binário ou a sessão em execução.
As evidências/hash iniciais acima continuam a identificar a revisão 1.6.3.

Os configs públicos matugen/configs/kitty.toml e wezterm.toml declaram os outputs
kitty/dank-theme.conf, kitty/dank-tabs.conf e wezterm/colors/dank-theme.toml. Os
templates mostram geração integral das paletas e do estilo tab literal revisto.
Esses três snapshots passam para seeds/ no [ADR 0014](../../docs/adr/0014-terminal-theme-seeds.md),
com criação inicial e sem captura/reconciliação posterior. kitty.conf e wezterm.lua
mantêm-se preferências persistentes. Konsole já tem input/template Matugen gerido,
sem output estático declarado. Não se descartam preferências só por serem gravadas
pela aplicação.

O mesmo contrato abrange os dois outputs Neovim explicitamente mapeados no
config público neovim.toml. As fontes iniciais estão em
domains/development/seeds/nvim/; não há reconciliação de paletas ou do bridge
lualine já existentes. O ensaio colors exige agora seis outputs e preserva a
geração na reaplicação/rollback. Não executa o editor: a incompatibilidade do
caminho de preferências no template instalado mantém-se uma limitação explícita
no [ADR 0014](../../docs/adr/0014-terminal-theme-seeds.md#extensão-aos-outputs-neovim).

As paletas GTK3/GTK4 mapeadas nos configs públicos gtk3-dark.toml/gtk3-light.toml
partilham agora o fallback em seeds/gtk/dank-colors.css. A fonte GTK3 mudou sem
alterar bytes; o novo target GTK4 satisfaz o import do gtk.css já versionado antes
do arranque do generator. Ambos são create-only/capture=false; o import continua
input MANAGED e foi preservado na geração ensaiada. O catálogo relaciona o import
com a paleta e ambos os outputs com o generator, sem adotar o restante namespace.

O cenário colors exige oito outputs em dark/light, com seis carregamentos GTK
imediatos: seed/GTK3-4 e cada modo/GTK3-4. O controlo negativo retira a paleta GTK4
apenas no HOME descartável; o provider nativo tem de reportar erro de importação.
Dependências em falta não contam como sucesso negativo. Não se provam widgets,
cascade, fontes ou aparência da sessão. [Contrato e migração](../../docs/adr/0014-terminal-theme-seeds.md#extensão-às-paletas-gtk-e-ao-import-gtk4).

Os quatro cenários isolados foram adaptados à API instalada: o editor de atalhos
usa a ação Lua apresentada pela CLI; regras aceitam os dois cabeçalhos exatos
DankMaterialShell/Dux Shell, preservando o atual e o bloco automático. Outra marca,
conteúdo não marcado ou corpo desconhecido continuam recusados. O fixture Qt
executa as funções/auxiliares selecionados da fonte pública atual e importa
BlurStrength.js real; Theme, capabilities, IO e reload são dependências sintéticas. Erros do fixture
produzem diagnóstico e saída em vez de esperar pelo timeout. As quatro combinações
xray têm novamente prova de captura/reconstrução/regeneração em Qt offscreen.

O ensaio colors confirma escrita de colors.lua e dos sete temas, preserva
os resultados na reaplicação e protege rollback. O cursor conserva a limitação
anterior. Kitty usa um stub exit-only no PATH do sandbox para satisfazer a deteção
do consumidor; não foi instalado ou validado um cliente Kitty real. Não se provam
renderização, reload, ativação de KITTY_HYPRLAND_THEME ou arranque da sessão.

A [revisão de 22-10](../../docs/adr/0014-terminal-theme-seeds.md#kitty-opcional-e-input-manual--22-10-2026)
define Kitty como alternativa opcional: o fallback não depende do tema ou de um
export de sessão. Não há instalação/ativação automática declarada. A consulta
nativa não encontrou RPM/entrada nos locais globais suportados; isso não prova
outros caminhos ou ambientes. Só o comentário do input foi corrigido, sem mudar
diretivas, seeds, gerador, UWSM ou a sessão. Parser/renderização futuros requerem
uma adoção explícita; o stub continua a provar apenas o percurso de geração.

Uma revisão seguinte confirmou o namespace XDG dms nas fontes públicas e aliases
legados na estação. O [ADR 0015](../../docs/adr/0015-dux-namespace-migration.md)
prepara as fontes e os 24 destinos canónicos, com schemas/settings convertidos,
metadados de criação e recuperação literal dos targets antigos. .firstlaunch usa
um seed de presença. Os cenários de geração acima não demonstram deployment nativo
nem execução dos plugins; o probe de stores é um ensaio puro separado.

O [contrato de gramática Dux 2](../../docs/adr/0008-dms-layout-inputs.md#gramática-dux-2-e-blur-nativo)
inclui os blocos opcionais de blur/efeitos, tiling e groupbar. O parser valida
só dados tipados conhecidos, preservando a geometria aceite e recusando Lua
arbitrário. Onze fixtures sintéticas geradas pelo código público exercitam os
ramos; capturar inputs nunca importa essa geometria para o fallback desejado.
