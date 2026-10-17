# Hardware e perfis

ASUS ProArt PX13: AMD Radeon integrada + NVIDIA dedicada, painel 2880×1800.

| Elemento | Comportamento (`original`) |
| --- | --- |
| Painel do portátil (eDP-1) | 2880×1800@60, escala 2, à esquerda do AOC |
| AOC AG456UCZD | 3440×1440@240, escala 1, por descrição (não por conector); refresh com `ecras refresh` |
| Outros monitores | `preferred`, à direita, escala automática |
| Tampa | fechada → só o externo; aberta → painel volta; `Super+P` alterna |
| HDMI | ligado à NVIDIA: o Hyprland só usa a AMD (`AQ_DRM_DEVICES`), por isso fica indisponível; usar USB-C/DP |
| Toque e caneta | ELAN9008, presos ao painel e desligados quando ele se apaga |
| GPU | `env-hyprland` escolhe a AMD; NVIDIA em runtime suspend, `nvidia-run` para offload |
| Driver NVIDIA | só do RPM Fusion (akmod); o repo CUDA serve apenas o toolkit (driver excluído em `repos.override.d`); `nvidia-powerd` ativo |
| Suspensão | `nvidia-s0ix.conf` (s2idle com a NVIDIA) |
| Energia | power-profiles-daemon (tuned desativado) controlado só pelo `perfil`; `performance-run` temporário |
| Teclado PT/US | `Super+Shift+Space`; atalhos de workspace usam códigos físicos |
| Logitech | OpenLogi 0.8.3 (menu radial) e Solaar (`solaar-safe`) |

Os dados dos ecrãs estão em `conf/ecras.lua`. `portable` usa
`preferred/auto` para todos os ecrãs, sem monitores conhecidos nem toque, e
retira números de série do OpenLogi. Workspaces 1–5 ficam no externo, 6–10 no
portátil.

## Diagnóstico da NVIDIA em 17/10/2026

Registo incorporado de `diagnostico/nvidia-ausente`, commit assinado
`267d7ea5f00f2c799022fa1ebf961a447f8ecb35`, sem merge dessa branch.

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

### Continuação da revisão: disponibilidade para jogos e CUDA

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

Próximos testes, mudando uma variável de cada vez e guardando o resultado:

1. **Reset EC com o kernel atual.** Guardar o trabalho e desligar normalmente;
   remover periféricos/dock, manter o carregador nativo ligado. Seguir o
   [procedimento ASUS de reset EC/RTC](https://www.asus.com/support/faq/1050239/):
   botão de energia durante 40 segundos; nos modelos com sequência de 20 segundos,
   libertar após terminar a intermitência descrita pela ASUS. Arrancar e repetir
   a recolha. Este procedimento físico ainda não foi executado nesta revisão.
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

Não se alteraram opções GRUB, BIOS, modo de GPU ou políticas de energia nesta
continuação. Não houve reboot, rescan ou reset PCI adicional.
