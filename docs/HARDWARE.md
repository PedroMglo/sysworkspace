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
