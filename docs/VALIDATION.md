# Validação

## Revisão independente de 17 de outubro de 2026

Resultados, medições antes/depois, commits, aplicação e pendências em
[revisão do desktop](reviews/2026-10-17-desktop.md). As amostras agregadas e o
benchmark reproduzível acompanham o relatório; capturas e inventários privados
permanecem locais.

## Verificação local de 17/10/2026: workspaces vazios

- 13 testes Lua exercitam a política dinâmica, incluindo fecho, movimento e
  minimização da última janela, reutilização da reserva, atalhos diretos,
  vários monitores, hotplug, eventos em rajada e remoção explícita.
- `check.py`, sintaxe Lua, Ruff e os 361 testes do repositório passaram.
- Na sessão, 12 chamadas consecutivas a `spatial.add()` devolveram o mesmo ID.
  Uma janela temporária no vazio originou exatamente uma reserva nova. Depois
  de fechar essa janela, o seu workspace foi recolhido automaticamente.
- As duas janelas anteriores permaneceram no workspace original. A configuração
  ficou sem erros e apenas um workspace vazio ficou persistente.
- Fontes aplicadas pelo gestor HOME com backup/rollback; a lista antiga de
  workspaces fixos foi preservada localmente e deixou de ser lida.

## Verificação local de 17/10/2026: área de minimizadas

- Super isolado removido a pedido; Super+Tab mantém a vista de workspaces.
- Dez testes de lógica Lua simulam envio, recuperação, destino no monitor
  atual, recuperação de todas, janelas inexistentes/fixadas e clique fora.
  Os oito testes da cábula passaram; 134 binds, sem problemas de documentação.
- Na sessão, teclas virtuais verificaram Super+H fora/dentro da área,
  Super+Shift+H, Esc, recuperação da última janela e de todas as janelas.
  Super isolado não abriu a vista geral.
- Clique fora das janelas saiu sem recuperar nenhuma. O plugin consome a
  pressão e a libertação desse clique para não ativar uma janela por baixo.
  A lógica preserva cliques nas janelas e respetivas barras de título.
- Alt+Tab dentro da área manteve as janelas minimizadas e limitou a lista a
  essa área. Esc da vista geral continuou a fechar essa vista, mesmo quando
  a área de minimizadas estava aberta por baixo.
- O utilizador confirmou no teclado/rato físico que entrar, sair e recuperar
  pelos novos controlos funcionam bem. Confirmou também que clicar numa janela
  minimizada no dock a recupera para o workspace atual. As janelas usadas para a verificação
  foram temporárias; as janelas anteriores e o workspace com foco foram repostos.
- A área não tem botões nem painel acrescentados; o rato usa o dock existente
  e o clique fora das janelas. O comportamento está em `conf/minimized.lua`
  e no plugin local `hypr-desktop` 1.2, compilado e carregado na sessão.

## Verificação local de 17/10/2026: cábula e barra

- `check.py`, `ruff check domains/desktop/home/.local/bin/atalhos` e os oito testes de
  `test_atalhos.py` passaram. O verificador de atalhos identificou 134 binds,
  sem problemas. O plano limitado aos ficheiros desta alteração terminou sem drift.
- Inspeção visual da cábula confirmou duas colunas e descrições completas,
  com altura adaptável e sem reticências. O mesmo conteúdo gera o Markdown.
- O bind inicial de Super isolado com `hl.dsp.global` não abria a vista:
  o dispatcher propagava só a libertação e o `GlobalShortcut` do spatial
  escutava `onPressed`. Corrigido para chamar `overview.toggle` por IPC.
  Teclado virtual temporário confirmou Super esquerdo/direito a abrir e fechar
  apenas na libertação, Super+F1 a abrir a cábula sem abrir a vista, e Super+Tab
  a abrir a vista. O utilizador confirmou também no teclado físico: abre e fecha.
  O dispositivo virtual foi removido no fim da verificação.
  Referência: [dispatcher global do Hyprland 0.56.2](https://github.com/hyprwm/Hyprland/blob/v0.56.2/src/config/shared/actions/ConfigActions.cpp#L1620).
- Uma notificação de teste aumentou o indicador de pendentes e manteve a
  atividade `home` com o relógio. O aviso de teste foi removido; as notificações
  anteriores foram preservadas.
- Abriram e fecharam corretamente os painéis `home` (calendário e informação),
  `notificationcenter`, `weather`, `controlcenter`, `launcher` e `wallpaper`.
  Não havia fonte MPRIS ativa: o painel `media` devolveu corretamente
  `DANK_ISLAND_ACTIVITY_UNAVAILABLE`, e os comandos de reprodução não foram
  exercitados. A abertura dos painéis não valida serviços externos ou todas
  as ações de aplicações ligadas.

## Verificações automáticas

Automático (`check.py` + `unittest`, também no CI):

- JSON/TOML/Python válidos; nenhum `/home/pmglo` em `home/`, `profiles/`, `system/`.
- Todos os ficheiros dos manifestos existem; hashes dos assets em `manifests/assets.json`.
- `dms-session-local` e auditoria de definições: patches exatos/idempotentes,
  cópia de cache que acompanha todo o pacote, classificação de todas as entradas,
  erros de loaders/limites e exclusão de conteúdos privados. Quando há Quickshell,
  teste Qt offscreen reproduz a falha de reativação e verifica a correção.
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
  acordada por um monitor de GPU vs. handle do Hyprland; expectativas de
  hardware por modelo DMI (GPU ausente, suspensa ou sem driver; PCI/configuração
  ilegíveis dão desconhecido); recolha `desktop-doctor gpu` sem processos/cache;
  dependências de atalhos (incluindo `sh -c`, pipes e `wezterm start --`); drift de conteúdo,
  permissões e ausência; crashes antes/durante a sessão; JSON sem títulos de
  janelas e cache 0600; baseline e comparação com relógio simulado;
  transação de sistema interrompida/desfeita; estado da Proton (degradada,
  atualizada desde o arranque, versão não testada); unidade opcional saltada
  por condição; plugins desligados em `plugins.off`.
- `screenrec` (`tests/test_screenrec.py`, systemd, slurp, vainfo e sysfs
  simulados): escolha do codificador (iGPU, nunca NVIDIA, AV1, software,
  forçado), clique num ecrã com escala vs. área arrastada, Esc, unidade
  transitória e estado, segunda gravação recusada, lock, falha ao arrancar,
  som com o monitor do sink, estado perdido ou de outra invocação, notificação
  final e ficheiro vazio removido.
- `packages.py` (`tests/test_packages.py`): manifesto coerente, todos os
  comandos dos atalhos, lançadores e wrappers com pacote declarado, grupos (o
  `desktop-base` sem repos opcionais), `--locked`, `compat` e plano Flatpak.
- `projeto` (`tests/test_projeto.py`, systemd, WezTerm e Hyprland simulados):
  config de exemplo válida, erros de config com motivo (também no JSON do
  lançador), `.envrc` por `direnv exec`, log e resultado de uma ação real,
  ação duplicada recusada, sessão existente focada ou nova aberta, entradas do
  fzf e `init` com as pastas de `~/_projects`.
- `manage.py`: entradas `json_keys` com os mesmos valores mas outra formatação
  (o DMS grava sem newline final) não contam como alteração; `ini_keys` junta
  só as chaves geridas, mantém o resto do rc e captura só essas chaves.
- `ficheiros` (`tests/test_ficheiros.py`, ferramentas reais quando existem):
  nomes livres e ordem natural, conversões de imagem/JSON reais, menus ↔
  ações (executáveis, registados no manifesto), template matugen que o DMS
  aceita, `preparar` idempotente sem estragar a vista escolhida, pesquisa com
  ripgrep, terminal pelo shebang, ações por tipo MIME e fzf do Yazi, config do
  Yazi válida.

Verificado no sistema real (11-10-2026): `manage.py capture` e `system.py plan`
sem diferenças face ao repositório; `packages.py --locked --optional` resolve
todas as versões; gitleaks sem fugas.

Auditoria live do DMS em 17-10-2026: 612 entradas, 42 páginas, duas correções e
677 valores sintéticos de persistência. Evidência e limites por opção em
[DMS-SETTINGS](DMS-SETTINGS.md).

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

Teclado, pesquisa e preferências da vista, sem teclado virtual (abre a vista):

```sh
q() { qs -c spatial ipc call overview "$@"; }
q preferencias                       # valores efetivos (movimentoReduzidoEfetivo segue o DMS)
q pref cantoAtraso 200; q pref cantoAtraso 0
q procurar "wez"; q tecla Down; q tecla Escape   # query/results/resIndex
q tecla Tab; q tecla Shift+F10; q tecla Down; q tecla Escape   # kb e menu
q tecla Escape                       # fecha a vista
```

Esperado: `results` com as janelas que correspondem; `kb` com a janela escolhida e
`menu` com a entrada atual. Para testar Shift+←/→ e Del usar uma janela descartável
(`zenity --info --title spatial-teste &`); remover depois o workspace vazio criado
(`hyprctl repl 'return spatial.remove(N)'`).

Perfis de energia (APU, `power1_input` do hwmon `amdgpu`, 12-10-2026, em
repouso / 4 núcleos em carga): Equilibrado 12,6 / 56,4 W; Autonomia
13,5 / 23,4 W. Em repouso a diferença está no ruído; o limite em carga é o
que muda.

## Verificação local de 17/10/2026: IA na barra

- `check.py`, Ruff completo dos dois ficheiros Python afetados e Bandit passaram.
  A suite completa terminou com 393 testes; 32 cobrem o helper IA e a árvore.
- Inventário nativo encontrou mais de 1500 registos locais; o teste isolado
  confirma 250 entradas Codex, incluindo 125 arquivadas, sem o limite anterior.
  A árvore preserva antepassados nas pesquisas e termina perante ciclos.
- As quotas Codex e Copilot foram consultadas pelas ferramentas autenticadas,
  sem extrair tokens. Testes distinguem créditos IA de pedidos premium,
  respeitam as janelas publicadas e preservam valores antigos como desatualizados.
  A integração Claude foi testada com payload oficial simulado e ficheiros `0600`;
  não havia uma sessão Claude ativa para confirmar quotas reais nesta máquina.
- Pelo controlador do próprio widget, o sinal do botão de detalhes abriu o
  painel do modelo; preparar `qwen3:0.6b` alterou a contagem de memória de 0 para
  1 e mostrou memória/GPU. Libertar pediu confirmação. `qwen3-embedding:0.6b`
  também entrou/saiu da memória; a confirmação espera a libertação assíncrona.
- Conversar abriu uma sessão Ollama vazia, sem enviar prompts. O inventário
  passou de 4 para 5 sessões/agentes e associou um cliente ao modelo correto.
  A verificação repôs o estado de memória anterior e fechou o terminal de teste.
- A cache de componentes DMS manteve uma versão antiga após reload isolado do
  plugin. Reiniciar só `dms.service` carregou a versão IPC 6, com as novas ações,
  quotas e árvore. A apresentação foi inspecionada na sessão gráfica.
- Arquivo/interrupção e proteção contra PID reutilizado têm testes isolados;
  não se interromperam agentes nem se alterou o arquivo de conversas reais para
  exercitar os controlos. O teste de modelos não valida todos os tamanhos ou
  aplicações locais que possam usar Ollama sem publicar uma associação.

## Verificação local de 17/10/2026: libertar modelo e fechar a conversa

- A ação manual Libertar memória fecha primeiro os painéis das conversas Ollama
  desse modelo, incluindo aliases do mesmo digest. A confirmação informa sobre
  o fecho. A expiração automática da memória continua a preservar as conversas.
- Teste nativo com `qwen3:0.6b`, sem enviar prompts: abriu um terminal temporário
  com a conversa e um segundo painel separado. Libertar memória fechou apenas
  o painel da conversa, confirmou a saída do modelo de `/api/ps` e preservou o
  segundo painel e todos os terminais anteriores. O painel de teste foi removido.
- Nove testes novos verificam a ordem fecho/libertação, aliases, painéis na mesma
  janela, TTY/ascendência, segundo plano, PID reutilizado, GUI reiniciada e falhas
  de fecho/descarga. A suite completa passou com 402 testes (41 do painel IA),
  juntamente com `check.py`, Ruff e Bandit.
- Fontes e helper aplicados com backup; a interface passa a versão IPC 7.

## Verificação local de 17/10/2026: apresentação compacta do painel IA

- Interface IPC 8 aplicada com backup e reinício apenas de `dms.service`.
  Inspeção gráfica dos três separadores, detalhes de sessão/provider/modelo,
  pesquisa vazia e confirmação de libertação. A altura da vista de sessões
  acompanhou a lista e encolheu na pesquisa sem resultados.
- Os sinais dos próprios botões verificaram separadores, filtros de arquivo,
  expansão/recolha da árvore, detalhes, Voltar, Outros providers e filtros
  locais. Parar motor pediu confirmação e Cancelar preservou o serviço.
- Preparar na memória foi acionado nos detalhes de `qwen3:0.6b`, instalado e
  sem clientes. A linha passou a Na RAM/GPU, com memória e contagens atualizadas.
  Libertar pediu confirmação, o cancelamento preservou a residência e a
  confirmação seguinte repôs o estado inicial. Não se abriram conversas.
- Sem erros QML do painel nos logs nativos após a navegação. `check.py` e os
  402 testes existentes passaram; não houve mudanças no helper nem nos dados
  dos providers. Capturas temporárias ficaram fora do repositório.
