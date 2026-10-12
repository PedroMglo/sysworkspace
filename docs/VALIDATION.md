# Validação

Automático (`check.py` + `unittest`, também no CI):

- JSON/TOML/Python válidos; nenhum `/home/pmglo` em `home/`, `profiles/`, `system/`.
- Todos os ficheiros dos manifestos existem; hashes dos assets em `manifests/assets.json`.
- Instalação completa num HOME temporário, idempotente, com rollback de conteúdo,
  permissões e links; recusa de symlinks em ancestrais e de backups corrompidos.
- Perfil portable sem o AOC, sem modo fixo do painel, sem toque/caneta e sem números de série.
- `atalhos` (`tests/test_atalhos.py`): categorias e subgrupos, binds em várias
  linhas, atalhos sem descrição, repetidos ou fora de categoria; a config real
  passa `--verificar` sem problemas.
- `ecras` (`tests/test_ecras.py`, Hyprland simulado): estado, modos com
  confirmação, reversão sem resposta ou com timeout, refresh e aviso de HDMI.
- `perfil` (`tests/test_perfil.py`, energia/DMS/Hyprland simulados): energia de
  cada perfil, reload só quando o aspeto muda, DND e inibição na Apresentação,
  `arrancar` termina a Apresentação e desiste se o DMS não responder.
- `system.py`: fontes presentes, modos válidos, `@USER@` substituído, grupo
  `yubikey` nunca aplicado por defeito, transação com sha256 e sem conteúdos no
  `--dry-run`, ações previstas (`RUN`/`ok`/`MAYBE`) e restarts só com `watch`.
- `system_root.py` (`tests/test_system_root.py`, raiz e `systemctl`/`semodule`
  simulados): aplicar, repetir sem alterações e desfazer (conteúdo, modo,
  dono, symlinks, pastas criadas); falha a meio dos ficheiros e das ações;
  preflight que não toca em nada; SIGTERM; `kill -9` simulado seguido de
  `recover`; lock; ficheiros editados depois (`mantido` / `--force`); módulo
  SELinux novo, anterior (reposto do `semodule -E`) e inalterado; unidades
  `masked` e paradas repostas; recusa sem root.
- `protonvpn-app-session` (`tests/test_protonvpn_session.py`, app simulada):
  cada correção aplica-se e falha sozinha quando o alvo muda; `--check` e
  códigos de saída; notificação só para reconexão; `status.json` atómico.
- `solaar-safe` (`tests/test_solaar_safe.py`): agente reposto ao sair, com
  erro e com SIGTERM; não repõe no logout; Solaar já aberto; agente que não
  para ou não volta.
- `rede` (`tests/test_rede.py`, sistema simulado): comandos ausentes, sem
  permissão, com timeout ou com JSON inválido dão ❔ e nunca ✅; o netmap com
  falha root, sem `status.json` ou com mais de 15 min não é usado; regras
  5190/5200 com tabela, marca ou seletores errados, duplicadas ou com uma regra
  anterior que apanha a marca não passam; as constantes coincidem com o
  `proton-tailscale-routing`; fugas IPv4/IPv6/DNS e do controlo da Tailscale
  testadas por `ip route get`; o veredicto das portas segue a ordem do
  firewalld e só diz "bloqueado" com regra; o fingerprint deteta allowlists
  e mudanças de zona das interfaces da VPN, ignora contadores, handles e
  conjuntos dinâmicos e não trata VPN desligada nem fontes em falta como
  alteração; `netmap-dump` sem root regista a falha em vez de a gravar como dados.
- `desktop-doctor` (`tests/test_desktop_doctor.py`, `/proc`, `/sys` e HOME
  simulados): fontes ausentes, com timeout ou JSON inválido dão ❔; sessão
  desatualizada e binários substituídos; plugins por compilar/carregar;
  componentes não instalados, sem programa, falhados ou a reiniciar; ambiente
  dos portais; GPU do Hyprland por `AQ_DRM_DEVICES` ou pelo card aberto; NVIDIA
  acordada por um monitor de GPU vs. handle do Hyprland; dependências de
  atalhos (incluindo `sh -c`, pipes e `wezterm start --`); drift de conteúdo,
  permissões e ausência; crashes antes/durante a sessão; JSON sem títulos de
  janelas e cache 0600; baseline e comparação com relógio simulado;
  transação de sistema interrompida/desfeita; estado da Proton (degradada,
  atualizada desde o arranque, versão não testada); unidade opcional saltada
  por condição; plugins desligados em `plugins.off`.
- `manage.py`: entradas `json_keys` com os mesmos valores mas outra formatação
  (o DMS grava sem newline final) não contam como alteração.

Verificado no sistema real (11-10-2026): `manage.py capture` e `system.py plan`
sem diferenças face ao repositório; `packages.py --locked --optional` resolve
todas as versões; gitleaks sem fugas.

Não validado: reinstalação completa num Fedora limpo.

Após restaurar:

```sh
desktop-doctor          # sessão, plugins, componentes, portais, GPU/NVIDIA, drift, crashes
rede
journalctl -b -p warning --no-pager | tail -50
```

Medir antes/depois de uma alteração de desempenho (mesma sessão, mesmo perfil
de energia e monitores, sem atualizar componentes entre medições):

```sh
desktop-doctor baseline 60   # antes
desktop-doctor baseline 60   # depois
desktop-doctor comparar
```

Vista geral e Alt+Tab com muitas janelas (abre janelas GTK de teste em
workspaces que não estão à vista e fecha-as no fim):

```sh
scripts/bench-spatial.py 10 30 60                  # vista fechada; não mexe no ecrã
scripts/bench-spatial.py --abrir --ecra /tmp/b 30  # abre a vista e o Alt+Tab (~30 s)
```

Esperado: `falhas_captura` = 0 e `previews_recriados` = 0 com a vista fechada;
`selecao_visivel` = true. Medido a 12-10-2026 (2 ecrãs; antes → depois):

| | 30 janelas | 60 janelas |
|---|---|---|
| Vista fechada: previews | 66 → 3 | 126 → 3 |
| Vista fechada: CPU com 20 mudanças | 8 % → 1 % | 16 % → 1 % |
| Vista aberta: CPU | 166 % → 19 % | 164 % → 25 % |
| Alt+Tab: células / CPU | 66 / 160 % → 12 / 6 % | – → 11 / 7 % |

Os 160 % vinham de capturas de janelas sem área, repetidas sem pausa.

Perfis de energia (APU, `power1_input` do hwmon `amdgpu`, 12-10-2026, em
repouso / 4 núcleos em carga): Equilibrado 12,6 / 56,4 W; Autonomia
13,5 / 23,4 W. Em repouso a diferença está no ruído; o limite em carga é o
que muda.
