# IA na barra: sessões, quotas e modelos locais

O plugin `IAStatus` acrescenta `iaStatus` à esquerda da barra DMS, depois dos
workspaces. Abrir o painel consulta metadados; os botões Abrir/Retomar, Nova
sessão e Conversar abrem ou focam a aplicação de interação. Definições mostra
informação e ações dentro do painel; os ficheiros de configuração abrem no
editor gráfico, as pastas no gestor de ficheiros e as páginas de consumo no
browser.

## Navegação e contagens

O painel usa separadores com sublinhado, contagens no cabeçalho e ações de
28 px. Na vista de sessões, filtros e pesquisa partilham uma linha; cada sessão
ocupa 78 px, com modelo, agentes, projeto e estado. Carregar na linha ou nos
três pontos abre os detalhes; Abrir/Retomar mantém-se uma ação explícita.
Interromper, arquivar e definições têm ícones com descrições ao passar o rato.
As listas longas têm uma barra de deslocamento discreta e arrastável.
A altura da vista de sessões acompanha a lista, até ao limite de 650 px;
pesquisas e grupos recolhidos deixam de produzir um painel quase vazio.

A árvore agrupa por provider e liga os subagentes à sessão principal. Os filtros
Todas, Ativas, Guardadas e Arquivadas combinam-se com a pesquisa por nome, ID,
projeto ou modelo. A pesquisa conserva os antepassados de um resultado e expande
o caminho, incluindo providers recolhidos. O histórico local não tem um limite
artificial de 100/120 entradas.
Os grupos e subárvores podem ser recolhidos. A atualização preserva a posição
e os delegados das sessões para manter os cliques durante a monitorização.

Codex usa o índice SQLite em modo de leitura e o daemon já existente. Os estados
ativo, à espera, aprovação/input pendente e guardado vêm da API. As relações
`thread_spawn_edges` permitem contar descendentes, incluindo níveis aninhados;
agentes abertos incluem os que aguardam input. O total registado inclui os
agentes guardados da árvore. Processos TUI e daemon não são contados duas vezes.

Copilot combina o índice de sessões com os metadados `workspace.yaml` de versões
anteriores. Tokens de entrada/saída e identidades de agente registadas vêm de
`assistant_usage_events`. Claude combina agentes publicados pela CLI, índices
de projetos e nomes UUID de ficheiros guardados, sem abrir as transcrições.
Quando falta o índice, usa um nome genérico para a sessão detetada pelo ficheiro.
As métricas da linha de estado completam o modelo, projeto, contexto e tokens.
Outras CLIs instaladas têm deteção por processo; interfaces sem informação de
subagentes mostram `≥` e a limitação, em vez de uma contagem exata inventada.
As contagens referem-se aos registos e clientes observáveis nesta estação.

## Consumo por provider

- **Codex:** `account/rateLimits/read` no socket Unix WebSocket do daemon
  autenticado. Cada janela usa a duração e renovação publicadas pelo servidor;
  não se assume que os campos primary/secondary representam sempre 5 h/7 dias.
  O bloqueio da utilização incluída só é indicado quando o servidor o publica.
- **Copilot:** `gh api --hostname github.com copilot_internal/user`, com a conta
  que o GitHub CLI já tem autenticada. A conta aparece no painel. Créditos IA e
  pedidos premium são identificados pelos campos publicados, incluindo saldo,
  renovação e autorização de utilização adicional. Este endpoint interno pode
  mudar; uma recusa mantém o último valor marcado como desatualizado e o botão
  Consumo da conta continua disponível. Não se extraem tokens da CLI/editor.
- **Claude:** o fragmento `domains/automation/home/.claude/settings.json` gere apenas `statusLine`.
  O comando `ia-barra claude-status` recebe o payload oficial, guarda uma seleção
  de metadados e imprime uma linha de estado curta. As quotas aparecem após a
  primeira atualização do Claude Code. Uma amostra com mais de 10 minutos fica
  marcada como desatualizada. As restantes preferências permanecem locais.
  Numa conta com uma linha de estado personalizada, integrar o comando antes de
  aplicar o fragmento, para preservar a apresentação anterior.

Quotas têm cache de dois minutos e data de atualização própria. Atualizar pede
uma consulta nova; falhas preservam o último sucesso marcado como desatualizado.
A partir de 85% utilizado, o indicador chama a atenção. Um saldo incluído perto
do fim pode coexistir com utilização adicional autorizada pela conta.
As janelas de consumo surgem lado a lado, com percentagem, barra e renovação.
Os detalhes do provider incluem a conta e as notas da origem. Providers não
instalados ficam no grupo Outros providers, que pode ser expandido. O aviso de
quota no rodapé abre a vista de providers.

## Estados locais e ações

A vista de modelos distingue sessões detetadas, residência na RAM/GPU e modelos
só em disco, com filtros próprios. Nomes alternativos com o mesmo digest ficam
juntos e ocupam uma única entrada nas contagens de ficheiros/memória. Mostra RAM
livre da máquina, espaço dos modelos, memória dos modelos e a parte na GPU.
Os filtros mostram as contagens de cada estado. As linhas de 84 px mantêm
Conversar/Abrir, Preparar/Libertar e os detalhes acessíveis sem cartões de
resumo repetidos. Nos detalhes, os campos usam pares de nome/valor e as ações
de retenção permanecem junto à gestão de memória.

Clientes `ollama run` e agentes Codex que publiquem `modelProvider=ollama` são
associados ao modelo. Uma sessão aberta pode aguardar input com o modelo fora
da memória. `/api/ps` publica residência; não é um indicador de geração em
curso. Aplicações que não publiquem a associação podem usar o motor sem surgir
na contagem de sessões detetadas.

Conversar usa o modelo já instalado e foca uma conversa local identificável ou
abre `ollama run` num terminal. Preparar na memória aquece o modelo, sem efetuar
um download; Detalhes e opções permite escolher 5/10/30 minutos ou uma hora de
retenção. Libertar memória fecha primeiro os painéis de conversa `ollama run`
associados ao modelo (incluindo os seus nomes alternativos) e preserva os
ficheiros. Outros separadores ou painéis da mesma janela permanecem abertos;
o último painel fechado encerra o respetivo terminal. A identificação cruza o
TTY, a ascendência do processo, o PID/arranque do cliente e o socket do terminal.
Se não conseguir identificar um terminal, a operação explica o problema antes
de descarregar o modelo da memória. A expiração automática da retenção mantém
as conversas abertas. A ação confirma o estado por
`/api/ps`, incluindo a libertação assíncrona. Modelos de embeddings usam
`/api/embed` e apresentam a sua finalidade, sem botão de conversa.

Interromper/Arquivar/Restaurar e libertar/parar o motor pedem confirmação no
painel. Antes de agir, o helper volta a validar a identidade/estado; interrupções
por processo verificam PID e instante de arranque. O Codex interrompe só o turno
selecionado, sem carregar os itens da conversa. Não se arquiva trabalho ativo.

## Aplicação e diagnóstico

As fontes são `domains/desktop/home/.local/bin/ia-barra`, o plugin em
`domains/desktop/home/.config/DankMaterialShell/plugins/IAStatus/`, as preferências DMS e o
fragmento Claude; estão declaradas em `manifests/files.json`. O helper usa só a
biblioteca padrão de Python. Rever/aplicar o âmbito HOME pelos mecanismos de
backup/rollback existentes, preservando os restantes widgets e preferências da
sessão ativa.

Neste DMS/Quickshell, um reload isolado do plugin chegou a devolver sucesso
mantendo uma versão anterior do componente. Depois de aplicar, confirmar a
versão IPC; se necessário reiniciar apenas `dms.service`:

```sh
systemctl --user restart dms.service
dms ipc call ia-barra status
dms ipc call ia-barra open
dms ipc call ia-barra view sessions
dms ipc call ia-barra filter archived ''
```

A versão de interface atual é 10. `click NOME`, `activate AÇÃO PROVIDER
ID`, `confirm` e `cancel` permitem verificar os controlos pela mesma lógica da
interface. O inventário abre o socket Codex existente, valida tipo/dono/peer UID
e não arranca um servidor novo. Ollama usa apenas `127.0.0.1:11434`, sem proxies.

Conversas, transcrições, chaves e perfis autenticados não são copiados para o
repositório. Os caches de métricas em `$XDG_CACHE_HOME/ia-barra` (por omissão
`~/.cache/ia-barra`) usam ficheiros `0600` e ficam locais. Não há exportação OTel,
interceção de tráfego nem recolha de prompts/respostas.

O painel usa inglês por preferência do utilizador. `Ctrl+F` abre a pesquisa;
`Esc` cancela primeiro a confirmação, volta dos detalhes, limpa a pesquisa ou
fecha o painel, por essa ordem. A confirmação põe o foco em Cancel. Tab e Enter
também permitem chegar ao botão de fechar. O estado vazio de modelos tem uma
ação Show all models e altura proporcional ao conteúdo. Mensagens de sucesso
expiram ao fim de oito segundos e ao reabrir o painel; erros e operações em
curso permanecem visíveis. A residência atual vem sempre do inventário.

## Custo e informação indisponível

As capacidades dos modelos são guardadas por digest durante 24 horas; nomes
alternativos partilham a consulta. Uma substituição do digest invalida a entrada,
e modelos removidos saem do cache. Uma falha de capacidades aparece como
desconhecida e é repetida após 30 segundos. A lista de modelos e a residência
RAM/GPU continuam a ser consultadas em cada atualização. O cache não contém
conversas e uma falha de escrita não impede a consulta do motor.

Motor inacessível significa tamanho e memória desconhecidos (`—`), enquanto
um motor acessível sem modelos apresenta zero. O tamanho em modelos é a soma
lógica por digest; ficheiros partilhados entre modelos distintos podem reduzir
o espaço físico ocupado. RAM disponível vem de `MemAvailable` e inclui memória
que o kernel pode recuperar.

A contagem de agentes propaga cada registo pelos antepassados, sem comparar
cada sessão com todo o histórico. O QML conserva a árvore quando os metadados
não mudaram. A pesquisa abre temporariamente os providers recolhidos; ao limpar
a pesquisa, recupera o estado escolhido pelo utilizador.

`python3 scripts/bench_ai_panel.py` mede árvores sintéticas de 1 000, 5 000 e
10 000 sessões. `--helper CAMINHO` permite comparar versões e `--live` consulta
a estação com um cache temporário, emitindo só métricas agregadas. A CPU inclui
os subprocessos aguardados pelo helper; o RSS é o residente do processo Python,
sem somar o motor Ollama nem a shell. Ver a [revisão de 17/10/2026](reviews/2026-10-17-desktop.md)
para condições, variabilidade e resultados.

Referências: [Codex App Server](https://learn.chatgpt.com/docs/app-server),
[statusLine do Claude](https://code.claude.com/docs/en/statusline),
[GitHub CLI API](https://cli.github.com/manual/gh_api),
[limites Copilot](https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/usage-limits),
[Ollama ps](https://docs.ollama.com/api/ps),
[Ollama generate](https://docs.ollama.com/api/generate) e
[Ollama embed](https://docs.ollama.com/api/embed).
