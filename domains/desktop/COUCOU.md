## Coucou .63 selecionado para o próximo arranque da aplicação · 21/11/2026

O instalador pessoal verificou o RPM da receita, os 13 ficheiros permitidos e o relay.
Publicou o prefixo `.local/opt/coucou/0.5.1-mochi.63`, que voltou a passar a
verificação integral. O gestor HOME alterou apenas `.local/bin/coucou`.
O PID e o instante de criação do dono D-Bus pessoal coincidiam antes e depois.
A instância .62 continua a servir esta sessão. O primeiro arranque normal
após a sua saída seleciona a .63.

Em Sway com renderização por software e perfil sintético, o Hub visível em repouso
passou de 3,591 para 1,028 CPU-s/s, medianas de três janelas por versão
(intervalos 3,529–3,601 e 1,002–1,048). A janela oculta mediu 0,281 e
0,269 CPU-s/s. O consumo da sessão pessoal e a autonomia na .63 continuam por medir.
Num ensaio separado com o mesmo launcher e os dois RPM, a chamada à .63
terminou com código zero. A .62 reabriu o Hub, manteve o dono D-Bus, a WebView
da ilha e o conteúdo de quatro ficheiros sintéticos. O primeiro ensaio tinha
expirado antes da segunda chamada à espera de um indicador de pet ocupado.

As três alterações de produto abrangem o desenho do Hub, as miniaturas e a
leitura do título do Notion. As implementações de persistência e os esquemas
coincidem nas fontes das duas versões. Quatro restauros em perfis gerados
confirmaram que ambas leem os arquivos de ambas. O backup nativo da atualização
.44→.62 foi verificado pelos leitores então instalados e cobre os dados daquele
momento. Nesta seleção, o gestor guardou a versão anterior do launcher na sua
transação. Um novo backup autenticado exige fecho normal da aplicação e só
é necessário para conservar um ponto atual de recuperação dos dados. A seleção
do executável dispensa abrir ou migrar o perfil pessoal.

Para preparar de novo o prefixo e rever a seleção, executar na raiz do sysworkspace
com `RPM` a apontar para o ficheiro fixado em `recipes/coucou-fork.json` deste domínio.

```sh
./sysworkspace prepare coucou --rpm "$RPM" --write
python3 scripts/manage.py plan --target .local/bin/coucou
python3 scripts/manage.py apply --target .local/bin/coucou
```

Para voltar à .62, usar o caminho de backup emitido pelo gestor HOME na
transação que atualizou o launcher. Confirmar o único alvo no preflight.
O rollback repõe a seleção para o próximo arranque da aplicação. Ambos os
prefixos ficam disponíveis. Um restauro de dados requer decisão própria.

```sh
python3 scripts/manage.py rollback --dry-run --backup "$BACKUP"
python3 scripts/manage.py rollback --backup "$BACKUP"
```

## Entrega Coucou 62 verificada — 21/11/2026

O RPM privado da versão 0.5.1-mochi.62 passou o foco X11 e Hyprland,
o percurso do diff ao editor, o aviso de transporte Cal.com e o ciclo
6/7 em perfis gerados. Uma cópia sintética da 44 restaurou onze ficheiros
na 62. O leitor 44 restaurou a mesma cópia num perfil separado.

A atualização autorizada encerrou normalmente a .44 e fez uma cópia
Coucou específica, verificada nos leitores .44 e .62. O instalador
restrito publicou a .62, conservou o prefixo .44 e o gestor HOME
alterou só o launcher. A .62 assumiu o nome D-Bus com o executável
exato e abriu a página Pets pelo controlo nativo. Os 21 ficheiros de
dados e preferências acompanhados conservaram o conteúdo e o modo.
Os recibos da aplicação permanecem no projeto em `installed-delivery`.
A aceitação física e os restantes critérios do projeto continuam abertos.

## Composição44/Source35 entregue —13/11/2026

Instalada a compilação normal nova da Source35/1323 inputs, RPM98149dc1… e
executável87400570…, após autorização explícita e registo focado assinado
16d53be. O Quit normal da43 usou o PID/menu atuais revistos; um reinício anterior
foi observado, sem atribuir a sua causa ao agente. Backup Coucou específico
verificado pelos leitores43 e35, sem restaurar/renovar autoridade. Prefixo43
preservado; instalador restrito publicou apenas44 e gestor HOME alterou só
`.local/bin/coucou`, com backup transacional. Nenhum serviço/compositor recarregado.

PID1127174/binário/dono D-Bus normais, versão44 e Hub/Pets observados na janela
real.49 ficheiros existentes:48 mantiveram estado, só log mudou; nenhum ausente
ou novo. Settings e pets JSON integralmente iguais, incluindo seleção, modelos,
endpoints, nomes/aliases e permissões; seis caminhos de integração e relay
confiado preservados. Modelo grande comparado por metadados. Fonte/arquivo/RPM
e recibo em `installed-source35-delivery/INSTALLED44-TECHNICAL.json`, sob
`.build/upstream-parity-20261111/` do projeto Coucou. Capturas e backup são privados.

QA35 anterior: voz/roster/resposta/histórico/Stop/reinício e recusa, frase inteira
em áudio virtual com ASR independente, revisão6/7/recuperação/revogação e
preservação CLI/histórica. Seis formatos de código/diff atuais coincidem com as
observações originais; imagem Wayland legível tem falha posterior de Back
qualificada, sem declarar sucesso integral desse ensaio. Quatro arranques
Wayland35/oficial mediram +38,4MiB PSS e um WebKit, CPU menor; superfícies/oclusão
não equivalentes impedem conclusão geral de desempenho. Sem inferência real/paga
ou quota Copilot/GitHub de teste. Aceitação humana, áudio físico/Bluetooth,
contas reais, fluidez instalada e49 critérios integrais continuam abertos.

O commit de preparação incluiu o registo43 que estava pendente; este registo
conclui a entrega44 com hooks e assinatura YubiKey. Índice alheio preservado.
Commits do fork, pushes e merges mantêm-se suspensos. Reverter launcher não
desfaz migrações: antes de usar43 com dados futuros, rever compatibilidade ou
restauro nativo específico. Não houve rollback automático de dados.

# Coucou: integração global e instalação por utilizador

## Atualização43 ativada tecnicamente —09/11/2026

Fonte exata1268 e pacote nativo normal43 preservados no Coucou, sem commits/push do projeto. Inclui Guardian com consulta manual de saúde e objetivos finitos de CPU/memória/uptime pela framework comum; não conclui segurança, baselines, remediação ou proatividade.26 entradas do catálogo incluem opções, observadores e integrações, não26 pets ativos/operacionais. A seleção do utilizador é preservada, sem ativação ou grants novos.

O pacote passou migração25/26 sem reescrever preferências na leitura, dois objetivos Guardian/Ollama sem modelos, revisões/recibos assinados, revogação independente, reinício e recusa do leitor42. Backup/restauro63/48 colocou autoridade histórica em quarentena e ativou perfil futuro sem grants. Provas privadas: release43-native/app4/RESULT.json e maintenance/RESULT.json. Não são aceitação humana ou ensaio de áudio físico. Atualização local autorizada aplicada após Quit normal da42 e backup Coucou verificado. O gestor HOME alterou apenas o launcher; PID1968272, executável/hash/dono D-Bus43 confirmados.48/49 ficheiros mantiveram bytes, apenas log mudou, nenhum desapareceu. Seleção dos5 pets, providers/modelos/endpoints/autostart e ficheiro settings.json preservados. Interface instalada43/Pets e opção Guardian ainda desligada observadas por captura/acessibilidade; prova automatizada, não aceitação humana. Provas privadas INSTALLED43-TECHNICAL.json e INSTALLED43-VISUAL.json. Registo Git assinado pendente do dispositivo local indisponível, sem nova tentativa, alteração de autenticação ou bypass de hooks/assinatura. Instalação42 e prefixos/receitas anteriores preservados.


## Atualização42 ativada tecnicamente — 09/11/2026

Pacote nativo42, fontes exatas1261 e arquivo explícito preservados no projeto. O instalador restrito verificou os13 ficheiros, relay e recursos Copilot, ELF e dependências. A aplicação com identidade normal passou duas tarefas de Som pelo runtime comum (Ollama/Spotify), conclusão assinada, recusa de replay, revogação independente e Stop durante IO, num perfil/bus/áudio virtual privados e sem modelos. Um roundtrip dirigido de dados incertos62/48 passou com o pacote42 e leitor41; as provas completas anteriores de formatos mantêm os seus limites. Provas: release42-native/app1/RESULT.json e release42-native/maintenance/RESULT.json. Ativação local autorizada aplicada após Quit normal da38 e backup nativo verificado dos19 ficheiros Coucou. O gestor HOME alterou apenas o launcher com backup transacional; executável42/hash/dono D-Bus foram confirmados. Dos49 ficheiros acompanhados,48 conservaram bytes, só o log mudou e nenhum desapareceu; modelos grandes comparados por metadados. A sessão gráfica bloqueada impede aceitação visual instalada. Prova: release42-native/INSTALLED42-TECHNICAL.json. O registo Git assinado no anfitrião mantém-se pendente; não existe falta de autorização, nem bypass de hooks/assinatura. Não fecha os49 requisitos globais ou áudio físico.


O código, build, dependências e dados do Coucou pertencem ao projeto da aplicação.
Este domínio gere a integração global da conta. A receita
[coucou-fork.json](recipes/coucou-fork.json) identifica o artefacto selecionado;
não constitui uma prova de reconstrução da sua fonte.

## Entrega incremental mochi.38 — 09-11-2026

Candidata local autorizada, com fonte exata1227/arquivo privado no projeto e relay confiado preservado. A37 mantém prefixo e artefactos. Commits/push Coucou continuam suspensos; o HEAD histórico não representa todas as fontes locais.

Contexto recebido selecionado e consentimento próprio alimentam a iteração governada25/58, sem copiar memória bruta nem conceder autoridade aos destinatários59/60. Foram verificados retoma58 após perda real, notas próprias conjuntas, revogação, limite de profundidade e recibos6/7 idempotentes. Corrigidos a autoespera da publicação Prepared após contenção e o controlo manual de respostas a delegações derivadas12/14/16. O runtime afetado passou817 casos/0falhas;12 auxiliares privados ignorados têm âmbito explícito.

O mesmo RPM passou o instalador restrito, ELF, janela com identidade normal, versão38 visível e percurso17→58→16→60 com F2/admissões/revisão próprios. Destinatário respondeu uma vez sem inferência; pai pausou sem conclusão semântica falsa, grants fechados. Reinício do pacote conservou6ficheiros de objetivos/grants. Backup/restauro inativo59/60 e histórico sem autoridade passaram em perfis gerados. Provas delimitadas em `release38-native/VERIFICATION-SCOPE.json` e `NATIVE-QA-VERIFIED.json`. Não é aceitação humana/provider real/áudio ou produção integral dos49 critérios.

Ativação concluída após Quit normal da37 e backup nativo Coucou verificado. O gestor HOME alterou apenas `.local/bin/coucou`, com backup transacional; a38 foi observada com executável/hash, dono D-Bus, versão e página Pets no perfil habitual. Dos49ficheiros acompanhados,48 conservaram bytes, só o log mudou e nenhum desapareceu; modelos grandes foram comparados por metadados. Prova: `release38-native/INSTALLED38-VERIFIED.json`. O registo Git assinado do anfitrião mantém-se pendente da disponibilidade do assinador local; fontes e mecanismo são preservados sem contornar hooks/assinatura.

## Entrega incremental mochi.37 — 08-11-2026

Atualização local de desenvolvimento autorizada, com fonte exata1226 e arquivo privado no Coucou, commits/push Coucou suspensos e relay confiado preservado. A36 e os seus artefactos/prefixo permanecem disponíveis; regressar ao executável antigo não converte dados novos nem desfaz efeitos.

Inclui memória própria selecionada na cooperação/iteração governada, dependências/revogação nas entregas e no contexto posterior, e recuperação55 com os limites originais sem repetir inferência. A janela Tauri com protocolos sintéticos comprovou source55/destinatário57 literal, segunda DATA exata e destinatário56 com binding LM Studio, F2 e saldo próprios; os resultados ficam por verificar quando os critérios são livres. Goal55/56/57 e Grant45 são condicionais; o leitor36 recusa formatos desconhecidos sem os destruir, e restauro conserva histórico sem reativar autoridade.

Pacote37 validado pelo instalador restrito/ELF e arranque com identidade normal, versão e gestão Pets em perfil gerado sem chamadas ao modelo. Provas e limites em `release37-native/VERIFICATION-SCOPE.json` e `iterative-selected-memory/CHECKPOINT.json`. Contexto recebido/copiado/transitivo no planeamento, aceitação humana/provider real/áudio e os49 critérios integrais continuam abertos. Ativação concluída após Quit normal da36 e backup nativo verificado. O gestor HOME alterou só `.local/bin/coucou`, com backup transacional. Executável/hash, dono D-Bus, versão e página Pets confirmados no perfil habitual; dos45 ficheiros acompanhados,44 conservaram bytes, só o log mudou e nenhum desapareceu. Modelos grandes comparados por metadados. Prova: `release37-native/INSTALLED37-VERIFIED.json`. Registo Git assinado desta integração36/37 permanece pendente do agente/chave de assinatura local já indisponível; hooks/assinatura não foram contornados.

## Entrega incremental mochi.36 — 08-11-2026

Atualização local de desenvolvimento autorizada, mantendo a35 e os seus artefactos/prefixo. Fonte exata1224 e arquivo privado permanecem no projeto Coucou; commits/push Coucou suspensos, relay confiado preservado. Nenhuma mudança de formato Goal54/Grant44, permissão, serviço/autostart ou operação sensível do sistema.

Inclui a admissão inicial pública do catálogo iterativo explicitamente escolhido, limites/saldo comuns, captura passiva cedida e preparação DATA sem depender de readiness envelhecida. Efeitos continuam a exigir destino/modelo exatos, consentimento próprio e verificação ativa. Inclui ainda fecho comum consistente e aviso de listagem que desaparece após recuperação sem apagar feedback do utilizador. Native run3 da build13 comprovou a delegação e resposta determinística do especialista sem modelo, segunda DATA/inferência e pai pausado/fechado sem sucesso falso; o corpo revisto6389bytes coincidiu com o HTTP. A prova do pacote confirma identidade normal, versão e gestão Pets num perfil gerado, sem modelo real/quota.

As provas reutilizadas e limites estão em `release36-native/VERIFICATION-SCOPE.json`. Não é aceitação humana/áudio, Guardian operacional ou produção integral; as falhas intermitentes históricas continuam registadas. A ativação foi concluída após Quit normal da35 e backup nativo verificado. O gestor HOME aplicou só `.local/bin/coucou`, com backup transacional. Processo36, executável/hash, dono D-Bus, versão e página Pets foram confirmados no perfil habitual. Dos45 ficheiros acompanhados,43 mantiveram bytes; o log mudou e recap acrescentou uma decisão, preservando as1305 anteriores e os restantes campos. Nenhum desapareceu; modelos grandes comparados por metadados. Prova: `release36-native/INSTALLED36-VERIFIED.json`.

## Entrega incremental mochi.35 — 08-11-2026

A receita seleciona o RPM nativo da raiz1224 e o launcher revisto aponta para o novo prefixo. A33 permanece preservada com receita/artefacto e prefixo; código, fontes exatas e dados continuam no projeto Coucou. Mantêm-se commits/push Coucou suspensos, fonte sem commit completo e relay confiado inalterado.

Acrescenta retoma passiva sem exigir disponibilidade do motor, primeira invalidação observável e ronda final correta no Driver comum. O percurso funcional de retoma foi verificado na build10; o novo pacote35 comprovou versão visível, arranque e gestão Pets em perfil gerado/bus privado. As provas e o seu âmbito estão em `release35-native/VERIFICATION-SCOPE.json` no projeto. Não se apresentam fixtures/providers sintéticos como aceitação humana ou produção.

A política pública de iteração permanece fechada e as três falhas intermitentes originais continuam abertas; o diagnóstico posterior passou sem demonstrar a causa. A ativação foi concluída após Quit normal da34 e backup nativo Coucou verificado. O gestor HOME aplicou só `.local/bin/coucou`, com backup transacional. Processo35, executável/hash, dono D-Bus, versão visível e página Pets foram confirmados no perfil habitual. Dos45 ficheiros acompanhados,44 conservaram-se; só `coucou.log` mudou e nenhum desapareceu. Modelos grandes foram comparados por metadados. A prova está em `release35-native/INSTALLED35-VERIFIED.json`. Não houve modelos reais/quota de teste, formatos/grants novos, serviços/autostart ou alterações sensíveis. O registo34 preparado permanece no histórico desta mesma alteração; o commit focado de integração34/35 mantém hooks e assinatura nativos.

## Entrega incremental mochi.34 — 08-11-2026

A receita seleciona o RPM nativo da raiz1224 e o launcher revisto aponta para o novo prefixo. A33 permanece preservada com receita/artefacto e prefixo; código, fontes exatas e dados continuam no projeto Coucou. Mantêm-se commits/push Coucou suspensos, fonte sem commit completo e relay confiado inalterado.

Inclui revisão/retoma do executor mantendo admissão, lease, prazos, consumo, recibos e reservas; o arranque e a aprovação da operação continuam separados. A janela nativa gerada comprovou entrega apenas pendente, reinício e Cancel dos ramos. Backup/restauro Goal54/Grant44, recusa não destrutiva do leitor33 e histórico sem autoridade foram verificados. A política pública de iteração continua fechada; readiness só determinística, Guardian e objetivo integral continuam pendentes.

O pacote passou o instalador restrito, hashes de recursos/relay, ELF e arranque com identidade normal em perfil gerado/bus privado. Não houve modelo real ou quota. A ativação local foi concluída após Quit normal da33 e backup nativo Coucou verificado. O gestor HOME aplicou apenas `.local/bin/coucou` e guardou o backup da transação. Processo34, executável/hash, dono D-Bus, versão visível e página Pets foram observados no perfil habitual. Dos45 ficheiros acompanhados,44 mantiveram-se iguais; apenas `coucou.log` mudou e nenhum desapareceu (os modelos grandes foram comparados por metadados). A prova está em `release34-native/INSTALLED34-VERIFIED.json`, referenciada pela receita. Não houve autostart/serviços novos ou alterações sensíveis do sistema.

É uma atualização de desenvolvimento autorizada. Duas falhas intermitentes de handoff no ensaio runtime alargado e uma falha posterior de continuação finita continuam abertas; os ensaios isolados passaram, sem causa demonstrada. A decisão de entrega está em `LOCAL-DEVELOPMENT-DELIVERY-DECISION.json`: a nova iteração permanece recusada na admissão pública, não existem objetivos no perfil instalado e o código da resposta finita afetado é igual ao33. Esta entrega não fecha a aceitação privada/global nem reclassifica os ensaios falhados como aprovados.

## Fonte e entrega incremental mochi.33 — 08-11-2026

A receita passa a selecionar o RPM mochi.33 construído nativamente da composição local1219. Os inputs e o arquivo de fontes selecionadas estão fixados por hash no projeto Coucou; o HEAD histórico indicado não contém todo esse trabalho. Commits/push Coucou continuam suspensos, `source.commit=null` e não há alegação de assinatura Git da fonte ou rebuild bit a bit. O relay previamente confiado permanece byte a byte igual.

O RPM e o prefixo privado de QA foram verificados pelo instalador restrito existente (13 ficheiros permitidos, relay e recursos Copilot exatos, dependências ELF presentes). A app empacotada assumiu a identidade normal `fr.louisraille.coucou` e mostrou a versão33 e a página dos pets no desktop real, com perfil core gerado e bus privado sem autoativação. Nenhum modelo foi chamado. A vista Flow identificou metadados de modelos instalados; este ensaio não comprova isolamento de todas as preferências legadas Flow, áudio físico, aceitação humana ou conclusão de Guardian/autonomia.

A versão operacional anterior32 está preservada pelo recibo, RPM retido e prefixo. A receita anteriormente registada25 mantém-se como referência histórica separada. A fonte do launcher seleciona33; o helper adota a compatibilidade já ativa com sockets `dms`/`danklinux`, conservando UID/tipo/campos/limites, e o desktop entry conserva o encaminhamento já ativo para o launcher desta conta. Isto não aplica preferências, não ativa autostart/serviços e não altera Wi-Fi ou Sistema. A publicação do prefixo e a ativação HOME são passos separados, com os journals locais próprios.

A ativação foi concluída na mesma data, após Quit normal da32 e backup nativo verificado dos dados Coucou (16 ficheiros). O gestor HOME aplicou apenas o launcher e o desktop entry; o helper já coincidia com a fonte. O processo ativo33, o dono D-Bus `fr.louisraille.coucou.SingleInstance`, a versão visível e o percurso Pets foram confirmados. Dos 45 ficheiros existentes observados antes do arranque, 44 conservaram os bytes e apenas `coucou.log` mudou; nenhum desapareceu. A prova local está em `release33-native/INSTALLED33-VERIFIED.json`, referenciada pela receita. Isto verifica a entrega incremental, sem fechar a aceitação do objetivo integral.

Os registos seguintes descrevem a entrega anterior25 e não substituem a receita atual.

## Fontes e responsáveis

| Recurso | Fonte autoritativa / responsável | Destino e recuperação |
| --- | --- | --- |
| Versão e SHA-256 do artefacto | Receita neste domínio; build no projeto Coucou | RPM fornecido explicitamente pelo operador; preservar o artefacto |
| Ficheiros imutáveis da aplicação | `scripts/coucou_user_install.py`, delegado por `prepare` | `~/.local/opt/coucou/VERSÃO`; publicar versões novas sem substituir as existentes |
| Seleção da versão e helper DMS | `home/.local/bin/coucou` e `home/.local/libexec/coucou-dms-environment`, declarados em files.json | Mesmos caminhos relativos em HOME; plan/apply/rollback do gestor HOME |
| RPM de sistema | Pré-requisito MANUAL, protegido por packages.json | Fallback `0.5.1-mochi.6`; preparar o prefixo não altera esse RPM |
| Preferências selecionadas | Fragmentos declarados em files.json | Gestão parcial; conciliação com a versão atual ainda pendente |
| Código, ambientes, pets, conversas, sessões e credenciais | Projeto/aplicação e gestão privada local | Nunca capturados ou restaurados por este procedimento |

Não criar um segundo instalador Ansible ou outro escritor para estes destinos.
O [ADR 0011](../../docs/adr/0011-manual-application-prefix.md) define a separação.

## Consultar e preparar

```sh
./sysworkspace inspect coucou
./sysworkspace inspect recipe:domains/desktop/recipes/coucou-fork.json --json
./sysworkspace paths home:.local/bin/coucou
# Valida o RPM fixado e o prefixo existente; não escreve nem inicia a aplicação:
./sysworkspace prepare coucou --rpm /CAMINHO/ARTEFACTO.rpm
# Só mostra o comando; não lê o artefacto nem valida o destino:
./sysworkspace prepare coucou --rpm /CAMINHO/ARTEFACTO.rpm --json
```

`--write` publica apenas um prefixo novo, após validar o hash do RPM, o payload
CPIO permitido e o hash do relay. O instalador usa rpm2cpio sobre os mesmos bytes
validados; não executa scriptlets RPM, hooks, launcher, IPC DMS ou serviços.
Requer rpm2cpio e publicação Linux renameat2 com RENAME_NOREPLACE; a ausência
destes mecanismos falha sem substituir uma versão existente. Não descarrega
dependências nem verifica a compatibilidade do runtime ou a assinatura do RPM.

O plano também verifica recibo, bytes e modos dos ficheiros quando a versão já
existe. Rejeita filhos inesperados antes de entrar em subpastas e conserva-os.
Só lê os ficheiros públicos de instalação previstos, sem examinar dados privados.

## Ativação controlada

Editar a receita e a fonte do launcher em conjunto, apontando para um prefixo
preparado. Rever exclusivamente os dois alvos de integração:

```sh
python3 scripts/manage.py plan --target .local/bin/coucou --target .local/libexec/coucou-dms-environment
# Aplicação separada, apenas no âmbito revisto e com a aplicação fechada normalmente:
python3 scripts/manage.py apply --target .local/bin/coucou --target .local/libexec/coucou-dms-environment
```

O gestor HOME guarda o backup e preserva os metadados suportados. O instalador do
prefixo não escreve estes alvos. Alterar o launcher não substitui um processo já
iniciado; iniciar/reiniciar a aplicação é uma operação separada. Não aplicar todo
o grupo de preferências para corrigir apenas a seleção de versão.

O helper consulta opcionalmente o provider DMS `pets-system backendEnvironment`,
com espera limitada, e só aceita um socket local pertencente ao UID esperado.
A aplicação deve autenticar o peer. O provider externo e a sessão gráfica
completa ainda não foram reconstruídos neste ensaio; os testes do helper usam
mocks. A ausência de DMS_SOCKET não impede o launcher de delegar na aplicação.

## Estado verificado e limites

Em 21-10-2026, o launcher instalado coincidiu com a fonte revista de
`0.5.1-mochi.25`. O RPM retido, o recibo e os bytes/modos dos 13 ficheiros do
prefixo coincidiram; uma leitura de /proc/PID/exe identificou um processo dessa
versão. São observações datadas, sem executar a aplicação, hooks ou IPC.
O plano HOME dos dois alvos não propôs alterações. Nenhum foi aplicado nesta etapa.

A receita tem `source.commit=null`: o registo da fonte exata está suspenso por
indicação do utilizador no projeto da aplicação. `prepared_from_commit` é apenas
uma base e não permite reconstruir sozinho mochi.25. O artefacto retido permite
reinstalar esses bytes; não há prova de rebuild exato nem de aceitação gráfica.
As preferências históricas ainda exigem conciliação seletiva com o trabalho da
outra sessão. Não modificar esse projeto/worktree nem adotar o seu estado privado.

## Recuperar e validar

Usar o backup apresentado por manage.py e o procedimento
[HOME em RECOVERY](../../docs/RECOVERY.md). O rollback do launcher recupera os
ficheiros da transação; não remove prefixos nem desfaz migrações de dados da
aplicação. Antes de voltar a uma versão antiga, validar compatibilidade dos dados
e fazer o backup privado através do projeto/procedimento próprio. O fallback RPM
e a versão anterior na receita são referências, sem downgrade automático.

Se a preparação falhar antes da publicação, o destino final fica ausente. Uma
falha posterior à publicação pode deixar o prefixo completo; repetir o plano
verifica-o. Uma interrupção abrupta pode deixar um diretório `.coucou-*` de
staging: inspecionar o caso antes de o remover. Não há prune nem remoção automática
de versões. O recibo comprova conteúdo e modos; não prova dependências ELF,
políticas SELinux, autenticação ou comportamento da aplicação.

Os testes usam payloads literais nunca executados, diretórios temporários e VM
descartável: plano, idempotência, publicação sem substituição, falhas, conflitos,
validação de payload e ativação/rollback HOME. Ver
[ensaio Fedora](../../automation/testing/VM.md). Os guias
[histórico geral](../../docs/COUCOU.md) e [voz](../../docs/COUCOU-VOICE-SESSION.md)
conservam os procedimentos anteriores, com os respetivos limites.
