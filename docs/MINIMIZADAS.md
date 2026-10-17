# Área de janelas minimizadas

As janelas ficam abertas numa área dedicada. Recuperar uma janela traz-a
para o workspace atual. A área suspensa do terminal (`Super+S`) é independente.

## Teclado

| Atalho | Ação |
| --- | --- |
| Super+H | Minimizar a janela normal; recuperar a janela focada dentro da área |
| Super+Shift+H | Entrar ou sair da área de minimizadas |
| Esc, dentro da área | Sair e manter as janelas guardadas |
| Super+Ctrl+H | Recuperar a janela da área aberta ou a última minimizada |
| Super+Ctrl+Shift+H | Recuperar todas as minimizadas para o workspace atual |
| Alt+Tab, dentro da área | Alternar entre as janelas guardadas, mantendo-as na área |
| Super+Tab | Abrir a vista geral dos workspaces |

Super isolado fica livre. Esc só é intercetado enquanto a área de minimizadas
está aberta no monitor com foco; fora dela continua a pertencer à aplicação.
Os atalhos de foco e disposição das janelas continuam disponíveis dentro da área.
Alt+Tab dentro da área mostra apenas as minimizadas e não as recupera por si só.
Fora da área, selecionar uma minimizada com Alt+Tab recupera-a normalmente.

## Rato

1. O botão de minimizar que já existe na janela guarda-a na área.
2. Dentro da área, clicar fora das janelas sai e deixa-as guardadas.
3. Levar o rato à borda inferior mostra a barra de aplicações existente.
   Clicar numa janela minimizada recupera-a para o workspace atual. Em aplicações
   agrupadas, escolher a janela pretendida no menu/pré-visualização da barra.

Não há botões nem painel de controlos dentro da área dedicada.
As janelas continuam utilizáveis na própria área; recuperar retira-as de lá.
Minimizar uma janela fixada retira a fixação, para deixar de aparecer em todos
os workspaces. Fechar uma janela continua a ser uma ação separada de minimizar.

## Fontes e recuperação

O comportamento comum está em `conf/minimized.lua`. Teclado, botão da barra
de título e pedidos de minimizar/ativar das aplicações usam essa implementação.
O dock do DMS tem `dockRestoreSpecialWorkspaceOnClick: false`: a ativação
recupera a janela através do plugin `hypr-desktop`, em vez de alternar a área.
O estado das janelas continua a pertencer ao Hyprland; não há um painel adicional.

A cábula de **Super+F1** e [a sua exportação](ATALHOS.md) incluem estes controlos.
Depois de aplicar numa sessão já aberta:

```sh
hypr-plugins-build
# Depois de confirmar que a compilação criou o .so:
hyprctl plugin unload ~/.local/lib/hyprland/libhypr-desktop.so
hyprctl plugin load ~/.local/lib/hyprland/libhypr-desktop.so
hyprctl reload config-only
touch ~/.config/quickshell/spatial/shell.qml
atalhos --gerar
```

O `touch` faz a shell espacial reler as fontes depois da instalação atómica.
As alterações HOME são aplicadas pelo gestor com backup; o rollback usa
`scripts/manage.py rollback --backup DIR`, como descrito em [RESTORE](RESTORE.md).
