# ~/.zshrc — perfil produtivo Fedora/GNOME/Docker/Python/Git/LLM

# ===== PATH =====
export PATH="$HOME/.local/bin:$HOME/bin:$HOME/go/bin:$PATH"

# ===== Defaults =====
export EDITOR="nvim"
export VISUAL="nvim"
export PAGER="less"
export LESS="-R"
export SYSTEMD_PAGER=""

# >>> XDG config layout >>>
# A única fonte para paths de aplicações relocalizáveis.
if [[ -r "$HOME/.config/environment.d/50-config-layout.conf" ]]; then
  set -a
  source "$HOME/.config/environment.d/50-config-layout.conf"
  set +a
fi
unset ATUIN_CONFIG_DIR
# <<< XDG config layout <<<

# ===== Zsh history =====
# Histórico no SSD externo; sem o SSD, não gravar histórico no NVMe.
if [[ "$(/usr/bin/findmnt -n -T /mnt/sdisk-ssd-ext -o UUID 2>/dev/null | /usr/bin/sort -u)" == 0bd426a2-d2f3-4fa1-8e2d-f3db1001a227 ]]; then
  HISTFILE=/mnt/sdisk-ssd-ext/Tesy/shared-records/.zsh_history
else
  HISTFILE=/dev/null
fi
HISTSIZE=100000
SAVEHIST=100000

setopt appendhistory
setopt sharehistory
setopt inc_append_history
setopt extended_history
setopt hist_ignore_dups
setopt hist_reduce_blanks
setopt autocd
setopt interactivecomments
unsetopt correct
unsetopt correctall

# ===== Completions =====
autoload -Uz compinit
compinit

# ===== Ferramentas modernas =====
if command -v fzf >/dev/null 2>&1; then
  # Ctrl-T/Alt-C from fzf; Ctrl-R remains owned by Atuin below.
  eval "$(fzf --zsh)"
  export FZF_CTRL_T_OPTS="--preview 'bat --color=always --style=numbers --line-range=:200 {}'"
fi
command -v starship >/dev/null 2>&1 && eval "$(starship init zsh)"
command -v zoxide   >/dev/null 2>&1 && eval "$(zoxide init zsh)"
command -v atuin    >/dev/null 2>&1 && eval "$(atuin init zsh)"
command -v direnv   >/dev/null 2>&1 && eval "$(direnv hook zsh)"

# ===== fzf =====
export FZF_DEFAULT_COMMAND='fd --type f --hidden --follow --exclude .git --exclude node_modules --exclude .venv'
export FZF_CTRL_T_COMMAND="$FZF_DEFAULT_COMMAND"
export FZF_ALT_C_COMMAND='fd --type d --hidden --follow --exclude .git --exclude node_modules --exclude .venv'

# ===== Aliases base =====
alias c='clear'
alias q='exit'
alias h='history'
alias reload='source ~/.zshrc'
alias path='echo $PATH | tr ":" "\n"'

# ===== ls moderno =====

# ===== Ferramentas modernas =====
alias cat='bat --style=plain --paging=never'
alias catn='bat --style=numbers --paging=never'
alias find='fd'

# ===== Fedora/DNF =====
alias update='sudo dnf upgrade --refresh'
alias install='sudo dnf install'
alias remove='sudo dnf remove'
alias search='dnf search'
alias cleanup='sudo dnf autoremove && sudo dnf clean all'

# ===== Git =====
alias g='git'
alias gs='git status -sb'
alias ga='git add'
alias gaa='git add .'
alias gc='git commit'
alias gcm='git commit -m'
alias gp='git push'
alias gl='git pull'
alias gb='git branch'
alias gco='git checkout'
alias gsw='git switch'
alias gd='git diff'
alias gds='git diff --staged'
alias glog='git log --oneline --graph --decorate --all -n 30'

# ===== Docker =====
alias d='docker'
alias dc='docker compose'
alias dps='docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"'
alias dpsa='docker ps -a --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"'
alias di='docker images'
alias dv='docker volume ls'
alias dn='docker network ls'
alias dcu='docker compose up -d'
alias dcd='docker compose down'
alias dcl='docker compose logs -f --tail=200'
alias dcb='docker compose build'
alias dcp='docker compose ps'
alias dprune='docker system prune -af'
alias dvprune='docker volume prune'

dlogs() {
  docker logs -f --tail="${2:-200}" "$1"
}

dsh() {
  docker exec -it "$1" "${2:-bash}"
}

dstopall() {
  docker stop $(docker ps -q) 2>/dev/null || true
}

drmall() {
  docker rm $(docker ps -aq) 2>/dev/null || true
}

dsize() {
  docker system df
}

dgpu() {
  docker run --rm --gpus all nvidia/cuda:12.6.0-base-ubuntu24.04 nvidia-smi
}

# ===== Python =====
alias py='python3'
alias pip='python3 -m pip'
alias venv='python3 -m venv .venv && source .venv/bin/activate'
alias va='source .venv/bin/activate'
alias ruffcheck='ruff check .'
alias rufffix='ruff check . --fix'
alias rufffmt='ruff format .'

uvnew() {
  uv venv .venv
  source .venv/bin/activate
}

# ===== Projetos =====
alias projects='cd ~/_projects'
alias p='cd ~/_projects'

croot() {
  cd "$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
}

proj() {
  local dir
  dir=$(find "$HOME/_projects" -maxdepth 3 -type d 2>/dev/null | fzf)
  [ -n "$dir" ] && cd "$dir"
}

# ===== LLM/local AI =====
alias gpu='nvidia-smi'
alias gpuloop='watch -n 1 nvidia-smi'
alias ollamaps='ollama ps'
alias ollamalist='ollama list'

# ===== Yazi com cd automático =====
yy() {
  local tmp
  tmp="$(mktemp -t "yazi-cwd.XXXXXX")"
  yazi "$@" --cwd-file="$tmp"
  if [ -f "$tmp" ]; then
    local cwd
    cwd="$(cat "$tmp")"
    [ -n "$cwd" ] && [ "$cwd" != "$PWD" ] && cd "$cwd"
    rm -f "$tmp"
  fi
}

# ===== Info rápida =====
sysinfo() {
  fastfetch
  echo
  free -h
  echo
  df -hT /
  echo
  command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi
}


# ===== Docker performance =====
export DOCKER_BUILDKIT=1
export COMPOSE_DOCKER_CLI_BUILD=1
export BUILDKIT_PROGRESS=plain

# >>> ai-local terminal alias @ >>>
# Prevent zsh from treating ? * [] in @ prompts as filename globs.
alias @='noglob @'
# <<< ai-local terminal alias @ <<<
# bun completions
[ -s "@HOME@/.bun/_bun" ] && source "@HOME@/.bun/_bun"

phtland() {
    local config="${XDG_CONFIG_HOME:-$HOME/.config}/phtland/paths"

    if [[ ! -f "$config" ]]; then
        echo "phtland: ficheiro de configuração não encontrado:"
        echo "  $config"
        return 1
    fi

    case "$1" in
        "")
            echo "🏝️  Pathland"
            echo

            awk -F'|' '
                NF >= 2 {
                    printf "%d. %s\n", NR, $1
                    printf "   %s\n\n", $2
                }
            ' "$config"
            ;;

        -i|--interactive)
            echo "🏝️  Pathland"
            echo

            awk -F'|' '
                NF >= 2 {
                    printf "%d) %s\n", NR, $2
                    printf "   %s\n", $1
                }
            ' "$config"

            echo
            printf "Escolhe um destino: "
            read -r choice

            case "$choice" in
                ''|*[!0-9]*)
                    echo "phtland: escolha inválida"
                    return 1
                    ;;
            esac

            local target_path
            target_path="$(awk -F'|' -v n="$choice" '
                NR == n {
                    print $1
                    exit
                }
            ' "$config")"

            if [[ -z "$target_path" ]]; then
                echo "phtland: esse destino não existe"
                return 1
            fi

            # Permite usar ~ nos paths
            target_path="${target_path/#\~/$HOME}"

            if [[ ! -d "$target_path" ]]; then
                echo "phtland: diretório não encontrado:"
                echo "  $target_path"
                return 1
            fi

            cd -- "$target_path" || return 1

            echo
            echo "→ $PWD"
            ;;

        -h|--help)
            echo "Uso:"
            echo "  phtland       Mostrar destinos"
            echo "  phtland -i    Escolher e entrar num destino"
            ;;

        *)
            echo "phtland: opção desconhecida: $1"
            echo "Usa: phtland -h"
            return 1
            ;;
    esac
}


# ---------------------------------------------------------------------------
# Zoxide
# ---------------------------------------------------------------------------

# Initialized once in Ferramentas modernas above.

# ---------------------------------------------------------------------------
# Atuin
# ---------------------------------------------------------------------------

# Initialized once in Ferramentas modernas above (after fzf, to retain Ctrl-R).

# ---------------------------------------------------------------------------
# Autosuggestions
# ---------------------------------------------------------------------------

[[ -r /usr/share/zsh-autosuggestions/zsh-autosuggestions.zsh ]] && source /usr/share/zsh-autosuggestions/zsh-autosuggestions.zsh

# ---------------------------------------------------------------------------
# Syntax Highlighting
# IMPORTANTE: manter perto do final do .zshrc
# ---------------------------------------------------------------------------

[[ -r /usr/share/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh ]] && source /usr/share/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh

# ---------------------------------------------------------------------------
# Aliases
# ---------------------------------------------------------------------------

alias ll='eza -lah --git --icons=auto --group-directories-first'
alias la='eza -a --icons=auto --group-directories-first'
alias lt='eza --tree --level=2 --icons=auto'
alias cat='bat --paging=never'
alias df='df -h'
alias du='du -h'

# Git
alias gs='git status'
alias ga='git add'
alias gc='git commit'
alias gp='git push'
alias gl='git pull'
alias gd='git diff'
alias gco='git checkout'
alias gb='git branch'

# Docker
alias dps='docker ps'
alias dpa='docker ps -a'
alias di='docker images'
alias dcu='docker compose up'
alias dcd='docker compose down'
alias dcl='docker compose logs -f'

# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------

HISTSIZE=100000
SAVEHIST=100000

setopt HIST_IGNORE_ALL_DUPS
setopt HIST_SAVE_NO_DUPS
setopt SHARE_HISTORY

# The next line updates PATH for the Google Cloud SDK.
if [ -f '@HOME@/google-cloud-sdk/path.zsh.inc' ]; then . '@HOME@/google-cloud-sdk/path.zsh.inc'; fi

# The next line enables shell command completion for gcloud.
if [ -f '@HOME@/google-cloud-sdk/completion.zsh.inc' ]; then . '@HOME@/google-cloud-sdk/completion.zsh.inc'; fi

# fnm
FNM_PATH="@HOME@/.local/share/fnm"
if [ -d "$FNM_PATH" ]; then
  export PATH="$FNM_PATH:$PATH"
  eval "$(fnm env --shell zsh)"
fi
