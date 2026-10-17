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

Os dados do hardware estão só em `conf/ecras.lua`. `portable` usa
`preferred/auto` para todos os ecrãs, sem monitores conhecidos nem toque, e
retira números de série do OpenLogi. Workspaces 1–5 ficam no externo, 6–10 no
portátil.

## Diagnóstico da NVIDIA em 17/10/2026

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
