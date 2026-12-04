# 01 · Estação e condições de medição

ASUS ProArt PX13 HN7306WV, Fedora Linux 44 x86_64, observado em 21-11-2026 em Lisboa (UTC). Portátil em alimentação AC, bateria a carregar, perfil de plataforma e power-profiles-daemon em performance. O arranque tinha 18 h de tempo de parede, incluindo suspensão. A carga média na primeira consulta era 4,12 / 4,73 / 4,57. As aplicações normais, os containers e os timers continuaram ativos.

| Subsistema | Estado observado | Detalhe experimental |
|---|---|---|
| CPU | AMD Ryzen AI 9 HX 370, 4 Zen 5 + 8 Zen 5c, 24 threads, um nó NUMA. Limite em uso de 2 GHz, ambos os grupos | [Topologia, mitigação TSA, contadores e medições](03-cpu-memory-analysis.md) |
| RAM | 32 GiB LPDDR5 configurados a 7500 MT/s, 30,45 GiB visíveis ao kernel, 15,2 GiB de zram | [PSI, reclaim, fragmentação e latência](03-cpu-memory-analysis.md) |
| Gráficos | Radeon 890M no painel interno, NVIDIA AD107M RTX 4060 Laptop com 8188 MiB reportados, NPU PCI ligada a amdxdna | [CUDA, consumo e PCIe](04-gpu-performance.md) |
| Armazenamento | Micron 2400 NVMe de 1 TB comercial, Btrfs em / e /home, EFI FAT, /boot ext4 | [SMART, espaço e latência](06-storage-network.md) |
| Rede | MediaTek MT7925, driver mt7925e; Proton e Tailscale ativos | [Rotas, DNS, retransmissões e retoma](06-storage-network.md) |
| Kernel e firmware | 7.3.4-200.fc44.x86_64 PREEMPT_DYNAMIC, outros RPM kernel-core instalados 7.3.3 e 7.2.15. UEFI AMI HN7306WV.316 de 18-03-2025, GRUB 2.12, shim 16.1, linux-firmware 20261019. Boot por GRUB observado via bootctl | [Arranque, avisos e integridade](02-health-and-stability.md) |
| Poder e bateria | AC0 online, capacidade da última carga completa 58,416 Wh sobre 73 Wh de projeto (80,0%). Leitura estática do controlador. tuned inativo, asusd e nvidia-powerd ativos | Autonomia por carga e potência de parede exigem medição própria |
| Runtime | systemd 259.10, cgroups v2, Docker 29.10.0, Podman 5.8.9, Flatpak 1.18.4; oito linhas de containers em execução nas duas consultas agregadas Docker/Podman | [Reinícios de Quadlets](02-health-and-stability.md) |
| Integridade | SELinux targeted **Enforcing** na sessão real, firewalld, auditd e systemd-oomd ativos. Secure Boot desativado e lockdown em none. Módulo NVIDIA com signer RPM presente | Uma consulta confinada de getenforce devolveu Disabled, desmentida por sestatus e enforce=1 no host. A sandbox também falhou no acesso NVML. |
| Boot e serviços | 215 linhas de lsmod incluindo cabeçalho; módulos nvme, amdgpu, nvidia, nvidia_drm, nvidia_uvm, mt7925e, amdxdna e snd_hda_intel observados. 54 unidades de serviço de sistema e 41 de utilizador em running na amostra | [Critical chain e unidades em falha](02-health-and-stability.md) |

## Gráficos, apresentação e vídeo

Hyprland 0.57.2 em Wayland, eDP-1 a 2880 × 1800 e 60,001 Hz, escala 2 e VRR desligado. glxinfo via XWayland indicou renderização direta OpenGL 4.6 com RadeonSI/Mesa 26.2.7. O enumerador Vulkan 1.4.341 encontrou RADV 1.4.354, NVIDIA 1.4.357 e llvmpipe. A existência do dispositivo de software no enumerador é compatível com o renderer de hardware observado. PipeWire 1.6.11 e WirePlumber ativos com zero reinícios automáticos contados na sessão.

**Medição de apresentação.** Uma superfície de 16 × 16 píxeis lógicos na camada overlay, sem foco nem entrada, atualizou-se durante 130 ticks por passagem. O instrumento lê os tempos de apresentação concluídos de GDK, exclui os primeiros 12 e os últimos quatro ticks e usa apenas pares consecutivos. Obtiveram-se 114 intervalos em cada uma de três passagens. Mediana **16,667 ms** e p95 **16,671 ms** em todas, máximos de 16,672 / 16,672 / 16,673 ms. Esta cadência caracteriza o compositor com uma superfície pequena e carga leve. Frames de um jogo e latência do teclado ao fotão exigem medições próprias.

```sh
LD_PRELOAD=/usr/lib64/libgtk4-layer-shell.so.0 timeout 9 python3 scripts/benchmarks/wayland-presentation.py
```

**Descodificação verificada.** VA-API na Radeon disponibilizou VLD H.264 High, HEVC Main, VP9 e AV1. O FFmpeg 8.1.3 descodificou os mesmos 60 frames H.264 por CPU e VA-API; ambas as sequências NV12 tiveram SHA-256 `fb9b5d4667b1ec30772e41d3f3e01292cb4db76801826cfa0a140d50f9f50884` das linhas framemd5 unidas por LF sem LF final. A cópia do resultado de VA-API para a RAM permite comparação byte a byte. Esta prova cobre H.264 no host.

```sh
# Usar um diretório temporário privado em tmpfs.
ffmpeg -f lavfi -i testsrc2=size=640x360:rate=30 -frames:v 60 -c:v libx264 -threads 2 -preset veryfast sample.mkv
ffmpeg -i sample.mkv -vf format=nv12 -f framemd5 software.txt
ffmpeg -hwaccel vaapi -hwaccel_device /dev/dri/renderD128 -hwaccel_output_format vaapi \
  -i sample.mkv -vf hwdownload,format=nv12 -f framemd5 hardware.txt
diff -u <(rg -v '^#' software.txt) <(rg -v '^#' hardware.txt)
```

Flatpak enumerou 15 aplicações, runtimes Freedesktop 25.08 e 26.08, extensões VA-API e codecs. O seletor escolheu nvidia-620-70-06, correspondente ao módulo carregado, e as extensões instaladas incluem também a versão anterior. Nas permissões efetivas, seis aplicações têm devices=all; VLC e Pika Backup têm acesso host e Podman Desktop e Obsidian têm home. Estes acessos merecem revisão por função. Nenhuma falha de seleção ficou demonstrada. A descodificação dentro de cada sandbox e a utilização do decoder por cada player ficam em aberto.

## Recolha e reprodução

```sh
cat /etc/fedora-release
uname -rv
lscpu
lsblk -o NAME,SIZE,TYPE,FSTYPE,MODEL
lspci -nnk
rpm -q grub2-efi-x64 shim-x64 systemd linux-firmware mesa-dri-drivers akmod-nvidia hyprland
bootctl status --no-pager
lsmod
getenforce
sestatus
mokutil --sb-state
systemd-analyze time
systemd-analyze critical-chain graphical.target
hyprctl monitors -j | jq 'map({name,width,height,refreshRate,scale,vrr})'
glxinfo -B
vulkaninfo --summary
vainfo
flatpak --gl-drivers
flatpak list --app --columns=application,runtime
```

O sysworkspace conserva os manifestos de pacotes, sistema, ferramentas e HOME, com plan/apply e rollback próprios. O grafo existente apontou para os gestores workstation.py e manage.py; a documentação de operações confirmou as transações. Esta auditoria entrega ferramentas invocadas individualmente e relatórios na convenção docs/reports, sem registar nova configuração desejada. [Gestão declarativa e recuperação](../../WORKSTATION.md)
