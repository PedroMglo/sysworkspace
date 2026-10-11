# Hardware e perfis

ASUS ProArt PX13: AMD Radeon integrada + NVIDIA dedicada, painel 2880×1800.

| Elemento | Comportamento (`original`) |
| --- | --- |
| Painel do portátil (eDP-1) | 2880×1800@60, escala 2, à esquerda do AOC |
| AOC AG456UCZD | 3440×1440@240, escala 1, por descrição (não por conector) |
| Tampa | fechada → só o externo; aberta → painel volta; `Super+P` alterna |
| GPU | `env-hyprland` escolhe a AMD; NVIDIA em runtime suspend, `nvidia-run` para offload |
| Suspensão | `nvidia-s0ix.conf` (s2idle com a NVIDIA) |
| Energia | power-profiles-daemon (tuned desativado), `performance-run` temporário |
| Teclado PT/US | `Super+Shift+Space`; atalhos de workspace usam códigos físicos |
| Logitech | OpenLogi 0.8.3 (menu radial) e Solaar (`solaar-safe`) |

`portable` usa `preferred/auto` para todos os ecrãs e retira números de série
do OpenLogi. Workspaces 1–5 ficam no externo, 6–10 no portátil.
