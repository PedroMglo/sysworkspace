# Companheiros por integração no fork Coucou

O código pertence ao fork `PedroMglo/coucou`, checkout `~/Projects/coucou`,
branch `fix/linux-desktop-voice`. Esta revisão parte do Coucou Linux 0.5.0,
commit `841a81ce1d75b65882b30139e6b716d0837dce30`. O fork `0.5.1-mochi.1-1` foi instalado em 18/10;
o RPM oficial está preservado como possibilidade de recuperação. A execução
validada usou `/usr/bin/coucou`, sem Vite. O código validado ficou no commit assinado
`eeb784408ae39a62040b7ac4f0409234dc7867ca`. Não houve merge.

Atualização de coordenação, 18/10 02:44: a sessão de conversação instalou entretanto
`0.5.1-mochi.2-1`, fonte `6275e26e64df6a094dbffa50bf8bdf7cb8b9cbea`, integrando
este trabalho com a voz individual. A integração global dessa continuação é
gerida no worktree `~/sysworkspace-coucou-voice`, branch
`sistema/coucou-super-voz`. Os testes e as medições abaixo pertencem à revisão
`mochi.1`; não certificam a conversa contínua da versão posterior. Esta sessão
não alterou nem reiniciou a instalação nova. A receita aqui fixada preserva o
artefacto desta revisão; deve ser reconciliada com a receita posterior antes de
restaurar a aplicação. Não aplicar uma receita antiga sobre a nova por omissão.
Esta nota é histórica; a atualização mochi.4 e a receita atual estão registadas
na secção final de presença e descanso.

Código, dependências, lockfiles, contentores e artefactos pertencem ao projeto
Coucou. Este repositório guarda a integração com a estação e as preferências
selecionadas. Credenciais, hooks autenticados, transcrições, áudio e capturas
permanecem locais. O relay oficial dos hooks é preservado sem alterações.

## Barra e interação

O layout original do DMS mantém-se. O plugin `MochiSpace` publica apenas a
geometria das áreas ocupadas em `$XDG_RUNTIME_DIR/coucou-bar-space.json`.
Inclui as ilhas/segmentos efetivos da barra e atualiza por eventos, sem exportar
nomes de aplicações, títulos ou conteúdos. O fork recebe mudanças através do
monitor de ficheiros GIO e calcula os intervalos livres, com dez píxeis de margem.

Com `companionBarMode: true`, os pets cabem na altura da barra e ficam nas
partes transparentes. Nunca atravessam os controlos opacos para passear.
Geometria ausente ou inválida oculta os pets; o ícone de tray continua acessível.
`companionTopClearance` só se aplica ao modo alternativo abaixo da barra.

Cada integração tem um pet com identidade e cor próprias. Clique abre o seu
cartão junto dele; o pet fica parado durante a interação. Pedidos de permissão,
perguntas, erros e resultados abrem o cartão completo original junto do pet
responsável, com os detalhes e as ações disponíveis para esse agente. Não se
substitui uma permissão por um aviso genérico com «Review». A decisão continua
a ser explícita. Eventos que chegam antes do respetivo pet aguardam a atualização
da geometria; nunca usam outro pet como substituto.
Clicar num pet nunca aprova um pedido nem abre automaticamente outra aplicação.

O botão «Close» e um segundo clique no mesmo pet recolhem o cartão. Recolher
uma permissão não a aceita nem a recusa: o pet mantém o aviso e permite voltar
a abrir o pedido enquanto este estiver válido. O fecho automático normal fica
configurado para três segundos depois de sair com o ponteiro; permissões não
expiram por este temporizador. A troca de cartão reinicia corretamente essa
contagem.

Sem atividade conhecida, sessão de agente ou leitor aberto, o pet fica oculto.
Uma aplicação/sessão aberta mas quieta entra em descanso após um minuto, no
início da primeira zona livre à esquerda. Ter hooks, uma conta ou um servidor
configurado não conta, por si só, como utilização. O estado observado chega
pelos mecanismos existentes, sem acrescentar varrimentos de processos.
Os pets adormecidos são estáticos; se todos dormirem, o temporizador de animação
para. Eventos e interação reativam apenas o trabalho necessário.

Os pets ativos passeiam, olham, param e trocam cumprimentos quando se encontram.
Aprovações e erros têm prioridade. Hover e cartões abertos imobilizam o alvo.
Movimento reduzido e pausa continuam disponíveis. Só corpos e controlos
explicitamente abertos recebem cliques; a restante superfície deixa passar
input e não pede foco de teclado.

## Voz e Spotify

O pet Ollama abre o chat e disponibiliza conversa/ditado no menu de contexto.
O indicador de áudio lateral é substituído por um balão junto desse pet no modo
companheiros. Os atalhos mantêm-se: Ctrl+Alt+V para ditado, Ctrl+Alt+C para
conversa, Ctrl+Alt+Enter para terminar e Ctrl+Alt+Esc para cancelar.
O microfone fecha antes de transcrever/gerar a resposta. A escuta contínua está
desativada para preservar o estéreo Bluetooth entre utilizações.

O modelo de transcrição deixa de ser pré-carregado ao ativar o atalho e tem
expiração por inatividade. O primeiro uso após libertação poderá demorar mais.
Animações e estacionamento nunca chamam um modelo de linguagem.

O encaminhamento de interface é por identidade: Codex abre Codex, Antigravity
abre Antigravity e Ollama abre Ollama. O seletor de modelos fecha ao mudar de
pet, invalida respostas tardias e conserva rascunhos separados. O menu de voz
local pertence apenas ao Ollama; não existe fallback de Codex para Ollama.
O desenvolvimento do método de conversação individual foi feito noutra sessão,
no worktree `~/Projects/coucou-codex`. Esta etapa não altera esse worktree;
integra a base de chat do commit `a6479f01f5712d618f5f4682abec99495267eaf0`
e corrige apresentação/encaminhamento no checkout principal. Conversação de voz
individual com os outros agentes não foi validada nesta revisão; ver a nota
de coordenação inicial sobre a instalação posterior.

O cartão Spotify controla reprodução, pausa, faixa, posição e volume via MPRIS.
O estado de reprodução é confirmado pelo leitor, não inferido de um clique.
A ação Play pode arrancar o cliente numa área oculta `special:spotify` através
de `.local/bin/coucou-spotify-background`. O helper verifica que ainda não há uma janela Spotify e aplica uma regra de
classe temporária, desativada automaticamente após 15 segundos. A associação
apenas ao PID do launcher não funciona através do Flatpak. Não desloca nem
levanta janelas Spotify existentes.
Abrir a aplicação é uma ação separada e explícita. É necessário que o cliente
autenticado tenha uma faixa/fila disponível; MPRIS não cria uma conta ou uma fila.

A pesquisa do cartão encontra até cinco resultados entre as últimas cinquenta
faixas observadas nesta execução, ou aceita um link Spotify de faixa, álbum,
playlist ou episódio. «Search catalog in Spotify ↗» é uma ação externa explícita;
não representa pesquisa autenticada do catálogo dentro do pet. As notificações
de música usam o pet Spotify. O aviso de reprodução parada exige sessenta segundos
sem avanço da posição observada. A redução opcional de volume só reconhece IDs
`spotify:ad:`; restaura o valor anterior apenas se o utilizador não o tiver
alterado entretanto. Não se inferem anúncios a partir do título da faixa.

## Aplicação seletiva e recuperação

Preferências revistas em `domains/desktop/home/.config/coucou/settings.json` e seleção
`json_keys` em `manifests/files.json`: `companionMode`, `companionMotion`,
`companionBarMode`, `companionTopClearance`, `autoCloseInterval`,
`spotifyQuietAds`, idioma e provider/modelo locais.
O plugin DMS, a ativação em `plugin_settings.json` e o launcher Spotify também
estão declarados. Usar `scripts/manage.py plan/apply --only ALVO`, com os backups
habituais. Recarregar apenas `mochiSpace` após atualizar a sua fonte.

Backup de 18/10 01:12: `repo-20261018-011250-udp60h2z`: launcher Spotify e
correção do agrupamento de eventos do plugin. A instalação do fork não deve
copiar o relay recompilado por `cargo test`; deve preservar o hash oficial já
confiado pelo utilizador. Não desativar hooks nem assinatura para concluir Git.

## Evidência e limites

Os testes do modelo simulam dez minutos de movimento, redimensionamento das
zonas livres, colisões, estacionamento, despertar individual e prioridade dos
alertas. Os testes de encaminhamento preservam a identidade e não autorizam
permissões. A sessão nativa já mostrou seis pets dentro da barra e a abertura
do cartão Spotify sem mudar o foco do terminal.

A revisão de repouso em 18/10 identificou redesenho dos pets adormecidos e
animação das definições apesar da janela nativa oculta. As primeiras amostras
de desenvolvimento foram 46,17% e 33,58% de um núcleo, por 20 segundos, com RSS
somado de 2478,94 e 2511,34 MiB. A soma RSS inclui páginas partilhadas e o
modelo de transcrição carregado; não representa memória exclusiva. A redução
parcial ainda não é a medição final do fork otimizado.

Em 18/10 01:24, o fluxo pet → Play iniciou efetivamente reprodução (`Playing`)
no workspace especial inativo `special:spotify`, preservando o foco. O clique
no pet, sozinho, não criou nenhuma janela Spotify. O teste inicial identificou
e corrigiu a associação da regra ao PID intermediário do Flatpak. Backup do
helper corrigido: `repo-20261018-012302-s55h_auw`.

O hover sobre pets adormecidos tinha um ciclo incorreto: acordar mudava a sua
posição e perdia o hover, levando-os de volta ao estacionamento. Agora acordam
no próprio lugar. Os testes verificam alternâncias de hover e abertura do
cartão sem deslocar o alvo, e os corpos têm áreas de clique individuais.

Faltam medições controladas de memória após uso/libertação do ASR, ensaios de
escalas/monitores/fullscreen e observação de anúncios reais. A conversação
individual de voz dos outros agentes fica a cargo da sessão separada. Os testes
de browser ou geometria não substituem estes ensaios reais.


Em 18/10 02:08–02:16, capturas da aplicação nativa confirmaram cartões próprios
para Codex, Copilot, Antigravity, Ollama e Spotify, o cartão original de permissão
Codex com detalhe e botões Deny/Allow, e o fecho por × e segundo clique. O teste
de permissão usou um evento sintético «MOCHI UI TEST», sem operação executável.
O hover manteve o alvo estável em oito amostras ao longo de dois segundos.
A correção mantém o controlador WebKit mapeado numa faixa transparente sem
input: ocultar a janela GTK suspendia eventos e fazia os cliques falharem.
O seletor de modelos tardio que permanecia de Codex ao trocar para Ollama foi
reproduzido e corrigido. A altura do Spotify passou a incluir os controlos novos.

Validação da revisão: TypeScript e 439 testes JavaScript; 497 testes Rust
passaram, com oito testes já ignorados. No anfitrião, 433 testes passaram em
6,678 s, além da validação estrutural de 272 ficheiros e Ruff nos Python alterados.
Backup da preferência de fecho: `repo-20261018-021439-y6c6xgu4`.

## Pacote local do fork

`domains/desktop/recipes/coucou-fork.json` identifica fonte, receita do projeto, versão e SHA-256
do RPM revisto. O código e o artefacto continuam no projeto Coucou. Construir a
imagem definida em `linux/Containerfile.fedora` desse checkout e executar
`linux/build-fedora-rpm.sh` no contentor, com dois jobs Cargo. A receita exige
em `.build/upstream/coucou-hook` o relay extraído do RPM oficial cujo hash está
fixado; não substitui o relay por um resultado de `cargo test`.

Instalar o RPM local com DNF após verificar o SHA-256. A transação substitui
`coucou`, `/usr/bin/coucou`, o relay e os ícones/launcher do pacote; não contém
scripts de instalação. Reiniciar apenas Coucou, manter os restantes serviços e
aplicar seletivamente `.config/autostart/Coucou.desktop` pelo gestor HOME.
O alvo de arranque é `/usr/bin/coucou --autostart`, sem depender de Vite ou de um
binário de desenvolvimento. A instalação requer autenticação local de administrador.

O asset oficial 0.5.0 continua como bootstrap/rollback manual na receita. O gestor
preserva `coucou` e recusa aplicar `apps-extra` quando falta esse pré-requisito,
antes de executar downloads ou instalações. Com `--locked`, exige a versão capturada.
É necessário restaurar manualmente o fork identificado na receita antes de continuar.
Ainda não existe um asset público do fork consumível automaticamente pelo gestor
de pacotes. Não apresentar esta etapa manual como instalação automática do fork.


## Medição do pacote instalado e estado do sistema

Amostras de vinte segundos com o mesmo coletor `/proc`, incluindo o processo
Coucou e descendentes, sem solicitar geração de modelo:

| Execução | CPU (% de um núcleo) | PSS somada (MiB) | RSS somada (MiB) |
| --- | ---: | ---: | ---: |
| Desenvolvimento, sessão com hooks/cartões | 39,90 | 692,02 | 1628,07 |
| RPM otimizado, cartões recolhidos e pets ativos | 5,29 | 598,62 | 1458,65 |

Estas amostras não são uma comparação causal controlada: houve reinício,
atividade real de hooks e diferença no estado dos cartões. Não se atribui uma
percentagem de melhoria ao código a partir destes valores. RSS soma páginas
partilhadas; PSS é a medida de memória proporcional. WebViews continuam a ter
um custo de memória significativo e a medição não inclui um Ollama independente,
energia ou VRAM. Os números sanitizados estão no relatório JSON de 18/10.

A instalação substituiu um único pacote e conservou o hash do relay confiado.
O autostart ficou em `/usr/bin/coucou --autostart`, com backup
`repo-20261018-022648-xurx0e7p`. Vite e a instância debug foram parados.
O fecho/reabertura/segundo clique foram repetidos no RPM instalado.

DNF avisou que invalidou uma transação offline anteriormente descarregada.
O estado remanescente é de 04/10: entre 88 alvos Install/Upgrade, 63 já estão
na versão prevista, 23 já têm versão superior e dois (Nautilus/extension) já
não estão instalados. Incluía kernel 7.2.8, entretanto substituído por versões
mais recentes. Não se reagendou esta transação obsoleta nem se atualizaram outros
pacotes; os ficheiros/cache foram preservados para revisão no gestor de updates.

## Presença e descanso — atualização mochi.4

O fork passa a distinguir ausência de descanso. Sem uma aplicação/sessão
conhecida, trabalho ou pedido pendente, o pet fica oculto. Ao terminar essa
atividade, encolhe e desvanece durante 350 ms, libertando logo a área de clique.
Uma chamada, cartão ou evento explícito pode trazê-lo de volta. Se não surgir
atividade real, recolhe-se depois de fechar a interação e expirar a margem de
oito segundos. Movimento reduzido dispensa a transição.

Uma sessão CLI aberta ou o leitor Spotify em execução justificam presença.
Após 60 segundos sem interação/evento significativo, o pet descansa à esquerda.
Trabalho em curso, permissões e perguntas mantêm-no acordado. Uma faixa nova
ou um novo passo de ferramenta acordam apenas o dono; consultas repetidas e
atualizações de posição não prolongam a animação. Terminar um turno conserva
uma sessão ainda aberta; SessionEnd elimina a presença mesmo de um pet declarado.
A deteção usa os hooks e o estado real MPRIS existentes, sem novo polling de
processos. Não demonstra a vida de um CLI que deixe de emitir os seus hooks.

Responder a uma permissão do Codex conserva o cartão Codex. O comportamento
antigo restaurava o pet anterior, podendo mostrar Gravity após Allow/Deny.
A escolha manual de outro pet continua a ser respeitada; o modo original de
ilha única mantém a sua política anterior de foco.

Preparação: 457 testes JavaScript e TypeScript passaram, incluindo ausência,
animação reversível, descanso, chamada manual e conclusão de permissões.
Num cenário equivalente de dez minutos, seis sessões abertas e quietas passaram
de 600 para 60 segundos de pedidos de frames recorrentes; seis integrações só
configuradas passaram de seis pets visíveis para zero. É uma simulação do modelo,
não uma medição de CPU nem de frames efetivamente apresentados pelo compositor.
O RPM mochi.4 foi instalado e o relay confiado manteve o mesmo hash. Só a app
Coucou foi reiniciada, com microfone inativo; a sessão Hyprland foi preservada.
Na observação inicial ficaram visíveis Codex e Spotify, em vez dos seis pets
configurados. Um agente sintético apareceu ao receber SessionStart, estava
em descanso e estável após 90,7 segundos e desapareceu após SessionEnd.
Capturas locais confirmaram também o encolhimento durante a saída; não entram
no Git. Os dados sanitizados ficam em
`docs/reviews/2026-10-18-pets-presence-metrics.json`.

O utilizador confirmou depois a aprovação real: o cartão mantém-se no Codex.
O ensaio sintético isolado não concluiu a localização do marcador acessível;
nenhum botão de decisão foi acionado por esse ensaio. Os pedidos concorrentes
continuam a ser devolvidos ao terminal, sem substituir um pedido pendente.

Commits assinados do fork: `ae3a720` (foco após permissões) e `c2211d3`
(presença/descanso, com versão mochi.4). A base `7379283` preserva a correção
de reprodução de voz da outra sessão. Fonte, receita, hash do RPM e rollback
mochi.3 estão em `domains/desktop/recipes/coucou-fork.json`; não se reaplicaram os binds nem as
preferências de voz geridas pela sessão separada.

Na amostra posterior de vinte segundos: 6,04% de um núcleo e 743,01 MiB PSS;
antes: 18,37% e 798,40 MiB. A versão, o reinício e a atividade real de hooks/
cartões diferiram. Não se atribui uma percentagem de ganho ao código. As WebViews
continuam a ter custo significativo; esta alteração elimina renderização
recorrente de pets em descanso/ausentes, sem prometer memória nula da aplicação.
Nenhuma destas amostras abriu o microfone ou solicitou geração de modelo.
