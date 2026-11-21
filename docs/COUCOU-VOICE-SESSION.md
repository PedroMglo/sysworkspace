# Pets companheiros na sessão Fedora

O fork usa as contas CLI nativas, conversa por voz e escrita e ferramentas do
computador. A revisão ativa, o SHA do RPM, a referência exata de fonte e os backups estão em
`packages/coucou-fork.json`. O guia funcional e o trabalho ainda em falta estão em
`~/Projects/coucou-codex/docs/PETS-ARCHITECTURE.md`.

## Estado atual — mochi.30

Está ativa permanentemente a **.30**, RPM `94febbfe61d1…`, processo `4091547`,
prefixo `~/.local/opt/coucou/0.5.1-mochi.30`. As nove verificações passaram:
1541 testes Rust sem falhas/12 ignorados, 1017 JavaScript, 24 ICS, 12 de
datas/fusos, quatro de vocabulário, cargo check, TypeScript e Vite.
As 597 fontes ficaram iguais nos checks e nos 337,03 s de construção.
Copilot (sete ficheiros) e relay iguais à .29; ZIP/worker exatos no executável.

Integra consulta por dia com cálculo de fuso/DST no backend nos percursos comuns,
conservando intervalos exatos. A voz Ollama usa funções nativas quando o modelo
confirma suporte, mantém as cinco ações e os controlos de raciocínio anunciados
pelo modelo. Dois ensaios gratuitos com `qwen3:0.6b` devolveram o evento sintético
do dia completo pedido, sem ações ou dados reais. Microfone/TTS e consultas reais
com CLIs/cloud/helper ainda não têm aceitação deste incremento.

Executável/socket/XDG/DMS/launcher confirmados. Definições, 25 perfis e journal
(26 mensagens/oito conversas) byte iguais. Capturados os quatro rascunhos antes
da troca; leitura nativa após fechar/reabrir confirma Ollama 76 e Codex vazio.
Gravity/Copilot ainda aguardam a leitura nativa: o painel recolheu e houve
movimentos observados do ponteiro. A captura de recuperação Ollama foi observada.
Sem escrita, envio ou aprovação; não confundir preservação visual parcial com
aceitação de todas as conversas. Gravity ativo/GitHub retirado. Sem ações de rádio,
reinício DMS, commits ou novos agentes. PostgreSQL continua sem integração.

Mapa de 597 fontes: `a271c38b299d59ba95b9fd3a97e12436794cd709efccd53e7a227f52e0796f4c`.
Arquivo: `5f5fd880accf16cbefc4a80eeb1a720c6a840c42d123125db08bf4f53549dfe1`.
Referências em `packages/coucou-fork.json` e `.build/sole-owner30/` no projeto;
backup de launcher `repo-20261022-032012-5u4c7stv`. A .29 fica para recuperação.
Fontes persistentes, IMAP/RSS, proatividade e restantes requisitos da arquitetura
mantêm o objetivo completo ativo. Frontend/UX continua sem prioridade.

### Histórico — mochi.29

Está ativa permanentemente a **.29**, RPM `b217bec9cded…`, processo `3794810`,
prefixo `~/.local/opt/coucou/0.5.1-mochi.29`. Passaram 1512 testes Rust
(0 falhas, 11 ignorados), 1017 JavaScript, 24 calendário, quatro vocabulário,
cargo check, TypeScript e Vite; 595 fontes iguais durante os checks e a construção
(289,84 s). O pacote conserva os sete ficheiros Copilot e o relay da .28; ZIP e
worker de calendário correspondem ao executável. A entrada do helper com endpoint
inexistente terminou antes de criar GUI/estado. A .28 fica para recuperação.

A consulta de ICS por intervalo foi integrada nos percursos de chat: até 128
eventos, oito consultas, 24 KiB/resposta e 128 KiB/turno. Usa a revisão e a
autorização do anexo original, pet/CID/turno, sem descoberta de contas ou ações.
Codex usa ferramenta dinâmica; Gravity/Copilot mantêm execução/aprovações nativas
para o helper temporário. Os clientes API/local preservam o modelo e o caminho
Ask continua a exigir aprovação dos comandos. Voz normal Ollama, chamada real
com modelo/helper, fontes persistentes e proatividade ainda estão pendentes.

Executável/socket/XDG/DMS e launcher confirmados; `NeedDaemonReload=no` verificado.
Definições, 25 perfis e journal (26 mensagens/oito conversas) ficaram byte iguais.
As quatro conversas próprias passaram fechar/reabrir. O Ollama tem 76 caracteres:
os 73 originais estão intactos como prefixo, com três acrescentados sem atribuição
comprovada; a divergência da primeira leitura está registada. Não houve reposição,
reescrita ou envio pelo agente. A captura de recuperação foi observada. Gravity
ativo/GitHub retirado, sete widgets mantidos. A nova captura visual de rede ficou
inconclusiva com o painel a recolher; a evidência .28 continua identificada como
histórica. Não houve modelos, quota, ações de rádio/dispositivos ou reinício DMS.

Mapa de 595 fontes: `f687900d5b929d18909f37961e2461a0e0f07a27dafa1cc772aa4df3b3b0b9dc`.
Arquivo: `0a813c05da44c695a33c63d191c628114107467c654c02652cc4f29f8be2cf1a`.
Referências em `packages/coucou-fork.json` e no projeto `.build/sole-owner29/`;
backup de launcher `repo-20261022-010649-9mk27348`. Sem commits por instrução
expressa, mantendo hooks e assinatura. O objetivo integral continua ativo na
sessão única, sem novos agentes. PostgreSQL continua sem integração.

### Histórico — mochi.28

Ficou ativa permanentemente a **.28**, RPM `0da8d8e8da0c…`, processo `3682990`,
no prefixo `~/.local/opt/coucou/0.5.1-mochi.28`. Passaram 1492 testes Rust
(zero falhas, 11 ignorados), 1017 JavaScript, 24 de calendário no pacote isolado,
quatro de vocabulário, cargo check, TypeScript e Vite. As 592 fontes ficaram
inalteradas nas oito verificações e nos 287,50 s de compilação. Os sete ficheiros
Copilot e o relay conservaram os bytes da .27; ZIP e worker de calendário foram
confirmados no executável. A .27 permanece para recuperação; a .26 fica inativa.

A .28 integra a revisão explícita dos contratos Wi-Fi API34/API38 e a recuperação
de endpoints partilhada por rede e Bluetooth. A falta de `DMS_SOCKET` deixa de
impedir criar o serviço. Uma leitura com ligação indisponível pode consultar
uma vez o método nativo fixo; não há enumeração ou adivinhação de PIDs. O processo
é limitado a um de cada vez, saída de 4 KiB e orçamento nominal de um segundo
dentro do prazo original da RPC. O cancelamento termina o grupo próprio e
recolhe o filho; falhas do sistema operativo podem prolongar a limpeza.
Ações conservam o endpoint da leitura selada, sem descoberta ou repetição;
a recuperação exige uma nova leitura e novos scopes. O cache guarda um caminho,
sem representar autoridade, só depois da RPC autenticada e do prazo final.

Executável, peer do socket Coucou, XDG, endpoint nativo DMS e launcher foram
verificados. O autostart conserva o wrapper; `NeedDaemonReload=no` foi observado.
A consulta real de metadados passou e a página própria Sistema → Redes da .28
mostrou uma leitura atual, pesquisa disponível e Wi-Fi de software ativado;
captura observada. A saudação do peer atual confirmou API38, sem pedidos de
escrita. Não houve scan, ativação/desativação ou ações de dispositivos. Não se
reiniciou o DMS real nem se testou um arranque real do PC. A substituição de
endpoint e o isolamento de autorizações passaram em sockets sintéticos.

Definições, os 25 perfis e o journal com 26 mensagens em oito conversas ficaram
byte a byte iguais. Os quatro rascunhos atuais foram guardados antes da troca e
verificados nas conversas próprias, incluindo fechar/reabrir: Codex 0, Gravity 0,
Copilot CLI 0 e Ollama 73 caracteres. O Ollama recuperou automaticamente o texto
na CID original e apresentou o estado de recuperação; captura observada.
A galeria confirmou Codex/Gravity/Copilot/Ollama/Spotify, sem GitHub. Estes
ensaios não completam a aceitação de todos os providers, voz ou aprovações.
Zero envios, inferências, testes de quota ou decisões de aprovação.

O código e este registo ficam **sem novos commits**, por instrução expressa do
utilizador. O mapa de 592 caminhos tem SHA
`b2924fcdf240a1bab7914f2808a6ea0d374880fe623881defd3bc058917b0918`
e o arquivo `7dcd49073359d35efa99a8d38c7169b9deea58cf4bc8973e0e9868e43433e417`,
referenciados em `packages/coucou-fork.json`; não há commit assinado da .28.
Hooks e assinatura não foram desativados. A troca do launcher tem backup
`repo-20261022-001214-aoos7mw5`; os backups privados de dados pertencem ao projeto.

Os sete widgets direitos mantêm-se; `ownUiComplete=false`. Restantes ações
próprias de Sistema, hotplug, sessões, voz e execução ainda exigem trabalho.
O objetivo integral permanece ativo na sessão única
`01a1505c-e9e3-7bd2-87c0-fd9424be0538`. Não criar agentes nem consumir quota
em ensaios GitHub CLI/Copilot. Frontend/UX sem prioridade salvo bloqueadores.

A .28 conserva o contexto ICS .27: export explícito autorizado, até 32 eventos
nos próximos 14 dias, com intervalo e limites declarados. Catálogo de fontes,
consulta de outros intervalos, ingestão real com modelo e proatividade faltam.
A avaliação do AI Local fica em `~/Projects/coucou-codex/docs/AI-LOCAL-REUSE.md`,
branch `feat/mochi-cli-accounts`, sem commit. Não se iniciou essa infraestrutura
nem se alteraram os seus repositórios. PostgreSQL continua sem integração.

### Migração seletiva do pet GitHub

A fábrica desativa temporariamente `integration_github` sem apagar o ID,
preferências, histórico, tarefas ou credenciais. As consultas e novos pedidos do
pet ficam bloqueados; o Copilot CLI e as ferramentas nativas dos outros pets
permanecem. A fonte `home/.config/coucou/settings.json` acompanha a lista ativa revista.
Só o pet GitHub deve ser retirado. Após clarificação expressa em 21/10, o
Gravity foi reposto na lista ativa, na fonte e no HOME, preservando os restantes
campos e o histórico. A galeria confirmou Gravity presente e GitHub ausente. A
migração inicial mantivera indevidamente o estado sem Gravity observado na .23;
não há prova de qual ação gravou essa ausência. A aplicação à sessão foi feita com o Coucou parado,
backup privado, hash do ficheiro original e escrita atómica do JSON derivado do
ficheiro atual. Compararam-se todos os outros campos e os perfis completos.
Não aplicar um restauro amplo de definições para repetir esta operação. Os dados
de conversa/rascunho pertencem à aplicação e não são fontes do anfitrião.

Sistema → Som funciona dentro da ilha. O ensaio silenciou e repôs apenas uma
saída virtual própria, com confirmação pactl/UI, remoção da saída e manutenção
dos dispositivos predefinidos. Não valida todas as operações de áudio. A .18
protege a navegação dos perfis e usa cache nas leituras automáticas de quotas.
A rota Codex abriu o gestor com filtro Codex, Gravity com indisponibilidade
explícita e Copilot com 33 registos na .18; outros filtros e a edição nativa
de perfis permanecem em aceitação. O campo WebKit não expôs EditableText e não
houve gravação. As contagens dos cinco cartões foram aceites anteriormente na
.17; não constituem vínculo de controlo entre processo e sessão.

As permissões temporárias continuam inativas. Os sete widgets direitos estão
presentes: apps em segundo plano, periféricos, clipboard, bateria, notificações
e centro de comandos, além dos restantes indicadores de CPU/componentes. A
captura confirmou os blocos e intervalos transparentes originais. A .20 inclui
leitura e pesquisa Wi-Fi próprias, atualmente em aceitação. Bluetooth, energia,
ligações e os restantes controlos próprios faltam; atalhos nativos
continuam transitórios e `ownUiComplete=false`. Não foram acionadas inferências,
atualizações de contas ou aprovações nos ensaios .18. Backend de rede privado,
restantes lacunas constam da arquitetura; novos commits estão suspensos por pedido do utilizador.

A .19 corrigiu a persistência do resumo semanal e a corrida de privacidade FE46;
estas correções estão preservadas na .20. A troca esperou pelo fim dos pedidos nativos,
sem tarefas próprias nem captação de áudio, e preservou novamente o rascunho.
Os mutadores do recap foram testados apenas com dados sintéticos. As preferências
do recap e todos os turnos/decisões anteriores ficaram iguais; os hooks continuam
a acrescentar atividade normal. Não se fez um teste destrutivo no histórico real.
Na .19 foram observadas as cinco conversas próprias por linha explícita de
biblioteca, com dono/CID correto, e o cartão Spoty sem chat LLM. Zero envios ou
ações de música/som nesse ensaio; o journal ficou byte a byte igual. A passagem
do botão principal Codex para a sessão externa ativa foi identificada como uma
melhoria de rótulo/navegação a fazer, sem confundir com mistura no envio de voz.

A configuração local do Ollama recebeu apenas
`pets.ai_ollama.localExecution = {"mode":"ask"}`, conforme a fonte revista.
Foi feita cópia privada e verificado que os restantes campos se mantiveram
iguais. O procedimento foi: ler o ficheiro limitado e sem symlink, recusar
política explícita existente, copiar a política revista, escrever temporário
com fsync e modo original, confirmar que o original não mudou e substituir
atomicamente; sincronizar a pasta. O backup permanece privado no projeto.
Não alterar modelos ou outras preferências nesta migração. Cada comando
continua a exigir aprovação humana. A consulta local de metadados confirmou
ferramentas em Qwen3 8B e ausência em Gemma3 4B; nenhum modelo foi executado.
A escolha atual foi preservada e o percurso completo de execução permanece
em aceitação. O procedimento não certifica CAS contra escritores externos.
Este estado prevalece sobre o histórico abaixo.

### Política atual de Sistema e migração

A ponte MochiSpace **2.1.2 está aplicada e recarregada**, com versão confirmada
por readiness. `fusionIntentV1` mantém `center=true` e **`system=false`**. Os
ícones das apps, periféricos, clipboard, bateria, notificações e restantes
indicadores de CPU/componentes ficam na barra. Só a entrada antiga do centro de
comandos/Wi-Fi pode sair depois de a ilha oferecer as funções completas na sua
própria interface, com backend de ações tipadas. Abrir popouts nativos constitui
um atalho transitório e não prova essa capacidade.

O ensaio de oito rotas antes/depois da remoção dos sete widgets foi revertido
imediatamente após a clarificação. A reposição mudou só rightWidgets, usando o
backup `coucou-system-right-20261020-125442`; o registo e as capturas são privados.
A rotina corrigida conserva os seis indicadores mesmo num futuro corte aceite,
recusa listas personalizadas e exige `ownUiComplete=true` do produtor. Esse
sinal está ausente na implementação atual; readiness confirma **false**, e a
retirada fica bloqueada. O rollback da antiga lista vazia continua suportado.
Passaram 29 testes das funções QML, incluindo preservação dos ícones e a recusa
de atalhos como prova. A app .16, conversas e rascunho foram preservados.

A correção foi aplicada apenas a MochiSpace.qml/plugin.json e recarregou apenas
o plugin, sem reiniciar a sessão. Backups: `repo-20261020-130617-pxrb5yu2` e
`repo-20261020-130709-01y5vq__`. Não aplicar monitores ou o helper ia-barra antigos
sobre alterações de outras sessões. Não reativar o corte total anterior.

### Histórico de validação

No início destes ensaios, **Mochi.14 estava instalada e
temporariamente parada para QA isolada da .15** no prefixo da conta. O serviço `app-Coucou@autostart.service` iniciou-a
novamente após reiniciar o PC, sem reinícios por falha. O RPM de sistema .6 e
o prefixo .12 permanecem para recuperação; a .13 anterior foi rejeitada.

O **candidato 20 da .15 corre em QA isolada** (`coucou-qa15d-screen-primary.service`), no
ultrawide DP-5 de 3440×1440. Executável, diretórios privados e dono real do socket
foram confirmados. Passaram a apresentação nativa de pedidos Codex/Copilot no
lote 11 e, no 12, um rascunho Betterbird com três campos e PDF correto, sem envio,
e uma tarefa Ollama interrompida com pedido original legível no cartão e no
flutuante. A reabertura e o reinício no executável 16 preservaram esse estado. O utilizador confirmou o Open manual anterior ao ensaio de
email. Os campos originais foram guardados antes dos dados sintéticos autorizados.

A fonte 13 incluiu geometria concorrente e histórico público v4. A fonte 14
mudou o chat para uma janela flutuante normal no Hyprland, com a mesma interface,
para corrigir a camada que retinha o teclado. No executável real passaram três
sequências com escrita fresca no Brave e três no compositor do terminal Codex,
sem Enter ou pedidos ao modelo e com rascunhos preservados. Não se alterou a
política global de foco. O candidato 15 compilou mas não arrancou: acrescenta
as dimensões explícitas e recolhe a central ao abrir o chat.

A **fonte 16 integrada passou os ensaios de foco; a fonte 20 está ativa em QA**. Junta esses ajustes à central passiva
no hover/fundo e ao fecho imediato dos cartões manuais ao sair do conjunto
pet/cartão, preservando decisões, perguntas e ingestões pendentes. Passaram
888 testes Rust (10 ignorados), 719 JS, TypeScript e Vite. Os 21 grupos de
navegador usam transporte simulado e não certificam teclado Wayland. O executável
16 passou seis sequências reais Brave/terminal, tamanhos/arrasto/hover e escrita
após clicar no fundo da central, sem voltar a focar a aplicação. O pet/cartão/pet
conservou o cartão, mas sair de ambos não o recolheu: a fonte 17 acrescenta
observação nativa do ponteiro no habitat para compensar eventos WebKit omitidos.
Passaram 888 testes Rust e 723 JS, TypeScript e Vite na fonte 18. A QA 17 expôs uma corrida durante a passagem do pet
para o cartão: o sinal de saída chegou antes do de entrada. A fonte 18 aproxima
a observação nativa de ambas as superfícies e coordena a passagem. No ensaio
visual 18, Codex manteve o cartão ao passar do pet para a fala; no regresso
ao mesmo pet, ainda fechou. A recuperação de eventos de entrada omitidos está
em correção, sem promoção deste pacote. A matriz de seis modos Pets/Sistema
passou na QA 17, sem retorno do abrigo antigo.
A fonte 19 passou 725 testes JS, TypeScript, Vite e 888 Rust e integra
a recuperação do ponteiro, a escolha explícita do monitor, a listagem de sessões
independente de quotas e ajustes de acessibilidade. No ensaio real 19, a passagem
pet → cartão → mesmo pet manteve o cartão, mas sair de ambos deixou-o aberto,
mesmo numa captura posterior. Esta regressão bloqueia a promoção. O ensaio dos
seis chats parou na primeira verificação, com a lista lateral recolhida; não
certifica os seis pets. Não houve escrita, pedidos aos modelos ou decisões.
A fonte 20 altera apenas a consulta nativa do ponteiro, recuperando a janela
real sob o rato e transformando as coordenadas dos filhos para o habitat. Passou
novamente 888 testes Rust, foi compilada e está ativa na QA isolada; ainda não
está aceite no ensaio nativo. A revisão de fonte e o ensaio isolado de eventos não
substituem a aceitação Wayland do novo pacote.
Na QA 20 passaram novamente as seis sequências reais de escrita Brave/terminal,
com clique, duplo clique e clique dentro do chat fora da caixa. Rascunhos e
compositor ficaram intactos, sem Enter ou inferência. O cartão não recolheu ao
sair e foi fechado explicitamente; não repetir builds por hipóteses de ponteiro.
Cinco donos de chat e controlos de sessões foram confirmados por acessibilidade,
mas o cartão sobrepôs-se às capturas e o histórico Codex ainda carregava; o
Spotify parou num nó que mudou. Não contar isto como seis chats plenamente aceites.
A abertura espontânea de cartões ficou P2 adiada por indicação do utilizador.
No ensaio de monitores 20, central e habitat mudaram para o output correto do
portátil, com escala 2 e origem lógica 0,270. A central ficou centrada; o habitat
conservou largura 3440 em vez de 1440. O redimensionamento continua por corrigir.
O modo externo e as definições `primary` originais foram repostos exatamente.
A instância atual é a mesma fonte 20, com PID e socket verificados após a reposição.
Faltam também decisões/perguntas, monitor, fala para a sessão exata,
preservação revista das quatro mensagens e duas tarefas reais acrescentadas em
QA e instalação permanente. A .15 não está instalada e os widgets direitos
originais continuam ativos. Os commits assinados ficam para a entrega revista.

O novo runtime lê bibliotecas v1–v4 e escreve v4 para conservar os pedidos
interrompidos independentemente dos dez recibos recentes. Os executáveis antigos
recusam esse cabeçalho e preservam o ficheiro. Não voltar a apontar o launcher
para uma versão antiga sobre dados v4. A recuperação deve guardar integralmente
os dados novos e usar um executável compatível; um backup anterior nunca deve
substituir mensagens ou pedidos posteriores sem uma reconciliação revista.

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
geral Ollama .15 está implementado, ainda por instalar e aceitar, e a continuidade externa de alguns providers ainda está em falta,
conforme a arquitetura do projeto. Cada entrega é registada em commits assinados.

Pedido adicional de 19/10: migrar também o bloco do canto superior direito
(rede/Wi-Fi, Bluetooth, som, bateria e restantes controlos) para a página Sistema
da ilha. **Âmbito corrigido em 20/10:** manter apps/tray, periféricos,
CPU/componentes, clipboard, bateria e notificações na barra. Só o botão do
centro de comandos pode ser descontinuado após interface própria completa da
ilha e aceitação. O plano antigo de retirar os sete widgets foi abandonado;
não o reproduzir a partir destas notas históricas.

A fusão DMS foi aplicada com backup
`coucou-centre-fusion-20261019-021105`. Apenas a ilha/centro/fundo geridos mudaram;
widgets laterais e restantes preferências foram preservados. O utilizador
clarificou que a barra mantém **blocos e várias ilhas**, transparentes apenas
nos intervalos. A correção introduzida no **MochiSpace 1.5**, preservada na ponte 2.0, usa `noBackground: false`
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
`bridgeVersion: "2.0.0"` antes de chamar `fusion`: o ACK de reload precede a
criação efetiva do daemon. O migrador reconhece a instalação anterior de três
campos, as variantes sem blocos e a reserva anterior menor; recusa opacidades
personalizadas ou widgets centrais inesperados.
`fusion ID false` repõe os quatro valores originais e conserva alterações
alheias. Não aplicar o template DMS inteiro.

### Componente Sistema .15 em preparação

Orientação posterior de 19/10: descontinuar a ilha Coucou antiga e cada runtime
legacy substituído, em vez de apenas os esconder. A revisão .15 em curso usa
`pet-control` como central única, `pet-cards.html` para cartões explícitos e
elimina do arranque Linux a entrada clássica e o painel de gestão antigo.
Os candidatos 5, 6 e 7 não foram aceites. O candidato 8 passou em QA isolada,
com sessão desbloqueada: arranque, lease por 269 s, blocos nativos e entrega de
PDF/pasta no pet físico passaram. O lote 9 está em desenvolvimento para corrigir
balões sem espaço lateral, reabertura tardia de cartões e a independência do
chat flutuante face ao habitat. O lote 9 ficou congelado com **838 testes Rust,
10 ignorados, e 668 JS**, TypeScript e Vite a passar. O candidato 9 já arrancou
na QA isolada, sem reinícios por falha; ainda não foi instalado permanentemente.
O fallback nativo DMS do lease continua a garantir os controlos do computador
se o Coucou sair ou falhar; não inicia a ilha Coucou retirada. O corte dos
widgets direitos aguarda a matriz nativa desta nova composição.

O candidato 9 foi depois rejeitado para promoção por um erro de destino nas
falas de sessões externas. O lote 10 está congelado com 415 fontes, **841 testes
Rust, 10 ignorados, e 673 JS**, TypeScript e Vite a passar. Corrige a identidade
capturada dessas falas, elimina a casinha retirada mesmo com a central desligada,
evita métricas de uma conversa noutra e corrige o encoding de rascunhos segundo
o parser instalado do Betterbird. O RPM foi compilado e arquivado, mas não arrancou;
estes resultados aprovam revisão de fonte, não instalação. Um novo relato de
pedido Codex invisível está em diagnóstico na QA 9: nenhum reinício ou decisão
automática foi feito. O lote 11 integra Stop e a confirmação comum de
apresentação: 864 testes Rust (10 ignorados), 696 JS, TypeScript, Vite e 13 testes
do importador passaram. A resposta exige confirmação de apresentação do cartão
na superfície nativa e o mesmo pedido/sessão/pet. Os ensaios de interface ainda
usam transporte simulado; o novo pacote e a aceitação nativa estão pendentes.
O lote 10 conserva RPM e fontes exatas em arquivo privado.
A causa das duas janelas de email anteriores ainda não foi
provada; a aceitação exige um só pedido/rascunho e o anexo correto, sem envio.

Antes da promoção, a auditoria da QA encontrou quatro mensagens públicas e
dois trabalhos Codex reais acrescentados à conversa existente. A preparação
privada conserva o prefixo original, os oito trabalhos anteriores, a seleção
atual e a data de criação; só acrescenta os registos revistos. Ainda não foi
aplicada. Parar ambas as instâncias, revalidar os hashes dos dois journals,
guardar backup integral e recusar qualquer diferença posterior antes da escrita
atómica. Canários conhecidos são excluídos por identidade/conteúdo revistos;
entradas desconhecidas são preservadas e obrigam a nova revisão.

A base .14 está registada com fonte da app `23688cc` e integração assinada
`642d74b`. O novo componente `MochiSystem.qml` foi aplicado com a ponte 2.0,
backup `repo-20261019-134517-1ngqf0jh` e ajustes posteriores limitados ao loader.
A adição de um ficheiro QML ao diretório já carregado encontrou o cache de tipos
do motor; reiniciar somente `dms.service` resolveu. Coucou não foi reiniciado.
`dms ipc call pets-system readiness` confirmou `ready: true` e ausência de erro.
O status real contém rede, Bluetooth, bateria, som, gravação, clipboard, discos
e quatro aplicações; os dados pessoais desse ensaio estão só em evidência privada.
O ajuste mais recente está no backup `repo-20261019-144801-qt69ht2_`.

Os oito painéis já mostraram o conteúdo correto no ensaio nativo. O Control
Center recolhe as secções durante `open()`: selecionar o índice e a secção
depois dessa chamada evita um ACK com apenas o painel genérico. Bateria usa o
popout nativo dedicado quando não existe na grelha configurada. O posicionamento
usa o trigger nativo e a camada de sobreposição; o host de tray tem origem do
ecrã e máscara limitada para preservar as âncoras dos menus. A aceitação final
de fecho/foco passou: X, Escape e clique fora do tray, Escape e clique fora do
menu, seguidos de escrita recebida exclusivamente num editor sintético.
Discos e menus de tray passaram depois a abrir centrados: a geometria explícita
do host evita que `mapToItem` leia a origem zero antes do layout no mesmo evento
de abertura. O ensaio nativo dos dois painéis confirmou a correção P2.
A .14 está parada, com backup e sem helpers
de trabalho ativos, para ensaiar o RPM .15 com dados privados de QA. Os treze
acessos reais da .15 passaram, incluindo recolha da ilha depois do ACK. Launcher
e login continuam na .14 até a aceitação e aplicação finais; não confundir a
unidade transitória de QA, com configuração e dados privados separados, com a
instalação permanente.

O host de tray conserva o componente DMS original e menus nativos. Os handles
opacos referem o objeto exato, distinguem nomes duplicados e expiram ao sair ou
recarregar a ponte. Não encaminhar um nome antigo para outra aplicação. O plugin
de discos distingue a instância alojada nos pets com o alvo IPC `pets-disks`,
conservando `dispositivos-barra` para a instância original enquanto existir.

Os oito novos percursos apenas abrem painéis: Wi-Fi, Bluetooth, som, bateria,
clipboard, discos, gravação e tray. Abrir gravação não inicia uma gravação nem
altera preferências de som/ditado. As decisões e operações continuam nos
componentes nativos. A UI .15 e a sua aceitação ainda estão em desenvolvimento.
O acesso já existente «Definições rápidas» passou também pela ponte, que abre
diretamente o loader do componente nativo. O IPC original filtra as barras por
`controlCenterButtonRef` e falharia ao remover esse botão. O novo percurso
`pets-system open quick-settings` tem regressão sem botão/grelha e conserva o
painel completo. É uma prova histórica de atalhos nativos, não de UI própria;
o bloco direito atual fica preservado conforme a política de 20/10.
O atalho Super+A usa `pets-system quickSettings`, preservando o toggle nativo.
A aplicação limitada aos dois QML e a essa linha de binds tem backup
`repo-20261019-150506-fb77rnj4`; reload do plugin e Hyprland passaram sem erros.
Super sozinha conserva a função de voz existente. Os 18 testes da ponte e os
480 testes do anfitrião passam; a aceitação visual do atalho acompanha a .15.
Depois do ACK nativo, a .15 recolhe apenas a ilha/cartão de navegação, conservando
rascunhos e decisões pendentes. Uma falha de abertura conserva a opção de repetir.

A suíte integrada .15 passou 819 testes Rust, 10 ignorados, incluindo o executor
Ollama, os nove testes do consumidor Sistema e os perfis de raciocínio. O importador
passa dez testes e ainda não alterou o journal real. O executor requer `ask`
explícito; campo ausente em preferências antigas significa desativado. Não aplicar
esse campo à .14, que usa um schema anterior. Um rollback após novos trabalhos
Ollama exige preservar/rever journal e preferências, sem abrir silenciosamente os
dados novos num leitor antigo.

O ensaio nativo do executor já passou na retoma explícita da tarefa Qwen3.5:
depois da decisão humana, o único `/usr/bin/printf` terminou com código 0 e
resultado esperado. A decisão anterior tinha expirado sem executar. A revisão
seguinte conserva essa causa e termina a ronda sem voltar a consultar o modelo.

Antes de retirar os duplicados, a revisão encontrou que desativar companions
ocultava também o Sistema e que fechar Coucou deixaria a barra incompleta.
A ponte **2.1 está aplicada**, com intenção de fusão limitada
a uma barra em `mochiSpace.fusionIntentV1`, lease de 20 s renovado só pela ilha
visível e autorizada, retirada explícita ao desligar Sistema/sair e recuperação
nativa independente do processo. Diagnósticos não renovam o lease; owners
retirados e respostas atrasadas não podem esconder de novo o fallback. Restaurar
o relógio muda apenas os widgets centrais, preservando os blocos. Listas/layouts
personalizados suspendem só o âmbito em conflito, sem os sobrescrever. A intenção
aceite sobrevive ao fallback e permite recuperar a ilha no arranque seguinte.
Com Sistema desligado e Pets ativo, a ilha fica abaixo da banda nativa observada
para não tapar o relógio; Sistema ativo conserva a posição superior original.
**823 Rust, 489 testes do anfitrião e 27 testes da ponte passam.** Falta aceitar
estes percursos no novo candidato antes da aplicação permanente e do corte.

A ponte 2.1 já foi aplicada com backup `repo-20261019-154910-51b53v5v`.
Sem Coucou ativo, o watchdog repôs o relógio/tempo nativos mudando apenas
`centerWidgets`; os blocos e os sete widgets direitos ficaram iguais. Ao iniciar
QA4, a ilha reclamou automaticamente a reserva central. A intenção revista está
na fonte explícita `plugin_settings.json`, sem capturar outros dados privados.
O ensaio só Sistema conservou o relógio por 81,9 s e abriu a gestão, mas revelou
uma sobreposição com a ilha clássica. O candidato 5, ainda por aceitar, suprime
o clássico passivo nesse modo e conserva cartões explícitos abaixo da banda.
**824 Rust e 645 JS passam**. Os widgets direitos continuam originais; a revisão
permanente .14 ainda está parada enquanto decorre a QA isolada.

O procedimento antigo de corte total está descontinuado. Na ponte atual 2.1.1,
`systemFusion` só pode retirar controlCenterButton, preservando os outros seis
widgets, e exige `ownUiComplete=true` além da aceitação. O produtor atual não
oferece essa capacidade: manter `system=false`. A reversão recupera tanto a
antiga lista vazia como o futuro corte seletivo, sem tocar outros campos ou
listas personalizadas. O corte provisório dos sete widgets foi revertido.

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


## Histórico do centro de 19/10 — não é o procedimento atual

As opções seguintes pertencem a uma preparação antiga. A política atual no
início deste documento preserva os blocos da barra e os indicadores pedidos.
Não reaplicar `noBackground: true`, listas vazias ou outros passos históricos
sobre a configuração atual; usar apenas fontes e procedimento revistos.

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

### Fonte 21 ativa em QA isolada — 20/10

O candidato 21 arrancou na QA isolada, com executável e dono do socket
confirmados. O RPM tem SHA `9b8fcf30e62df0eecc54f96228f071fd368bcec957df4f5315ffad10ee2df508`;
as 456 fontes congeladas passaram 929 testes Rust (10 ignorados), 764 JS,
TypeScript e Vite. A observabilidade e o ledger privado estão ativos, com zero
tentativas novas. Estes resultados não certificam consumo real nem instalação.

Abriram os cinco chats com o dono correto; quatro tinham compositor disponível.
O Codex recusou o histórico e o input por vários turnos ativos no snapshot do
terminal, ainda em diagnóstico. Os cabeçalhos Copilot/GitHub ficaram parcialmente
ocluídos nas capturas; não contar como aceitação visual completa. Sem novos
pedidos aos modelos, aprovações ou alterações de mensagens neste ensaio.

O Spoty fica dedicado à música e ao som do PC, incluindo entradas/saídas e
fluxos de aplicações. Retiram-se os acessos LLM, conservando ID, identidade e
histórico. A fonte revista de pets.json usa provider vazio, alias Spoty e acesso
a documentos desligado por omissão; os perfis antigos ficam preservados sem
uso. A app trata a migração do provider em memória e não apaga conversas.
Música, Som e Aplicações foram observados no executável 21, com dispositivos
reais e sem alterar áudio. Falta testar escritas num fluxo sintético próprio.
Os comandos de voz são determinísticos; qualidade STT/TTS/Raquel fica adiada.

A mudança de ecrã no pacote 21 permanece por testar. Os controlos nativos
direitos continuam disponíveis e a .14 instalada está parada durante a QA.
Esta preparação não aplica a configuração privada nem instala a .15.
A abertura espontânea de cartões foi reaberta por pedido posterior; uma
correção privada está em revisão, sem alterar as fontes congeladas da QA 21.

### Fonte 22 congelada, ainda em compilação

O pacote 21 continua na QA. A fonte 22 acrescenta a localização exata de sessões
fora das 12 linhas do resumo e a UI 28, conservando o gestor completo. O histórico
Codex com vários turnos ativos passa a ser consultável, com envio e interrupção
bloqueados até existir um estado inequívoco. O backend revalida os pedidos diretos
e o fluxo em direto conserva essa proteção. A correção de hover exige posições
observadas diferentes; a primeira amostra só estabelece a posição.

Passaram 948 testes Rust (zero falhas, 10 ignorados), 785 JS, TypeScript e Vite.
As 465 fontes congeladas têm SHA
`65d7745af3e465e75026f96205a9a6b03132c081de99d539b7e5c90ef31e8b46`.
Os ensaios são sintéticos; não houve inferência, decisões nativas ou mudança dos
controlos do sistema. A aceitação Wayland e a instalação permanente continuam
pendentes. A quota Codex ainda apresentada no tooltip do Spoty é um P2 separado,
sem bloqueio de áudio demonstrado; o diagnóstico ficou registado na arquitetura.

### Candidata 22 ativa em QA

O pacote Linux `a82a077183ee50e5d68199c2327ff169fbca0a4b3411b66d9296d119248aaf83`
arrancou isoladamente. Confirmaram-se o dono real do socket, o executável e os
três diretórios XDG. O hash das definições é idêntico ao anterior; o ledger tem
zero tentativas novas. Não havia campos visíveis com texto por enviar antes
do reinício. A cópia privada anterior conserva configuração, dados e cache.

A configuração atual de ecrãs do utilizador é **auto, com os dois outputs ativos**;
o futuro ensaio deve repor esse modo, sem usar o antigo modo externo da QA 20
como referência. Não houve alteração de ecrãs nesta ativação. Cinco chats,
fluxo áudio próprio e mudança de tamanho aguardam ensaio coordenado. A .15
permanente, o corte dos widgets direitos e os commits assinados estão pendentes.

### Resultado parcial da QA 22 e mudança posterior de ecrãs

Os cinco chats mostraram dono e compositor; o Codex mostrou histórico público
de uma sessão real externa. A lista ainda carregava e notificações/uma aprovação
real de outra sessão taparam partes das capturas. Não houve decisões ou pedidos
a modelos pelo integrador. O fluxo de áudio silencioso próprio foi removido;
um seletor AT-SPI errado do ensaio impediu qualquer escrita de áudio.

A referência anterior ao modo **auto** descreve o início da QA 22. Outra
intervenção mudou depois para **interno**; este é o modo a preservar agora. No
mesmo processo, habitat e central ajustaram corretamente à largura lógica 1440,
sem o integrador mudar monitores. Não equivale a ensaio controlado bidirecional.
A correção Super+P foi registada por essa sessão no sysworkspace canónico
`49fd855`; não sobrescrever a sua fonte de monitores com este worktree.

A fonte 23 integra somente os controlos independentes da ilha e o comando de
atualização por campo: 471 fontes congeladas, 795 JS, TypeScript e Vite passaram;
a suite Rust conjunta passou 961 testes, zero falhas e 10 ignorados. O RPM está
em compilação, ainda sem ativação. A .14
permanente continua parada durante a QA isolada e o corte direito está pendente.

### Candidata 23 ativa; escrita de áudio por aplicação aceite

O RPM `ed7c28ba6efb1052d1e57e17b4799ff0cfd3152ec7921a01683f4c758dbd7ac7`
arrancou na unidade QA isolada, com executável, diretórios XDG e dono do socket
confirmados. As 471 fontes passaram 961 testes Rust (10 ignorados), 795 JS,
TypeScript e Vite. As preferências mantiveram o hash anterior e não havia texto
visível por enviar antes do reinício. A .15 permanente continua ausente.

O Spoty passou mute, reposição e volume31% num único fluxo silencioso próprio,
com confirmação independente por índice/serial/PID. O papel AT-SPI real do
controlo é toggle button, corrigindo a hipótese do seletor anterior. O player
e o fluxo foram removidos; biblioteca e dispositivos não foram alterados.
O ensaio terminou em cerca de18s, dentro da disponibilidade90s. Não houve
modelos nem decisões nativas. Os restantes controlos de áudio e a paridade
após o corte direito conservam aceitação própria; não marcar a migração concluída.

### Fonte 24 congelada; correção dos dados nos cartões

Passaram 996 Rust (10 ignorados), 823 JS, TypeScript e Vite nas 480 fontes.
A compilação do novo RPM está em curso; a QA continua no pacote23. A fonte24
mostra contagens confirmadas da biblioteca quando o inventário externo não
está disponível, com âmbito explícito; subtotais observados aparecem como
parciais e datados. Conserva a diferença entre ausência de medição e consumo
zero, e apresenta quotas da conta separadamente dos tokens.

O novo comando só lê o cache sanitizado no XDG_CACHE_HOME do próprio processo.
Não inicia helper, rede ou cliente de sessões. A QA tem cache privado; não há
fallback ao cache real da conta. O cache real, consultado só nos campos públicos
revistos, tinha cerca de14h nas leituras Codex/Copilot; não representa quota
atual confirmada. O índice passivo e os tokens acumulados CLI permanecem em falta.


### Revisão instalada em 20/10 — contagens dos cartões

A .15 permanente usa o RPM candidato25 `374e644cbe1a…`, com 481 fontes,
827 testes JS, TypeScript/Vite e Rust byte a byte igual à suite996 aprovada
na revisão24. A revisão24 foi arquivada sem ativação: a25 corrige também a
fonte Copilot parcial vazia que ocultava contagens conhecidas da biblioteca.
Cinco cartões nativos passaram a apresentação de valores e âmbito. Quotas são
lidas do cache sanitizado com data/stale; tokens CLI e inventário externo
continuam incompletos e não devem ser anunciados como medidos.

A instalação confirmou executável, SO_PEERCRED do socket e os diretórios XDG de
produção. Launcher e autostart selecionam15; mantêm-se Restart=on-failure/4s,
preferências e seleções. Foram preservadas seis mensagens e duas tarefas reais
da QA, por revisão exata, mantendo24 mensagens públicas/oito conversas e sem
copiar o journal sintético inteiro. O backup anterior à troca está no mecanismo
local de backups; dados, capturas e rascunhos não entram em Git. A .14 permanece
como recuperação. O rascunho original ainda precisa de reposição no compositor;
os sete widgets direitos e os commits assinados continuam pendentes. Não aplicar
ficheiros de monitores nem o helper ia-barra de fontes antigas sobre a sessão
canónica alterada por outros trabalhos.


O rascunho original de73 caracteres foi reposto após escolha explícita do
utilizador, no CID original, e manteve-se ao fechar/reabrir. Nenhuma mensagem
foi enviada. A observabilidade foi reaberta: contagens da biblioteca não
representam sessões de todo o PC. A inspeção independente confirmou4 clientes
Codex interativos; uma leitura do inventário de gestão já existente devolveu
1740 registos indexados Codex/33 Copilot, mostrando a lacuna dos cartões.
São fontes/âmbitos diferentes; não somar nem afirmar execução a partir de TTY.
A próxima revisão liga census/histórico e remove a duplicação visual. A leitura
usou metadados e modelos locais, sem usage/account refresh nem inferência.

## Endereço do backend DMS no arranque do Coucou — histórico .20/.27

A candidata .20 usa o endpoint nativo do DMS para a página própria de redes.
Foi confirmado que o Coucou iniciado pelo serviço e o user manager não tinham
`DMS_SOCKET`, embora a sessão de terminal a tivesse. O IPC da UI DMS funciona
sem essa variável; o método próprio `pets-system backendEnvironment` devolve
apenas `{schemaVersion: 1, dmsSocket: ...}` a partir do ambiente nativo da UI.

O launcher consulta esse método somente quando a variável herdada está vazia.
O helper versionado `.local/libexec/coucou-dms-environment` valida tipos/campos,
o formato `/run/user/UID/danklinux-PID.sock`, socket sem symlink e dono UID antes
de devolver o endereço. O autostart usa o mesmo launcher. Isso não concede
autoridade: o transporte da aplicação mantém a verificação do peer, executável,
incarnação e contexto nativo. Não é uma chamada a widgets ou ações do sistema.

O retry de metadados cobre um orçamento nominal de três segundos durante login;
spawn, cleanup e o último intervalo podem acrescentar tempo. Se o DMS estiver
indisponível, a aplicação arranca com os pets e a rede fica indisponível. Não
altera o ambiente global do user manager, não procura um socket arbitrário nem
substitui uma variável herdada não vazia. Até à .27, uma mudança posterior do daemon DMS
requeria reiniciar o Coucou para receber o endpoint novo. A recuperação do
transporte de leitura foi integrada na .28; ver o estado atual acima. Cinco ensaios sintéticos e Ruff passaram;
o bootstrap foi aplicado com backup repo-20261020-192657-ru9k9h_4. O helper
funcionou com DMS_SOCKET removida, confirmou o endpoint da sessão nativa, e o
autostart passou a usar o wrapper sem reiniciar a .19. Os widgets direitos
ficaram iguais. Ainda falta aceitar a rede pela UI .20 e um arranque real do PC.


## Recuperação e compatibilidade do DMS — integrada na .27

A ativação .26 foi recusada pela verificação do ambiente DMS. A .25 foi
reposta; o executável e o peer do socket Coucou foram confirmados e definições,
os 25 perfis e o journal ficaram byte a byte iguais ao backup. O prefixo .26
fica inativo. A verificação inicial da recuperação correu antes de o wrapper
terminar o bootstrap; as próximas ativações aguardam o executável/socket reais.

O endpoint nativo atual usa `dms-PID.sock`; o ficheiro legado continuava a
existir, mas recusava ligações. O helper só aceitava `danklinux-PID.sock`.
O helper passa a aceitar os dois nomes exatos sob `/run/user/UID`, mantendo
tipos, campos JSON, UID e rejeição de symlink. Foram seis testes sintéticos;
aplicação limitada a `.local/libexec/coucou-dms-environment`, com backup
`repo-20261021-224743-g_x4kvb3`. A descoberta continua pelo método nativo fixo
`pets-system backendEnvironment`; não enumera sockets nem altera ambiente global.
Uma consulta autenticada de leitura confirmou API38, `network.getState` e
Wi-Fi ativado. Não houve scan, ativação/desativação ou alterações de dispositivos.
A prova de ações API34 não foi alargada implicitamente à API38.

A .27 também preserva o launcher no autostart de uma instalação
versionada. O registo upstream da app escrevia o executável diretamente,
saltando o bootstrap no login seguinte. A implementação mantém a entrada
revista sem a reescrever quando é idêntica; alterações explícitas conservam
a ativação/desativação. Fora de uma instalação gerida mantém o comportamento
nativo. Passaram 1468 testes Rust, 1017 JavaScript, 24 de calendário, quatro
de vocabulário e check/TSC/Vite em 588 fontes inalteradas. O RPM foi compilado
e a troca guardada terminou na .27, PID3547769, com executável, socket, XDG,
endpoint DMS e autostart verificados. Definições/perfis/journal conservaram os
bytes e os quatro rascunhos atuais passaram fechar/reabrir nas conversas próprias.
O backup de aplicação do launcher é `repo-20261021-232309-iwruhh2b`; a .25 permanece
para recuperação. Não se testou um reinício real do PC.

Estes limites de recuperação da .27 foram tratados pela .28 através de uma
nova leitura autenticada. O teste com reinício real do DMS continua pendente.
Preservam-se os sete
widgets, Gravity e todos os dados. Não foram criados commits, por instrução
expressa do utilizador; as fontes revistas e o procedimento ficam por registar.
