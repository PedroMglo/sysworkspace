# Janelas e tiling · Hyprland 0.56.2

Configuração testada no AOC 3440×1440, escala 1, 240 Hz. `tiling.lua`
centraliza opções e ações; `workspaces.lua` mantém nomes e persistência.
O DMS continua a gerir painel, launcher, notificações e definições de ecrãs.

## Layouts e workspaces

| Workspace existente | Layout habitual | Utilização |
| --- | --- | --- |
| 1 Código, 4 Dados | Master Center | Editor/SQL principal e auxiliares laterais; todas as janelas enquadradas no ecrã |
| 2 Infra | Dwindle | Arranjo livre com o rato, posições e divisões ajustáveis |
| 3 Documentação, 5 AI | Scrolling | Browser e pesquisa; colunas com deslocamento horizontal |
| 7 Multimédia | Monocle | Uma janela ocupa a área disponível; fullscreen real continua separado |
| 6 Comunicação, 8 Utilitários, 9 Temporário, 10 Secundário | Dwindle | Divisões livres e uso geral |
| Terminal especial | Dwindle + janela floating | Scratchpad existente, `Super+S` |

Não há regras que enviem aplicações automaticamente para workspaces.
Master conserva a primeira janela como principal; as novas entram no fim das
auxiliares. Com 3 janelas: **22,5% / 55% / 22,5%** (aprox. 766/1880/766 px
úteis). Com 2: **55/45**, um compromisso nativo que mantém a mesma proporção
quando aparece a terceira. `Super+Ctrl+→` passa rapidamente para 60/40.
Com 4–6, as laterais dividem-se verticalmente, sem reduzir a largura central.
Uma única janela Master usa toda a área, útil para painéis internos do editor.
Em Scrolling, uma única coluna ocupa toda a área útil (sem ocultar o painel).
Com várias colunas, a largura inicial é **50%**.

Scrolling conserva larguras de 33/50/66/100%; focar uma coluna revela-a com
o movimento mínimo necessário. É uma faixa horizontal: com três colunas de 50%,
algumas ficam fora da área visível. **Super+J** ou **Super+M → Encaixar todas as
colunas no ecrã** distribui as colunas atuais por toda a largura disponível.
É uma ação pontual; se quiseres todas sempre visíveis ao abrir novas janelas,
escolhe **Dwindle** ou **Principal ao centro**. Dwindle divide a janela ativa, colocando a
nova à direita/baixo; mantém os splits existentes. O rato determina a posição
nos arrastos, sem tornar a posição do cursor determinante para novas janelas.
Para muitas janelas de texto, escolher Scrolling evita tiles progressivamente estreitos.

`Super+M` abre o seletor **só do workspace atual**. As escolhas desse menu e
os ajustes manuais duram na sessão; reload/login repõe os layouts habituais.
Para mudar os habituais, editar `T.defaults` em `tiling.lua`.

## Rato

- **Super = tecla Windows.** Mantê-la premida durante o arrasto, até largar.
- **Super + arrastar esquerdo pelo conteúdo:** mover/reordenar tiles ou janelas floating.
- **Super + arrastar direito:** redimensionar. As bordas também redimensionam
  sem Super, com cursor indicativo e uma margem de captura adicional de 10 px.
- Dwindle: largar junto à borda esquerda/direita/superior/inferior da janela de
  destino para escolher a divisão; depois arrastar o separador para ajustar tamanhos.
- Master: o arrasto reordena auxiliares, mas as colunas laterais mantêm a simetria.
  Para escolher livremente posições e tamanhos, usar Dwindle (`Super+M`).
- Janelas floating encaixam nas bordas e noutras janelas a uma distância de 10 px.
- No overview existente, botão direito numa janela → **Gerir janela · tabs e
  layout**. O menu permite floating, fullscreen, resize, criar/desfazer grupos,
  retirar tabs e escolher o layout sem memorizar atalhos.
- Criar primeiro um grupo; largar outra janela **na barra de tabs** adiciona-a.
  Largar no conteúdo apenas reorganiza tiles. Janelas novas não entram em grupos
  automaticamente. A barra de um grupo com uma só janela permanece como alvo.
- Clicar numa tab seleciona; roda percorre tabs; botão do meio fecha só essa tab.
  Super + arrastar uma tab retira-a; arrastar o conteúdo de um grupo para a barra
  de outro permite juntar grupos inteiros.
- O botão do polegar do MX Master mantém a ação OpenLogi. O menu radial abre
  junto ao ponteiro, limitado às bordas do monitor, e não participa no tiling.

## Atalhos essenciais

| Atalho | Ação |
| --- | --- |
| Super + setas | Foco; em Monocle, janela anterior/seguinte |
| Super + Shift + setas | Mover janela; ←/→ em Scrolling troca colunas |
| Super + Ctrl + setas | Resize; ←/→ ajusta proporção Master ou larguras Scrolling |
| Super + Shift + M | Trocar com master; em Scrolling, destacar para coluna própria; Dwindle, promover na árvore |
| Super + J | Orientação Master / split Dwindle / encaixar todas as colunas Scrolling no ecrã |
| Super + Shift + J | Trocar posição/split/coluna; Monocle anterior |
| Super + M | Seletor gráfico de layout |
| Super + G / Shift + G | Criar/desfazer grupo / retirar só a tab atual |
| Super + Alt + setas | Juntar à janela/grupo nessa direção |
| Super + PgUp/PgDn | Tab anterior/seguinte; sem grupo, janela/coluna |
| Super + Shift + PgUp/PgDn | Reordenar tab |
| Super + V | Floating ↔ tiled |
| Super + F / Shift + F | Fullscreen / maximizar |
| Super + Shift + P | Pseudo tiling |
| Super + Q / Alt+F4 | Fechar apenas a janela/tab ativa; respeita confirmações da app |

`Super`, `Alt+Tab` e `Super+Tab` continuam a abrir o overview. O atalho antigo
`Super+Shift+Tab` continua a ir para a tab anterior. `Super+F1` mostra a ajuda DMS
atualizada; os atalhos de aplicações, workspaces, capturas e shell mantêm-se.

## Aspeto e manutenção

Gaps normais respeitam a preferência compacta existente (2 px internos / 4 px
externos). Uma janela tiled visível reduz os externos a 2 px; fullscreen real
remove gaps/bordas. Grupos usam a paleta existente. Dialogs modais ficam
floating/centrados; aplicações principais mantêm tiling. PiP Brave: 480×270,
canto inferior direito, pinned; a classe vazia foi confirmada na sessão real.

Sem plugins, layout personalizado ou daemon novo. Master Center serve os arranjos
centrados; Dwindle dá maior liberdade ao rato. As ações usam a API Lua oficial.
Verificação: `Hyprland --verify-config -c ~/.config/hypr/hyprland.lua`;
depois `hyprctl reload config-only` e `hyprctl configerrors`.
Auditoria, resultados e rollback: [TILING-VALIDATION.md](TILING-VALIDATION.md).

Referências: [layouts nativos](https://wiki.hypr.land/Configuring/Layouts/Master-Layout/),
[Scrolling](https://wiki.hypr.land/Configuring/Layouts/Scrolling-Layout/),
[ações condicionais e smart gaps](https://wiki.hypr.land/configuring/code-snippets/).
