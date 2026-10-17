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
do DMS. Depois de escolher uma entrada, Aplicar entrada às apps move as
gravações existentes para ela. A operação consulta novamente as fontes e os
streams PulseAudio do PipeWire; ignora capturas de monitores de saída e streams
virtuais de sistema, não muda a reprodução nem desativa o Bluetooth.

O helper audio-barra não grava nem lê amostras de áudio, não guarda índices de
streams e não recolhe credenciais. Usa pactl, já declarado em desktop-base.
O plugin desfaz as ligações de eventos e o binding do ícone ao ser descarregado.

Validação: painel inspecionado com uma aplicação de gravação ativa, confirmando
a diferença entre o microfone usado e o predefinido. Testes isolados cobrem uma
fonte desligada, rejeição de fontes monitor, seleção preservada, exclusão de
captura do ambiente de trabalho e falhas de encaminhamento. A verificação da
interface preserva os dispositivos, volumes e mute da gravação pessoal em curso.
