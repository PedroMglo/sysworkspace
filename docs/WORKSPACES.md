# Workspaces dinâmicos

Os workspaces normais desaparecem quando ficam vazios e deixam de estar em uso.
Existe uma única reserva vazia para abrir rapidamente outra aplicação. O «+» da
vista geral e `Super+T` reutilizam esse workspace; `Super+Shift+T` envia a janela
para ele. Quando a reserva recebe uma janela, nasce outra reserva vazia.

Se o workspace onde estás ficar vazio, passa a ser a reserva e o anterior é
libertado. Os restantes vazios são recolhidos pelo Hyprland. A limpeza não
fecha, move nem termina janelas; o comando explícito de remover um workspace
continua a mover as janelas para um vizinho.

A política está em `conf/workspaces.lua`. Reage a eventos de fecho, movimento,
criação e foco, agrupados durante 160 ms para observar o estado final. A regra
geral retira a persistência dos workspaces normais; só a reserva tem uma regra
persistente específica. Os workspaces especiais de minimizadas e do terminal
suspenso mantêm o seu funcionamento.

Em vários monitores, a reserva é global e os IDs continuam a respeitar os papéis
dos ecrãs. O Hyprland exige um workspace ativo por monitor: se vários ecrãs
estiverem simultaneamente vazios, esses workspaces visíveis permanecem enquanto
forem necessários. Não se deslocam janelas nem se desliga um ecrã para os eliminar.
Só uma reserva é persistente; os vazios inativos adicionais desaparecem.

Na vista geral, `Ctrl+,` abre as preferências. `Tab`/`Shift+Tab` percorrem os
controlos e `Espaço`/`Enter` alteram a opção focada. `Esc` fecha as preferências
e devolve o teclado à vista, sem fechar janelas. Os controlos expõem nome,
função e estado à acessibilidade. A vista, o seu menu e o Alt+Tab usam inglês;
as chaves persistentes continuam iguais para preservar as preferências.

## Aplicar e recuperar

Aplicar apenas `conf/workspaces.lua`, `conf/binds.lua` e `spatial/shell.qml` com o
gestor HOME, preservando backup/rollback. Recarregar a configuração com
`hyprctl reload config-only`; tocar em `spatial/shell.qml` permite ao Quickshell
reler a fonte substituída atomicamente. `atalhos --gerar` atualiza a cábula.

A antiga lista local `~/.local/state/hypr/workspaces-fixos` deixa de ser lida e
não volta a recriar workspaces vazios, inclusive em monitores desligados.
É preservada para permitir regressar à configuração anterior com o rollback.
A reserva nova é calculada a partir da sessão e não guarda estado no disco.

Testes Lua isolados verificam fecho, movimento/minimização da última janela,
atalhos diretos, reutilização repetida do «+», uso da reserva, vários monitores,
hotplug, eventos em rajada e remoção explícita. Referência da API utilizada:
[eventos Lua do Hyprland 0.56.2](https://github.com/hyprwm/Hyprland/blob/v0.56.2/src/config/lua/LuaEventHandler.cpp).
