#!/bin/bash
# Passos do utilizador depois de "manage.py apply": compila os plugins do Hyprland,
# copia os wallpapers, prepara o Dolphin e recarrega o systemd do utilizador. Não usa sudo.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)

echo "== plugins Hyprland: hypr-desktop + hyprbars (precisa de rede para o hyprbars)"
"$HOME/.local/bin/hypr-plugins-build" --force
ls -1 "$HOME"/.local/lib/hyprland/*.so 2>/dev/null || echo "AVISO: nenhum plugin compilado (ver mensagens acima)"

echo "== wallpapers -> ~/Pictures/Wallpapers (não substitui existentes)"
mkdir -p "$HOME/Pictures/Wallpapers"
cp -n "$ROOT"/assets/wallpapers/*.jpg "$HOME/Pictures/Wallpapers/"

mkdir -p "$HOME/Documents/Rede"

echo "== Dolphin: vista Detalhes e locais (ficheiros preparar)"
"$HOME/.local/bin/ficheiros" preparar
kbuildsycoca6 >/dev/null 2>&1 || true
systemctl --user daemon-reload
echo "OK. Termina a sessão e escolhe \"Hyprland (uwsm-managed)\" no ecrã de login."
