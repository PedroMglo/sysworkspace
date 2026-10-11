#!/bin/bash
# Passos do utilizador depois de "manage.py apply": compila o módulo GTK hypr-csd,
# copia os wallpapers e recarrega o systemd do utilizador. Não usa sudo.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)

echo "== hypr-csd (botão de fechar em janelas GTK3 sem barra de título)"
out="$HOME/.local/lib/gtk/3.0.0/modules"
mkdir -p "$out"
gcc -O2 -Wall -shared -fPIC -o "$out/libhypr-csd.so" "$HOME/.local/src/hypr-csd/hypr-csd.c" \
    -l:libgtk-3.so.0 -l:libgdk-3.so.0 -l:libgobject-2.0.so.0

echo "== wallpapers -> ~/Pictures/Wallpapers (não substitui existentes)"
mkdir -p "$HOME/Pictures/Wallpapers"
cp -n "$ROOT"/assets/wallpapers/*.jpg "$HOME/Pictures/Wallpapers/"

mkdir -p "$HOME/Documents/Rede"
systemctl --user daemon-reload
echo "OK. Termina a sessão e escolhe \"Hyprland (uwsm-managed)\" no ecrã de login."
