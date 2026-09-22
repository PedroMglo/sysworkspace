# Estado de validação

O ambiente exportado foi usado na sessão real em Fedora 44 / Hyprland 0.56.2.
A avaliação de tiling e as limitações conhecidas estão em
[TILING-VALIDATION](../home/.config/hypr/TILING-VALIDATION.md). Os screenshots,
logs, títulos de janelas e dados das aplicações ficaram apenas no computador.

O utilizador confirmou arrasto pelo rato e menu OpenLogi junto ao ponteiro sem
reorganizar janelas. Logout/login foi explicitamente adiado.

Validações do repositório:

- JSON/TOML/Python, manifesto, templates de HOME e hashes de assets.
- Instalação completa em HOME temporário, segunda aplicação sem alterações.
- Rollback de conteúdo, permissões e links, mantendo ficheiros não geridos.
- Recusa de sobrescrever edições posteriores e caminhos que escapem por symlinks.
- Recuperação após falha de escrita simulada.
- Perfil portátil sem regras que desliguem saídas do hardware original.
- Ambos os perfis instalados em HOME temporário passaram no `Hyprland
  --verify-config` real (`config ok`), com os caminhos já convertidos.
- Scanner adicional de segredos antes de publicar.

Limites: estes testes não são uma reinstalação real de Fedora. Não foi formatado
o computador, feito logout, substituída a sessão ativa ou instalado o manifesto
de pacotes sobre um sistema limpo. A receita nova de compilação Aquamarine exige
um ensaio integral com as dependências de build; o patch e a biblioteca anterior
já tinham ensaios isolados, distintos desta receita.

Após restauração numa máquina real, verificar:

```sh
hyprctl configerrors
hyprctl monitors all
systemctl --user status dms hypr-overview
systemctl --user --failed
journalctl --user -b -p warning
```

Testar login, aplicações, 1–6 janelas, drag/resize, groups, PiP, floating/fullscreen,
overview, clipboard, bloqueio/desbloqueio, captura/gravação e partilha por portal.
Hotplug e suspensão devem ser ensaiados quando não houver trabalho por guardar.
