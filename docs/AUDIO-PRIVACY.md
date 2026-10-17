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
