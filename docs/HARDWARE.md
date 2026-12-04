# Hardware e perfis

ASUS ProArt PX13: AMD Radeon integrada + NVIDIA dedicada, painel 2880×1800.

**Estado em 17/10/2026 após reset EC:** RTX 4060 novamente presente, driver
ligado, OpenGL/Vulkan e CUDA verificados. O DeepSeek 8B voltou a executar as
37 camadas na GPU. A sequência e as limitações estão no fim deste documento.

Na revisão de leitura de 22/10, o driver instalado/carregado reportou 615.78.08,
a NVIDIA apareceu ligada ao driver e suspensa em runtime, e o parâmetro S0ix
coincidiu com a fonte Git. mem_sleep reportou [s2idle]. O novo
[verificador de fonte/runtime](../domains/hardware/README.md#flag-s0ix-nvidia-fonte-e-parâmetro-carregado)
não usa NVML nem altera energia. Suspensão/retoma e capacidades físicas continuam
fora dessa prova.
O ensaio de offload e os efeitos descritos abaixo mantêm as suas datas próprias.

| Elemento | Comportamento (`original`) |
| --- | --- |
| Painel do portátil (eDP-1) | 2880×1800@60, escala 2, à esquerda do AOC |
| AOC AG456UCZD | 3440×1440@120, escala 1, identificado pela descrição EDID. A frequência pode ser escolhida com `ecras refresh`. |
| Outros monitores | `preferred`, à direita, escala automática |
| Tampa | fechada → só o externo; aberta → painel volta; `Super+P` alterna |
| HDMI | ligado à NVIDIA: o Hyprland só usa a AMD (`AQ_DRM_DEVICES`), por isso fica indisponível; usar USB-C/DP |
| Toque e caneta | ELAN9008, presos ao painel e desligados quando ele se apaga |
| GPU | `env-hyprland` escolhe a AMD; NVIDIA em runtime suspend, `nvidia-run` para offload |
| Driver NVIDIA | só do RPM Fusion (akmod); o repo CUDA serve apenas o toolkit (driver excluído em `repos.override.d`); `nvidia-powerd` ativo |
| Suspensão | `nvidia-s0ix.conf` (s2idle com a NVIDIA) |
| Energia | power-profiles-daemon (tuned desativado); `perfil` pede energia, `performance-run` pede holds temporários; outros clientes runtime são possíveis. [Contrato](../domains/hardware/PROFILES.md) |
| Teclado PT/US | `Super+Shift+Space`; atalhos de workspace usam códigos físicos |
| Logitech | OpenLogi 0.8.3 (menu radial) e Solaar (`solaar-safe`) |

Os dados dos ecrãs estão em `conf/ecras.lua`. `portable` usa
`preferred/auto` para todos os ecrãs, sem monitores conhecidos nem toque, e
retira números de série do OpenLogi. Workspaces 1–5 ficam no externo, 6–10 no
portátil.

Em 24/11/2026, os 120 Hz mantiveram imagem estável no AOC durante a reprodução
no Brave através da dock UGREEN U716. Houve cortes nos testes a 165, 200 e
240 Hz. A 240 Hz, os cortes afetaram também o áudio DisplayPort e voltaram a
ocorrer com o DSC limitado a 8 bits por píxel comprimido. Os 240 Hz continuam
disponíveis para ensaios via `ecras refresh`.

## Diagnóstico da NVIDIA em 17/10/2026

Registo incorporado de `diagnostico/nvidia-ausente`, commit assinado
`267d7ea5f00f2c799022fa1ebf961a447f8ecb35`, agora também integrado no histórico de main.

A última deteção positiva conservada no journal é de 11/10, com o kernel
`7.2.9-200.fc44.x86_64`, driver `615.71.09` e a RTX 4060 em
`0000:c4:00.0`; o Ollama identificava CUDA e 8 GiB de VRAM. Em 15/10,
no arranque das 22:54 com `7.2.10-200.fc44.x86_64`, o Ollama já identificava
apenas CPU. O journal intermédio está incompleto: estes limites não provam
quando nem porquê a falha começou.

Em 17/10, a NVIDIA não aparece no PCI, o driver não carrega e a ligação do
root port AMD `0000:00:03.1` (`1022:150b`) está inativa. O carregador nativo
é reconhecido (`charge_mode=3` com USB-C, `1` sem USB-C). Um desligamento
completo e novo arranque no kernel `7.2.11-200.fc44.x86_64`, só com o
carregador nativo, não recuperou a placa. O modelo `deepseek-r1:8b` tinha
confirmado 100% CPU e zero camadas na GPU antes desse desligamento.

Testaram-se o despertar do root port, rescan limitado ao bus `c4` e reset
do seu ramo vazio; a NVIDIA continuou ausente e a política `power/control`
anterior foi reposta. A causa exata continua por demonstrar: não se confirmou
uma regressão do kernel, um estado de firmware nem uma avaria física.

### Alteração aplicada durante a preparação de um teste comparativo

Com a autenticação YubiKey normal, executou-se:

```sh
sudo /usr/sbin/akmods --force --kernels 7.2.9-201.fc44.x86_64 --akmod nvidia
modinfo -k 7.2.9-201.fc44.x86_64 -F version nvidia
```

O akmods local instalou `kmod-nvidia-7.2.9-201.fc44.x86_64` na versão
`615.78.08-1.fc44.x86_64`, coerente com o driver atual; a versão anterior
desse módulo era `615.71.09-3.fc44.x86_64`. Não se selecionou outra entrada
de arranque, não se mudou o kernel ativo e não se alteraram opções de energia.
O utilizador pediu apenas o diagnóstico antes de realizar o teste de arranque
comparativo. A compilação terminou, mas esse teste não foi executado e não
constitui uma correção validada da ausência da GPU.

### Continuação da revisão antes do reset EC

A RTX 4060 é hardware esperado nesta estação. A sua ausência é um problema
aberto, mesmo com zero unidades systemd falhadas. A condição do grupo
`nvidia-cdi` evita tentativas inúteis do toolkit; não recupera a placa nem valida
jogos/CUDA. O utilizador confirmou que o desligamento anterior **não incluiu
reset do EC**.

Na nova consulta, o kernel continua `7.2.11-200.fc44.x86_64`, o modelo DMI é
`ProArt PX13 HN7306WV_HN7306WV`, a BIOS é `HN7306WV.316` (data DMI
`03/18/2025`) e só a AMD aparece como GPU no PCI/switcheroo-control. Os módulos
dos kernels `7.2.9-201` e `7.2.11-200` têm ambos a versão `615.78.08`.
Instalar novamente o driver não resolve, por si só, a ausência da placa no PCI.

`desktop-doctor` verifica agora os fornecedores gráficos esperados em
`~/.config/desktop-doctor/hardware.json`, apenas quando o nome DMI corresponde
exatamente ao modelo declarado. Noutros computadores informa que não há
expectativa configurada, sem presumir NVIDIA por existirem pacotes instalados.
Uma NVIDIA suspensa continua presente; PCI ilegível ou configuração inválida
produzem estado desconhecido, não sucesso nem ausência confirmada. A verificação
é de presença por fornecedor, não um ensaio de renderização. A distinção usa os
[atributos PCI do kernel](https://kernel.org/doc/html/v5.19/PCI/sysfs-pci.html)
e o [estado de runtime PM](https://kernel.org/doc/html/latest/power/pci.html).

Para comparar arranques, sem root, NVML, rede, números de série ou journal:

```sh
cd /home/pmglo/sysworkspace
mkdir -p local/gpu
desktop-doctor gpu --json > "local/gpu/$(date +%Y%m%d-%H%M%S).json"
desktop-doctor gpu
```

O código de saída 1 indica um problema detetado, sem invalidar o JSON gravado.
O comando não escreve cache nem lê processos/conversas. Inclui kernel, BIOS,
presença PCI, driver ligado e versões NVIDIA instalada/carregada. Os ficheiros
ficam locais; rever antes de publicar qualquer evidência.

Sequência preparada antes da recuperação, mudando uma variável de cada vez.
O primeiro passo recuperou a deteção; os seguintes só se justificam se a falha
regressar ou aparecer nova evidência:

1. **Reset EC com o kernel atual.** Guardar o trabalho e desligar normalmente;
   remover periféricos/dock, manter o carregador nativo ligado. Seguir o
   [procedimento ASUS de reset EC/RTC](https://www.asus.com/support/faq/1050239/):
   botão de energia durante 40 segundos; nos modelos com sequência de 20 segundos,
   libertar após terminar a intermitência descrita pela ASUS. Arrancar e repetir
   a recolha. O utilizador confirmou posteriormente a execução; resultado abaixo.
2. **Comparação de kernels, se continuar ausente.** No menu GRUB, escolher
   manualmente `7.2.9-201.fc44.x86_64` apenas para esse arranque, mantendo
   carregador/periféricos iguais. Confirmar o kernel no relatório. É um teste
   aproximado: o último sucesso documentado era `7.2.9-200` com driver
   `615.71.09`, não esta combinação. Se reaparecer, repetir no kernel atual
   ajuda a separar um efeito do arranque de uma diferença de kernel. Se continuar
   ausente, isso **não prova avaria física**.
3. **Firmware/assistência se os testes não distinguirem a causa.** A
   [página ASUS do HN7306WV](https://www.asus.com/in/supportonly/hn7306wv/helpdesk_bios/)
   consultada em 17/10/2026 publica a BIOS 318, de 04/08/2026. A nota é genérica;
   não promete corrigir esta falha. Uma atualização por EZ Flash requer revisão
   própria, alimentação estável e confirmação local; não foi descarregada nem
   aplicada. Antes disso, uma deteção PCI num sistema live independente pode
   acrescentar evidência. Ausência persistente em ambientes independentes é
   motivo para diagnóstico ASUS, sem atribuir antecipadamente a causa ao hardware.

Critérios de recuperação: reaparecimento no PCI, ligação ao driver, enumeração
no `switcherooctl list` e ensaio real de offload. Só depois testar um jogo
instalado com `nvidia-run` (Steam: `nvidia-run %command%`) e comparar o mesmo
cenário/resolução. CUDA exige também execução real de um modelo com camadas na
GPU; a existência do módulo ou a ausência de falhas de serviços não basta.
O comando `nvidia-run` já recusa lançar se o switcheroo-control não detetar NVIDIA.

Antes desse teste físico não se alteraram opções GRUB, BIOS, modo de GPU ou
políticas de energia, nem se executou reboot, rescan ou reset PCI adicional.

### Resultado após o reset EC — 17/10/2026, arranque das 21:17

Após o utilizador confirmar o procedimento, a recolha das 21:19 encontrou a RTX
4060 em `0000:c4:00.0` (`10de:28a0`) e o áudio NVIDIA em `c4:00.1`. O kernel
continua `7.2.11-200.fc44.x86_64`, a BIOS `HN7306WV.316` e o driver
`615.78.08`, agora carregado e ligado. O carregador nativo aparece com
`charge_mode=1`. Não houve reinstalação do driver, troca de kernel ou flash.

| Verificação | Resultado observado |
| --- | --- |
| PCI/driver | NVIDIA presente, driver `nvidia`, nós DRM disponíveis |
| VRAM | 8 188 MiB reconhecidos por `nvidia-smi` |
| OpenGL por `nvidia-run glxinfo -B` | renderização direta, NVIDIA RTX 4060, OpenGL 4.6 |
| Vulkan por `nvidia-run vulkaninfo --summary` | NVIDIA selecionada, Vulkan 1.4.351 |
| Desenho Vulkan real | `nvidia-run vkcube --wsi wayland --c 120 --width 640 --height 480 --suppress_popups`: 120 frames, saída 0; janela de teste fechada |
| CUDA, Qwen 0.6B | 29/29 camadas na GPU e geração concluída |
| CUDA, DeepSeek R1 8B | 37/37 camadas na GPU; 5 518 303 360 bytes de residência/VRAM (~5,14 GiB), contexto 2048 |
| CDI | refresh terminado com sucesso, zero reinícios; observador ativo e dispositivos CDI disponíveis |
| Kernel durante os ensaios | nenhum registo NVIDIA Xid ou «fallen off the bus» no journal legível deste arranque |

O DeepSeek gerou 16 tokens num pedido sintético limitado (`done_reason=length`):
valida execução, não qualidade de uma resposta nem desempenho sustentado.
Não foram descarregados modelos; só se usaram os já instalados, com o motor
inicialmente sem residentes. A expiração automática retirou os modelos de teste.

Comparação controlada CPU/CUDA no **mesmo arranque**, com `qwen3:0.6b`, contexto
2048, temperatura 0, seed 42, mesmo prompt sintético e 64 tokens de saída:
uma execução fria e três quentes por backend. A mediana da geração passou de
**109,27 tokens/s em CPU para 300,84 tokens/s em CUDA** (~2,75×). As amplitudes
quentes foram 108,45–116,34 e 299,52–303,73 tokens/s. O primeiro carregamento
CUDA levou 34,91 s, contra 0,76 s em CPU; esse custo está excluído da mediana
quente. Não é um benchmark do DeepSeek, de jogos nem uma comparação histórica
antes/depois do reboot. Métricas por pedido vêm da
[API generate](https://docs.ollama.com/api/generate); residência da
[API ps](https://docs.ollama.com/api/ps). Amostras sanitizadas no relatório da revisão.

O painel IA também completou preparar, abrir uma conversa e libertar o Qwen de
teste: pediu confirmação, fechou só o seu terminal e preservou as outras janelas.
Não se alteraram retenções/configurações permanentes do Ollama.

Na primeira recolha após o reset, a NVIDIA estava `suspended` com
`power/control=auto`. Depois dos ensaios, um novo carregamento do DeepSeek
às 21:23:32 (fora dos pedidos de teste) voltou a ocupar a GPU. Foi preservado;
essa observação final não serve como medição de repouso sem modelos residentes.

A recuperação após o reset é compatível com um estado de alimentação/inicialização
que foi limpo, mas não identifica a causa original nem exclui uma falha intermitente.
Já há evidência de funcionamento com o kernel e driver atuais; uma avaria permanente
não é sustentada por estes testes. Falta um ensaio prolongado de jogo real e observar
se a deteção se mantém nos próximos arranques/suspensões. Para um jogo Steam, a
opção de lançamento existente é `nvidia-run %command%`; evitar monitores NVML
permanentes quando se pretende que a dedicada suspenda em repouso.


### CPU alto no primeiro arranque do Dawnwalker

No mesmo dia, o jogo foi observado durante a compilação/carregamento de shaders.
O processo tinha um contexto gráfico na RTX e cerca de 3 GiB de VRAM, mas a GPU
estava a 0%/P8 enquanto a CPU ocupava cerca de 19–22 núcleos lógicos. Um perfil
`perf` de cinco segundos, 4335 amostras e sem perdas, atribuiu 83,55% das amostras
a `libnvidia-gpucomp` e 7,54% a `libnvidia-glvkspirv`. As threads mais ocupadas
eram `Background Work` e `PSOPrecompile`; o cache NVIDIA estava a crescer.
Isto identifica trabalho de compilação no CPU, não renderização por software.

Quando terminou, o ecrã inicial apareceu e cinco amostras seguintes mostraram
97% de utilização NVIDIA, 3576 MiB de VRAM, 52,73–56,91 W e 69–70 °C. O processo
usava 321,95–422,10% de CPU (aproximadamente 3,2–4,2 núcleos, não a percentagem
normalizada do computador inteiro). Não houve alteração de driver, cache,
flags Proton, perfil de energia ou definições do jogo para obter a transição.
Proton Experimental instalado: `experimental-11.0-20261014-x86_64`.

O sintoma relatado durante compilação ficou esclarecido; FPS e estabilidade
numa partida prolongada não foram medidos. Preservar os caches do jogo e do
driver evita trabalho desnecessário nos próximos arranques. Atualizações podem
invalidá-los legitimamente. A [documentação de PSO da Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/pso-precaching-for-unreal-engine)
descreve a compilação assíncrona e a espera inicial; o
[VKD3D-Proton](https://github.com/HansKristian-Work/vkd3d-proton/blob/master/README.md)
documenta os seus caches. Não aplicar opções para saltar shaders só para baixar
a percentagem de CPU observada durante esta fase.

## Dock USB4: reconexão parcial em 17/10/2026

Dock identificado: Ugreen TBT5 Docking Station 17-in-1 (U716), ligado ao USB4
AMD do PX13 a 40 Gb/s. Firmware NVM apresentado pelo kernel: `64.c1`; fwupd
apresenta `64.01`. Não havia atualização proposta nos metadados locais do fwupd;
não foi feita atualização nem uma nova consulta aos servidores.

O utilizador confirmou que retirou o cabo às 21:35. Voltou a ligar às 21:40:55:
o router `0-2` apareceu e o bolt autorizou-o às 21:40:57 (`authorized=1`,
IOMMU ativa). O monitor voltou, mas não houve enumeração dos hubs USB,
Ethernet, áudio, SSD ou YubiKey. O registo UCSI contém `GET_CURRENT_CAM command
failed` às 21:41:06; o aviso isolado não identifica a causa da falha USB.
Logo, a descrição precisa é **Thunderbolt autorizado com USB indisponível**,
não ausência total do dock nem recusa de autorização.

O controlador xHCI dos buses USB 5/6 é `0000:c7:00.3` (`1022:151a`), separado
dos controladores que mantêm teclado e Bluetooth internos. Estava suspenso e
sem periféricos enumerados. Ensaios delimitados, com autenticação sudo normal:

1. `power/control` temporariamente em `on`: passou a `active`, sem recuperar
   qualquer dispositivo. Reposto em `auto`, voltou a suspender.
2. Desassociar/reassociar apenas esse controlador a `xhci_hcd`, depois de
   confirmar a identidade e ausência de periféricos: os buses 5/6 regressaram,
   mas continuaram sem filhos. Driver e política `auto` repostos.

Estes testes não justificam desativar autosuspend globalmente. A regra udev
anterior para o root port PCIe `0000:00:01.2` já estava aplicada (`on`);
não resolve este episódio e não foi ampliada. Não se alteraram autorização,
IOMMU, drivers, kernel ou firmware. A distinção entre autorização PCIe e os
restantes túneis segue a [documentação USB4 do kernel](https://docs.kernel.org/admin-guide/thunderbolt.html);
o teste de energia usa a [interface runtime PM](https://docs.kernel.org/power/runtime_pm.html).

O ensaio físico desligou USB-C e alimentação entre 22:04:45 e 22:10:44,
sem reiniciar o portátil. Nesse momento, o USB continuou sem enumerar.
O [manual UGREEN U716, secção 6.1](https://device.report/m/bef2882ec11e816eec591ebf4310f4afd3ae81598731578ce330f74f33019714_optim.pdf)
indica a desconexão prolongada; também não declara suporte para Linux.
Ainda não se atribui a causa ao kernel, firmware, cabo ou dock. O SSD ficou
com montagem ext4 encerrada e journal abortado após a remoção durante escritas;
ver recuperação e limites em [Discos](BAR-DEVICES-KEEPASS.md#desligar-o-dock-e-recuperar-de-erros).


Mais tarde, os hubs USB, Ethernet e áudio do dock voltaram a enumerar nos buses
9/10. A sequência disponível não permite atribuir a recuperação a um dos testes
em particular nem declarar corrigida a intermitência. A YubiKey foi detetada
ligada diretamente ao portátil. O SSD foi ligado diretamente e montado de novo
como `/dev/sdb2`; permitiu recuperar e verificar por checksum os dados Copilot
para o disco interno. A cópia externa foi preservada.

Às 23:06 o SSD já não estava enumerado. A montagem antiga principal encerrada
pelo kernel foi desmontada depois de confirmar ausência de processos; não se
conseguiu montar novamente o UUID ausente. O bind de saída de projeto continuava
em `shutdown` e não foi forçado nem alterado. A recuperação integral do volume
e a estabilidade do dock continuam pendentes. Não houve `fsck` sobre um volume
montado nem alterações globais de autosuspend.
