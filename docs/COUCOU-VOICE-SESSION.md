# Pets companheiros na sessão Fedora

O fork usa as contas CLI nativas, conversa por voz e escrita e ferramentas do
computador. A revisão ativa, o SHA do RPM, a fonte assinada e os backups estão em
`packages/coucou-fork.json`. O guia funcional e o trabalho ainda em falta estão em
`~/Projects/coucou-codex/docs/PETS-ARCHITECTURE.md`.

## Estado atual — 19/10/2026

Este quadro prevalece sobre o histórico abaixo. **Mochi.14 está instalada e
ativa** no prefixo da conta. O serviço `app-Coucou@autostart.service` iniciou-a
novamente após reiniciar o PC, sem reinícios por falha. O RPM de sistema .6 e
o prefixo .12 permanecem para recuperação; a .13 anterior foi rejeitada.

O RPM final contém 13 ficheiros permitidos, incluindo os sete da ponte Copilot.
Relay oficial, dados reais e executável ativo foram verificados. Launcher,
autostart, loader Copilot, helper de sessões e preferências revistas foram
aplicados com backup `repo-20261019-020943-nz03x1gc`. Hooks Gravity atualizados
pelo instalador restrito, backup `hooks.json.bak-20261019-020950`. O loader exige
recarga/reabertura explícita das TUIs Copilot que já estavam abertas.

A migração v3 preserva **18 mensagens, 8 trabalhos e 7 conversas**. Backup privado
em `.local/share/coucou/assistant/pre-mochi14-20261019-020937`; QA completa mantida,
excluindo do payload apenas o par sintético confirmado. Nunca restaurar esse
backup sobre mensagens posteriores do utilizador sem primeiro as preservar.
Modelos, preferências e ditado ativado foram conservados; seis ficheiros de
Parakeet/diarização têm os tamanhos esperados. Novos trabalhos de áudio estão
adiados. O rascunho Ollama de 73 caracteres foi restaurado no compositor correto
após o login, sem enviar. Preservar novamente os campos antes de reiniciar.

A ilha usa **Pets/Sistema**, entrada geral com seis pets animados e gestão
completa de sessões, tarefas, providers/quotas, modelos e perfis. Os cinco
painéis reais passaram novamente após reiniciar o PC em cerca de 0,45–0,49 s
por pedido sequencial. Manter as distinções entre testes e capacidades: executor
geral Ollama e continuidade externa de alguns providers ainda estão em falta,
conforme a arquitetura do projeto. Cada entrega é registada em commits assinados.

Pedido adicional de 19/10: migrar também o bloco do canto superior direito
(rede/Wi-Fi, Bluetooth, som, bateria e restantes controlos) para a página Sistema
da ilha e descontinuar os duplicados. A .14 ainda não faz essa fusão completa.
Manter o bloco funcional até a substituição incluir tray/plugins e todos os
acessos serem aceites; aplicar depois uma migração seletiva com backup, sem
alterar os blocos da esquerda ou as outras preferências do utilizador.

A fusão DMS foi aplicada com backup
`coucou-centre-fusion-20261019-021105`. Apenas a ilha/centro/fundo geridos mudaram;
widgets laterais e restantes preferências foram preservados. O utilizador
clarificou que a barra mantém **blocos e várias ilhas**, transparentes apenas
nos intervalos. A correção atual **MochiSpace 1.5** usa `noBackground: false`
para preservar os blocos nativos e `transparency: 0` só para o canvas.
A variante anterior com ícones soltos não é o aspeto aceite. Backup do alpha anterior em
`coucou-transparency-20261019-131117`; fontes do plugin aplicadas com transações
`repo-20261019-131116-cjtcf7l_`, `repo-20261019-131200-3rvkayh7` e
`repo-20261019-131412-ujj0n0t3` (ver recibos locais para os nomes exatos).
O restauro dos blocos tem backup `coucou-island-blocks-20261019-132745`, com
recibo privado dos dois campos alterados: `noBackground` e `centerWidgets`.
O último passa a conter só um spacer nativo invisível de 612 píxeis, que reserva
432 para o compacto e folga para os indicadores de privacidade depois do título.
O título é truncado automaticamente pelo layout DMS no portátil; num ecrã mais
largo conserva o limite configurado. No ecrã atual, 1440×900 lógicos, o mapa
real confirmou folgas de 51/146 píxeis para a ilha. Nenhum widget lateral ou
ordem mudou. O mapa ignora apenas o spacer exato; ele não é outro centro visível.
Fontes aplicadas com backup `repo-20261019-133127-6tu6bjd3`; captura atual
confirma os blocos e o wallpaper entre eles. Não se alterou o pacote QML
instalado nem foi necessário reiniciar Coucou.

Depois de recarregar o plugin, aguardar `pets-system status` devolver
`bridgeVersion: "1.5.0"` antes de chamar `fusion`: o ACK de reload precede a
criação efetiva do daemon. O migrador reconhece a instalação anterior de três
campos, as variantes sem blocos e a reserva anterior menor; recusa opacidades
personalizadas ou widgets centrais inesperados.
`fusion ID false` repõe os quatro valores originais e conserva alterações
alheias. Não aplicar o template DMS inteiro.

## Histórico e procedimentos

## Ajuste pedido após o teste mochi 11

O utilizador rejeitou o teste de chamada: a escuta sem dono era apresentada no
pet Codex e Gravity não iniciou a conversa esperada. A apresentação usava um
fallback Codex, embora o backend ainda aguardasse um nome. Não ficou registado
um novo trabalho Mochi no ensaio. A causa da transcrição continua por confirmar.

A mochi.12 em preparação cria uma chamada neutra no abrigo e conserva o texto
ouvido após um nome desconhecido. Acrescenta também um popout próprio do abrigo,
pois o utilizador clarificou que sessões/providers/modelos devem estar acessíveis
como widget sem abrir a janela principal Coucou. A página principal conserva-se
como acesso adicional. A entrada IAStatus já está desativada; a aceitação da
fusão exige o teste do popout instalado e a nova validação da fala.

## Fontes e limites

Código, lockfiles, modelos e ambientes de voz são geridos pelo projeto Coucou.
O checkout de trabalho é `~/Projects/coucou-codex`, branch
`feat/mochi-cli-accounts`; o checkout canónico não é alterado. Esta intervenção
usa `~/sysworkspace-coucou-integrated`, preservando o checkout sysworkspace
canónico e o trabalho de outras sessões. Não se copia a configuração privada dos
CLIs, conversas, tokens, áudio ou capturas para Git.

O relay oficial confiado mantém SHA-256
`92bf5488ce4ff290d4573ceca24ad3d3e63520d1c16cd30b22073bffe14b8b67`.
Não substituir pelo relay compilado nos testes. Manter hooks e assinatura YubiKey.
Os commits finais devem fixar a revisão real; um RPM ainda sem commit não deve
ser atribuído ao commit da versão anterior.

## Integração persistente

| Fonte HOME | Função |
| --- | --- |
| `.local/bin/coucou` | Executa o prefixo da conta fixado, sem alterar o RPM de sistema |
| `.config/autostart/Coucou.desktop` | Arranque da versão da conta; o plugin escreve o caminho versionado |
| `.local/share/applications/Coucou.desktop` | Entrada com o nome exato usado pelo instalador |
| `.local/share/applications/fr.louisraille.coucou.desktop` | Alias oculto para evitar duas entradas |
| `.config/systemd/user/app-Coucou@autostart.service.d/20-recover.conf` | Reinício apenas em falha, quatro segundos, limite de tentativas |
| `.config/hypr/conf/coucou-voice.lua` | Super isolada alterna conversa; preserva combinações e ignora gesto com outra tecla/modificador/botão/roda |
| `.config/coucou/settings.json` | Fragmento revisto de preferências; sem segredos |
| `.config/coucou/pets.json` | Nomes, aliases, conta fixa, modo e perfis de modelos |
| `.local/bin/pet-desktop` | Ferramentas de janela exata, Unicode e acessibilidade |

As preferências de voz da estação mantêm Raquel pt-PT por edge-tts, Whisper
Large v3 Turbo e 60 segundos de inatividade. Hotword permanece desligado.
Os ambientes privados existentes são `~/Projects/coucou/.build/edge-voice-env` e
`~/Projects/coucou/.build/whisper-env`; os pesos estão em
`~/Projects/coucou/.build/whisper-large-v3-turbo`. Não promover estas dependências
para pacotes globais nem modificar drivers para esta integração.

Na migração de perfis, `chatModels` usa `@default` para os cinco pets AI e os oito
serviços. Isso só pode ser aplicado com mochi.11, que entende estes marcadores.
Preservar o provider selecionado e as restantes preferências atuais. O ficheiro
`pets.json` e a interface permitem mudar os defaults; o esforço global do CLI
Codex não é alterado. As chaves legadas `voiceModels` ficam para compatibilidade
com rollback; a voz nova segue os perfis.

## Da barra AI para a gestão dos pets

A página Pets na janela Coucou reúne Tarefas, Sessões, Providers e quotas,
Modelos locais e Nomes e perfis. O abrigo e o menu de cada pet abrem essa gestão.
O inventário e as ações continuam a usar o helper revisto `.local/bin/ia-barra`,
sem shell arbitrária e sem ler transcrições. O helper revalida as identidades e
confirma o estado das operações. Retenção e libertação de RAM/GPU não apagam os
ficheiros dos modelos. Modelos de embeddings mantêm finalidade própria.

Depois de validar a página instalada, remover só `iaStatus` de `barConfigs` e
colocar `plugin_settings.iaStatus.enabled` em false. A migração foi aplicada às 17:41 com backup
`repo-20261018-174146-0xymozys`, após confirmação nativa das três vistas.
As fontes do plugin ficam para rollback; não se apaga o helper, caches ou sessões. A página nova atualiza
metadados apenas enquanto aberta e conserva a quota com data/estado desatualizado.
O endpoint Ollama permanece local. Dados de consumo e limites não são estimados
quando o provider não os publica.

A receita HOME gere os dois JSON DMS pelos manifestos existentes. Comparar as
chaves revistas com o estado ativo antes de aplicar; nesta preparação só mudaram
`barConfigs` e `iaStatus`. Não reintroduzir preferências antigas da sessão.
Reiniciar apenas `dms.service` se o reload mantiver o componente anterior, após
rever que não há gravações ou operações do shell em curso.

## Instalação sem root e rollback

O RPM de sistema mochi.6 permanece como recuperação. O instalador
`scripts/coucou_user_install.py` verifica SHA e payload, recusa symlinks, caminhos
fora do âmbito, ficheiros inesperados e diferenças num prefixo existente. Não
executa scripts RPM, serviços ou hooks. Usa um prefixo imutável
`~/.local/opt/coucou/<versão>` com recibo de hashes.

1. Compilar pelo `linux/build-fedora-rpm.sh` no container Fedora do projeto, com
   dois jobs. Esperar pelo fim da embalagem, calcular SHA e rever o manifesto.
2. Rever o instalador com `--rpm CAMINHO`; depois aplicar com `--apply`.
3. Confirmar ausência de tarefas/áudio em curso antes de reiniciar. Fazer backup
   privado dos ficheiros específicos de preferências e journal necessários ao
   downgrade; não exportar recursivamente `.config` ou `.codex`.
4. Rever `manage.py plan` com `--only` para wrapper, autostart, preferências e
   `pets.json`; repetir o conjunto exato com `apply`. Aplicar marcadores novos
   quando a versão antiga está parada e antes de abrir a nova.
5. Reiniciar `app-Coucou@autostart.service`. Confirmar executável em `/proc`,
   versão no log, relay, recibo, preferências e plano HOME sem drift.
6. Executar `coucou --gravity-hook-config plan`, rever o grupo e aplicar apenas
   o fingerprint devolvido com `apply FINGERPRINT`. Há comparação e backup
   obrigatórios. A atualização conserva hooks de outros agentes.
7. Validar UI, modelos, memória, tarefas e voz; só depois retirar o painel AI da
   barra. Registar resultado real e limitações no guia de arquitetura.

O hook Gravity atua só na sessão/backend de um trabalho Mochi vivo. Apenas a
aprovação humana de uma chamada `run_command` corresponde a `auto_approve` dessa
chamada; falha, timeout e recusa não concedem permissão. Sessões externas mantêm
o relay oficial. A operação `legacy-plan`/`legacy-apply` permite recuperar o
grupo anterior pelo escritor estrito. Nunca usar permissões globais para testar.

Rollback: parar apenas a unidade Coucou quando estiver ociosa; restaurar os
alvos HOME do backup revisto e voltar ao prefixo/artefacto anterior do manifesto.
Restaurar as preferências e, se necessário, o journal privado antes de abrir uma
versão que não entenda os novos serviços. Rever novamente o hook Gravity para o
executável anterior. Para repor o painel AI, restaurar as duas preferências DMS;
o helper e as fontes permanecem disponíveis. Não repetir comandos de trabalhos
interrompidos: retomar exige confirmar primeiro o estado real do computador.

## Ferramentas de desktop

`pet-desktop --help` documenta a interface. Começar por status/windows; escolher a
janela exata, observar uma captura antes de ações visuais e confirmar o resultado
depois. As coordenadas são lógicas e relativas à janela. AT-SPI usa PID, caminho
de nó e nome revistos. Sessão bloqueada ou estado de bloqueio desconhecido impede
input gráfico. As ferramentas CLI nativas continuam disponíveis.

A escrita usa o pacote Fedora `wtype-0.4-11.fc44.x86_64`, declarado no grupo de
manutenção. O teste real confirmou texto Unicode exato, uma ativação Return em
medição isolada, substituição AT-SPI, botão e clique numa janela GTK própria.
A janela de ensaio foi fechada e as capturas permanecem privadas.

A instalação de wtype invalidou uma transação offline anterior: apenas Quickshell
`0.3.2-1.git.20261008.4f508be` para `0.3.2-3.git.20261017.2b4501a` fc44.
O plano exato de reposição foi revisto e não inclui outros pacotes. Após autenticação FIDO, a mesma transação de um só pacote foi reposta com o RPM
original em cache, com assinatura e integridade verificadas pelo gestor RPM.
O DNF confirmou o armazenamento para execução offline. Não foi executado nem
solicitado um reinício.

## Evidência e trabalho pendente

O utilizador aceitou o ensaio de voz mochi.10 com Bluetooth. A transcrição passou
a PT/EN na atualização em preparação; os ensaios sintéticos preservaram inglês,
mas frases mistas ainda juntaram/trocaram algumas palavras. Exigem validação com
a fala real. Raquel é um serviço online Read Aloud, sem API paga configurada;
Whisper é local e não guarda gravações por defeito.

Passaram 498 testes JavaScript, 548 Rust da app, 34 do relay e 456 do anfitrião,
com dez testes específicos de plataforma ignorados. TypeScript/Vite e browser
verificam configuração, revisão concorrente, tarefas/decisões separadas, árvores
de sessões, quotas e confirmação de memória com alvo exato. São checkpoints,
não aceitação de todos os pets instalados.

Canários de ficheiro confirmaram leitura por Codex e Gemini via Gravity. Codex
retomou uma conversa própria depois de reiniciar o transporte e Luna low passou
um ensaio curto em 4,8 s. O roundtrip de aprovação humana Gravity, Spotify com app
fechada, biblioteca de várias conversas, legibilidade de modelo e matriz de todos
os pets permanecem registados no guia do projeto. Não declarar execução geral em
qualquer app nem validação global de voz a partir destes testes.

### Aceitação .13 rejeitada e rollback (18/10, 18:48)

A .13 passou os ensaios unitários e de browser, mas o JavaScript principal e a
superfície de pets falharam no WebKit real. Foi reposto o backup HOME
`repo-20261018-184545-h07kpbl7` (wrapper, autostart e pets.json), seguida de
daemon-reload/arranque. O hook Gravity voltou ao binário .12 com fingerprint
revisto; backup `hooks.json.bak-20261018-184912`. O abrigo voltou a aparecer.
O prefixo .13 fica conservado para diagnóstico; não é uma entrega aceite.
A .14 deve passar primeiro pelo ensaio gráfico do próprio binário com recursos
embutidos, antes de outra troca do prefixo instalado.

## Ponte de sessões Copilot preparada, ainda não aplicada

O loader `home/.copilot/extensions/coucou-session-bridge/extension.mjs` aponta
para o runtime incluído no prefixo mochi.14. O instalador aceita exclusivamente
os sete ficheiros revistos da ponte e recusa um pacote incompleto. Não instalar
SDK global: o CLI interativo fornece o seu próprio SDK à extensão.

A funcionalidade requer extensões experimentais nativas do Copilot. Não ativar
autoaprovação nem alterar as permissões do CLI. Sessões existentes não são
recriadas ou limpas para carregar a ponte; a recarga/reabertura é explícita.
Sem ponte ativa, o pet deve mostrar o limite e manter a sessão no terminal.
Aprovações e seleção de modelo continuam na sessão nativa; cancelamento exato e
continuidade automática após fechar o terminal não estão disponíveis.

O loader e o RPM novo só devem ser aplicados depois da aceitação da revisão.
Até lá, o autostart persistente mantém a mochi.12 e a mochi.14 é uma instância
privada de teste. Não confundir fontes preparadas com instalação ativa.

## Escolha do reconhecimento e preferências descarregadas pela UI

A revisão .14 prepara `voiceAsrEngine: auto` no fragmento revisto e no manifesto.
Automático mantém o Whisper já configurado; o painel permite escolher Parakeet
ou Whisper sem apagar os caminhos/modelos. Esta chave ainda não foi aplicada
separadamente ao ficheiro ativo; acompanha a aceitação do artefacto .14.

O utilizador ativou ditado e descarregou Parakeet v3 e diarização na aplicação.
São dados da aplicação, não pacotes globais nem fontes a capturar no repositório.
Preservar essas escolhas e os ficheiros no deploy. A saída continua Raquel; o
modelo de diarização não é uma voz TTS. A instância QA mantém journal privado,
mas usa o runtime de sessão real para PipeWire e as pontes CLI.

Os novos ensaios passam 461 testes do anfitrião e o checker de 283 ficheiros.
A entrada de login permaneceu na .12 depois de reiniciar o novo binário debug;
a proteção contra o registo involuntário do executável de QA ficou verificada.
Backups focados adicionais: `repo-20261018-215242-_nc1x8b7` (autostart) e
`repo-20261018-220637-mx7gccjw` (erro acessível do pet-desktop, 16 testes).
A mochi.14 continua em QA; ainda não há novo RPM ativo nem commit final.

Os três caminhos de runtime de voz preparados no fragmento .14 passam a apontar
para o worktree coucou-codex, onde venvs e pesos já existem. Esta separação evita
depender da pasta de build do outro fork, sem modificar esse fork nem promover
dependências Python a pacotes globais. Aplicar apenas no deploy .14 aceite.


## Consolidação em QA de 19/10

A UX v2.1 foi compilada e iniciada apenas com dados privados de QA. Passam
702 testes nativos e 7 testes do preparador de migração, incluindo recusa de
colisões de trabalhos entre providers e limpeza ligada ao inode/diretório
original em caso de falha. A aceitação nativa voltou a encontrar falhas no
encaminhamento visual durante aprovações e no fluxo de escolha após drop;
a revisão seguinte continua em preparação. Não ativar o prefixo .14 por estes
resultados unitários nem confundir a versão de QA com o login persistente .12.

O helper ia-barra passa a preparar terminais Copilot com `--experimental` para
o host nativo da extensão de sessões. O vetor de argumentos preserva o ID exato
e não acrescenta autoaprovação. As sessões já abertas não são reiniciadas para
carregar a extensão. A fonte está preparada; a aplicação acompanha o deploy
aceite. A função passou o teste específico (51 testes do helper passam).

A futura fusão do relógio/data na ilha tem contrato de preparação no guia do
projeto. O relógio DMS continua disponível à direita até a alternativa estar
implementada e aceite; não desligar esse widget antecipadamente.


## Centro único autorizado em 19/10 — substitui a preparação desativada

O utilizador pediu agora a entrega prioritária da fusão funcional de todo o
bloco de horas/data com a ilha dos pets. A configuração preparada passa a
`petSystemCenter: true`. Música, meteorologia, calendário, notificações e
controlos rápidos mantêm os seus painéis completos nativos do DMS; a ilha
Coucou apresenta as leituras e os acessos num centro único.

A ponte revista MochiSpace 1.1 publica somente título/artista/estado de media,
condição/temperatura/unidade e contagem de notificações, sem corpos, capas,
URLs, coordenadas ou credenciais. O consumidor mantém a meteorologia nativa
por uma referência com lease de 20 segundos. Cinco testes dos helpers QML reais
passam com serviços sintéticos, incluindo unidades, valores ausentes, escopo,
idempotência e restauro que conserva alterações alheias.

O DankIsland força a presença do relógio na home; retirar `centerWidgets`
sozinho não elimina essa segunda ilha. A migração pública usa apenas três
campos do bar alvo: `island: false`, `centerWidgets: []`, `noBackground: true`.
A barra DMS transparente conserva os widgets laterais, definições e serviços;
o centro passa ao Coucou. Os campos antigos da ilha ficam conservados para
restauro. Não editar o pacote QML instalado nem ocultar widgets por introspeção.

Aplicação revista, apenas após o novo centro funcionar na QA:

1. Rever/aplicar somente os dois ficheiros manifestados do plugin MochiSpace
   com `manage.py plan/apply --only`, conservando a transação de backup.
   Recarregar somente `mochiSpace` pelo IPC DMS e verificar `pets-system status`
   sem imprimir metadados pessoais em logs. A barra atual continua ativa.
2. Com o novo binário e UI aceites, guardar um backup privado do ficheiro DMS
   e registar os três campos do bar alvo e o seu ID. A chamada nativa
   `dms ipc call pets-system fusion ID true` aceita exclusivamente o layout
   anterior revisto; conflito recusa sem mutação. `FUSION_REQUESTED` confirma
   apenas a atualização pedida. Verificar também o ficheiro persistido, os
   widgets laterais e as cinco ações reais da ilha antes de aceitar a troca.
3. Restauro seletivo: `dms ipc call pets-system fusion ID false`, que recusa
   alterações concorrentes nos três campos geridos e conserva todos os outros
   campos, incluindo alterações posteriores nos widgets laterais. Conferir a
   persistência. O backup privado completo serve para recuperação manual, sem
   substituir preferências novas indiscriminadamente.

A fonte DMS e o fragmento Coucou estão preparados; a troca do centro antigo
continua pendente de aceitação e aplicação. Voz, som, fala e ditado novos ficam
adiados conforme a última orientação do utilizador; conservar os dados atuais.


A ponte foi aplicada em 19/10 às 01:05, backup
`repo-20261019-010536-24c197_g`, exclusivamente nos dois ficheiros MochiSpace.
O reload individual confirmou media e meteorologia disponíveis e contagem de
notificações com tipo correto. Não foram impressos os valores privados.
O bloco DMS anterior continua ativo; ainda não foi executada a migração dos
três campos nem ativada a opção no runtime Coucou de QA.


Em 19/10 às 01:18, foi ativada apenas a chave `petSystemCenter` no ficheiro
ativo, preservando todas as outras preferências. A escrita usou `atomic_file`
do gestor do repositório com o modo existente; backup privado completo desse
ficheiro e recibo SHA em `coucou-centre-20261019-011803-151650`. A QA V2.4 iniciou
com a opção ativa; autostart .12 foi preservado. A barra DMS anterior mantém-se
até aceitar os cinco painéis e instalar o novo arranque persistente, para que
um reboot nunca deixe o relógio dependente apenas do executável de QA.
