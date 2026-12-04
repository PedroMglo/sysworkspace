# Áudio a partir do indicador de privacidade

O plugin daemon AudioPrivacy liga o indicador de privacidade existente ao painel
de áudio. Mantém o desenho e os avisos de microfone, câmara e partilha de ecrã;
o ícone do microfone fica sempre acessível através de privacyShowMicIcon.
Não substitui a barra, não altera os ficheiros empacotados do DMS e regista as
ligações de eventos nos indicadores encontrados em KeyboardFocus.barWindows.

Clique esquerdo abre o painel. O cabeçalho distingue a entrada predefinida da
fonte que cada aplicação realmente está a captar, através dos links PipeWire.
Isto é relevante quando um browser continua a usar um headset explicitamente
escolhido, apesar de o sistema ter outra entrada predefinida.

O separador **Saída de som** mostra a saída predefinida e usa a lista nativa do
DMS. Em DMS 2.1.2, o plugin encontra o indicador mesmo quando o lançador local
recorre ao DMS empacotado e usa o posicionamento do próprio widget para abrir
o painel. Confirmar a ligação e a saída com `dms ipc call audio-privacy status`.

O WirePlumber pode guardar para uma aplicação uma saída diferente da
predefinida. Se o painel mostrar a saída correta mas uma aplicação continuar
noutro dispositivo, confirmar o encaminhamento e o `object.id` do fluxo
em `pactl --format=json list sink-inputs`. Depois de confirmar a preferência
específica em `pw-metadata -n default`, repor o destino desse fluxo com
`pw-metadata -n default -- ID target.object -1 Spa:Id`. O ID é o `object.id`
atual do fluxo de reprodução. Isto volta a fazer a aplicação seguir a saída
predefinida. Verificar o novo `sink` do mesmo fluxo sem alterar os volumes ou
os destinos das restantes aplicações.

Silenciar atua nos microfones realmente ligados às aplicações de gravação;
sem gravações, atua na entrada selecionada. O botão direito no indicador faz a
mesma alternância, e o ícone reflete o estado desses microfones. Os seletores,
volumes, pins, portas e saídas reutilizam AudioInputDetail e AudioOutputDetail
do DMS. O clique numa entrada seleciona-a e move as gravações existentes para
ela numa única operação. Aplicar entrada às apps permite repetir essa operação.
A operação consulta novamente as fontes e os streams PulseAudio do PipeWire;
ignora capturas de monitores de saída e streams virtuais de sistema. Durante
uma transição Bluetooth, preserva a saída geral e a saída específica de cada
aplicação de reprodução, voltando a resolver os dispositivos pelo nome.

O helper audio-barra não grava nem lê amostras de áudio, não persiste índices de
streams e não recolhe credenciais. Usa pactl, já declarado em desktop-base.
O plugin desfaz as ligações de eventos e o binding do ícone ao ser descarregado.

## Troca de microfone Bluetooth

No WF-1000XM6, a troca de entrada deixou o transporte HFP LC3-SWB sem relógio:
os streams estavam `RUNNING`, mas `pw-top` não apresentava quantum/rate nem
processamento. O journal registou falhas de transporte e links sem ativação.
Isto pode imobilizar o áudio e os vídeos do browser, mesmo sem mute.

O diagnóstico compara fontes, saídas, perfis e streams com `pactl` e `pw-top`,
sem ler amostras de áudio. Selecionar o perfil HFP mSBC disponível no mesmo
dispositivo recuperou o relógio de reprodução e de captura: quantum 512/1024,
rate 48000 e processamento dos streams Brave. A saída Sony recriada teve de
voltar a ser selecionada, pois o sistema tinha feito fallback para USB.

O helper escolhe mSBC para o modelo WF-1000XM6 quando o perfil está disponível,
sem fixar endereços Bluetooth nem alterar os codecs dos restantes dispositivos.
O WirePlumber guarda a escolha explícita do perfil de chamadas. O widget
interceta apenas o clique na linha nativa, antes de mudar a entrada, mantendo
pins, volume e apresentação. Uma operação de cada vez, com lock local, cobre
também os dois segundos que o WirePlumber aguarda antes de restaurar A2DP no
headset anterior. Só repõe streams que existiam no início e continuam no mesmo
cliente; aplicações novas seguem a preferência atual. Se uma saída desaparecer,
o painel informa em vez de escolher outro destino à força.

Usar o microfone Bluetooth clássico requer o perfil de chamadas e reduz a
qualidade da reprodução nesses mesmos auscultadores. Um microfone USB/integrado
permite manter a saída Bluetooth em A2DP. Referência dos perfis e codecs:
[configuração Bluetooth do WirePlumber](https://pipewire.pages.freedesktop.org/wireplumber/daemon/configuration/bluetooth.html).

Não é necessário reiniciar PipeWire, o browser ou o Bluetooth. A recuperação
ativa foi verificada com `pw-top`; os testes simulam a substituição imediata e
retardada das saídas, falhas de captura, uma fonte desligada, saídas específicas
por aplicação e capturas de monitor recriadas. O utilizador confirmou a troca
entre MOMENTUM 4 e Sony com o YouTube a continuar a reproduzir com som.

Validação: painel inspecionado com uma aplicação de gravação ativa, confirmando
a diferença entre o microfone usado e o predefinido. Testes isolados cobrem uma
fonte desligada, rejeição de fontes monitor, seleção preservada, exclusão de
captura do ambiente de trabalho e falhas de encaminhamento. A verificação da
interface preserva os dispositivos, volumes e mute da gravação pessoal em curso.

## Regressão durante o ditado Coucou — 17/10/2026

O problema voltou a ocorrer com o Coucou em teste. Às 23:49 havia uma captura
da aplicação ainda aberta no microfone Sony, com o headset em HFP mSBC. O
journal registava novas falhas de transporte Bluetooth; escolher mSBC não
eliminou todas as falhas deste dispositivo. A causa dessas falhas de transporte
continua por confirmar.

Fechar normalmente apenas o Coucou libertou a captura. O WirePlumber repôs
A2DP automaticamente; `pw-top` voltou a mostrar os Sony a 512/48000 e o Brave
a 1024/48000, com processamento e sem erros nessa amostra. Não foi necessário
reiniciar o browser, PipeWire ou o Bluetooth.

O microfone integrado foi usado temporariamente para isolar a falha. A
preferência final voltou a **System default**, conforme o requisito de usar
os microfones Bluetooth. Não considerar a seleção do integrado uma reparação
Bluetooth. O fork usa captura PipeWire nativa e acrescenta cancelamento,
finalização explícita e limites para capturas abandonadas.

Encontrou-se também uma causa distinta no atalho Hyprland Lua: largar Ctrl/Alt
antes de V podia entregar o início sem o evento de fim. O binding de V agora
recupera esse fim, mesmo sem modificadores, apenas quando o ditado foi iniciado.
É transparente/não consumível para preservar a escrita normal. O portal tem
uma ação `flowRelease` sem atalho próprio; o fim duplicado é idempotente.
As duas ordens de libertação foram verificadas na sessão real. Isto liberta o
microfone, mas não corrige por si só o transporte HFP.

Em 18/10, os Sony continuaram sem áudio depois de desligar o Bluetooth do
telemóvel e reconectar apenas ao PC. Os MOMENTUM 4 reproduziram o padrão:
primeira captura com sinal, duas seguintes silenciosas. A análise e o ensaio
reproduzível dos patches PipeWire estão em
[domains/hardware/recipes/pipewire-hfp](../domains/hardware/recipes/pipewire-hfp/README.md).

Os dois patches oficiais foram depois aplicados por utilizador, com origem,
receita e guard de versão/hash em `domains/hardware/recipes/pipewire-hfp`. Comparação MOMENTUM
4: 1/3 capturas com sinal antes, 3/3 depois, sempre com regresso a A2DP.
O utilizador confirmou dois ditados corretos e reprodução contínua de vídeo
nos MOMENTUM 4 e nos Sony. A tabela de compatibilidade e os codecs Fedora
permanecem ativos. Não foi necessário modificar o kernel ou desativar mSBC.
