local wezterm = require 'wezterm'
local act = wezterm.action

local config = wezterm.config_builder()

---------------------------------------------------------------------------
-- SHELL
---------------------------------------------------------------------------

config.default_prog = { '/bin/zsh', '-l' }

---------------------------------------------------------------------------
-- JANELA / DECORAÇÕES
--
-- Barra de título desenhada pelo Hyprland (plugin hyprbars, ver ~/.config/hypr/conf/plugins.lua):
--   - arrastar a janela pela barra; duplo clique maximiza
--   - botões minimizar / maximizar / fechar, título e cores do tema DMS
--   - resize normal pelas bordas/cantos; SUPER + botão esquerdo também move
-- 'TITLE|RESIZE' (o valor por omissão) pede decorações ao servidor. Não usar
-- 'INTEGRATED_BUTTONS': no Wayland o WezTerm não arrasta a janela pela tab bar.
---------------------------------------------------------------------------

config.window_decorations = 'TITLE|RESIZE'

---------------------------------------------------------------------------
-- FONT
---------------------------------------------------------------------------

config.font = wezterm.font_with_fallback {
  'JetBrains Mono',
  'Symbols Nerd Font Mono',
  'Noto Color Emoji',
}

config.font_size = 12.5
config.line_height = 1.05

---------------------------------------------------------------------------
-- APARÊNCIA
---------------------------------------------------------------------------

config.color_scheme = 'Catppuccin Mocha'

config.window_background_opacity = 0.96

config.window_padding = {
  left = 8,
  right = 8,
  top = 8,
  bottom = 8,
}

config.window_frame = {
  font = wezterm.font('JetBrains Mono', {
    weight = 'Bold',
  }),
  font_size = 10.5,
}

-- Torna panes inativos ligeiramente mais escuros.
-- Facilita perceber imediatamente qual está ativo.
config.inactive_pane_hsb = {
  saturation = 0.90,
  brightness = 0.82,
}

---------------------------------------------------------------------------
-- CURSOR
---------------------------------------------------------------------------

config.default_cursor_style = 'SteadyBar'
config.cursor_blink_rate = 0

---------------------------------------------------------------------------
-- SCROLLBACK
---------------------------------------------------------------------------

config.scrollback_lines = 100000

config.enable_scroll_bar = false
config.scroll_to_bottom_on_input = true

---------------------------------------------------------------------------
-- RATO
---------------------------------------------------------------------------

-- Comportamento tradicional:
-- clicar num pane = focar nesse pane.
config.pane_focus_follows_mouse = false

-- Quando clicas num pane inativo, o primeiro clique serve para lhe dar foco
-- em vez de poder acidentalmente clicar numa aplicação TUI dentro dele.
config.swallow_mouse_click_on_pane_focus = true

-- Esconde o ponteiro enquanto estás a escrever.
config.hide_mouse_cursor_when_typing = true

---------------------------------------------------------------------------
-- TABS
---------------------------------------------------------------------------

config.enable_tab_bar = true

-- A barra de título é separada; com uma só tab escondemos a tab bar (uma barra, não duas).
-- Nova tab: CTRL + SHIFT + T (a tab bar reaparece logo).
config.hide_tab_bar_if_only_one_tab = true

-- Retro tab bar: compacta e coerente com o tema.
config.use_fancy_tab_bar = false

config.tab_bar_at_bottom = false

-- IMPORTANTE para utilização com rato.
-- Clicar em + abre uma tab.
-- Right-click no + dá acesso ao launcher.
config.show_new_tab_button_in_tab_bar = true

-- Evita vários X espalhados pelas tabs.
config.show_close_tab_button_in_tabs = false

-- Nós próprios mostramos o índice no título da tab.
config.show_tab_index_in_tab_bar = false

config.tab_max_width = 32

-- Ao fechar uma tab, regressa à última utilizada.
config.switch_to_last_active_tab_when_closing_tab = true

---------------------------------------------------------------------------
-- COMPORTAMENTO
---------------------------------------------------------------------------

config.audible_bell = 'Disabled'

-- Segurança: não fechar acidentalmente vários processos/panes.
config.window_close_confirmation = 'AlwaysPrompt'

config.adjust_window_size_when_changing_font_size = false

-- Atualização do status bar.
config.status_update_interval = 1000

---------------------------------------------------------------------------
-- LEADER
--
-- CTRL + SPACE
--
-- IMPORTANTE:
--
-- Ctrl+Space
-- largar
-- tecla
--
-- Ex:
-- Ctrl+Space -> v
---------------------------------------------------------------------------

config.leader = {
  key = 'Space',
  mods = 'CTRL',
  timeout_milliseconds = 3000,
}

---------------------------------------------------------------------------
-- KEYBINDINGS
---------------------------------------------------------------------------

config.keys = {

  -------------------------------------------------------------------------
  -- PANES: CRIAR
  -------------------------------------------------------------------------

  -- Pane à direita.
  {
    key = 'v',
    mods = 'LEADER',
    action = act.SplitHorizontal {
      domain = 'CurrentPaneDomain',
    },
  },

  -- Pane em baixo.
  {
    key = 's',
    mods = 'LEADER',
    action = act.SplitVertical {
      domain = 'CurrentPaneDomain',
    },
  },

  -------------------------------------------------------------------------
  -- PANES: FECHAR / ZOOM
  -------------------------------------------------------------------------

  {
    key = 'x',
    mods = 'LEADER',
    action = act.CloseCurrentPane {
      confirm = true,
    },
  },

  {
    key = 'z',
    mods = 'LEADER',
    action = act.TogglePaneZoomState,
  },

  -------------------------------------------------------------------------
  -- PANES: NAVEGAÇÃO VIM
  -------------------------------------------------------------------------

  {
    key = 'h',
    mods = 'LEADER',
    action = act.ActivatePaneDirection 'Left',
  },

  {
    key = 'j',
    mods = 'LEADER',
    action = act.ActivatePaneDirection 'Down',
  },

  {
    key = 'k',
    mods = 'LEADER',
    action = act.ActivatePaneDirection 'Up',
  },

  {
    key = 'l',
    mods = 'LEADER',
    action = act.ActivatePaneDirection 'Right',
  },

  -------------------------------------------------------------------------
  -- PANES: NAVEGAÇÃO COM SETAS
  -------------------------------------------------------------------------

  {
    key = 'LeftArrow',
    mods = 'LEADER',
    action = act.ActivatePaneDirection 'Left',
  },

  {
    key = 'DownArrow',
    mods = 'LEADER',
    action = act.ActivatePaneDirection 'Down',
  },

  {
    key = 'UpArrow',
    mods = 'LEADER',
    action = act.ActivatePaneDirection 'Up',
  },

  {
    key = 'RightArrow',
    mods = 'LEADER',
    action = act.ActivatePaneDirection 'Right',
  },

  -------------------------------------------------------------------------
  -- PANES: RESIZE RÁPIDO
  --
  -- Ctrl+Space -> H/J/K/L
  -------------------------------------------------------------------------

  {
    key = 'H',
    mods = 'LEADER',
    action = act.AdjustPaneSize { 'Left', 5 },
  },

  {
    key = 'J',
    mods = 'LEADER',
    action = act.AdjustPaneSize { 'Down', 5 },
  },

  {
    key = 'K',
    mods = 'LEADER',
    action = act.AdjustPaneSize { 'Up', 5 },
  },

  {
    key = 'L',
    mods = 'LEADER',
    action = act.AdjustPaneSize { 'Right', 5 },
  },

  -------------------------------------------------------------------------
  -- PANES: RESIZE MODE
  --
  -- Ctrl+Space -> R
  --
  -- Depois podes carregar repetidamente:
  --
  -- h/j/k/l
  -- ou setas
  --
  -- ENTER ou ESC sai do modo.
  -------------------------------------------------------------------------

  {
    key = 'R',
    mods = 'LEADER',
    action = act.ActivateKeyTable {
      name = 'resize_pane',
      one_shot = false,
      timeout_milliseconds = 10000,
    },
  },

  -------------------------------------------------------------------------
  -- PANE SELECT
  --
  -- Mostra letras/números em cima dos panes e escolhes diretamente.
  -------------------------------------------------------------------------

  {
    key = 'e',
    mods = 'LEADER',
    action = act.PaneSelect {
      alphabet = '1234567890',
    },
  },

  -------------------------------------------------------------------------
  -- TROCAR POSIÇÃO DE DOIS PANES
  -------------------------------------------------------------------------

  {
    key = 'E',
    mods = 'LEADER',
    action = act.PaneSelect {
      alphabet = '1234567890',
      mode = 'SwapWithActive',
    },
  },

  -------------------------------------------------------------------------
  -- TABS
  -------------------------------------------------------------------------

  -- Nova tab.
  {
    key = 'c',
    mods = 'LEADER',
    action = act.SpawnTab 'CurrentPaneDomain',
  },

  -- Próxima.
  {
    key = 'n',
    mods = 'LEADER',
    action = act.ActivateTabRelative(1),
  },

  -- Anterior.
  {
    key = 'p',
    mods = 'LEADER',
    action = act.ActivateTabRelative(-1),
  },

  -- Tab Navigator.
  {
    key = 'w',
    mods = 'LEADER',
    action = act.ShowTabNavigator,
  },

  -- Mover tab para a esquerda.
  {
    key = ',',
    mods = 'LEADER',
    action = act.MoveTabRelative(-1),
  },

  -- Mover tab para a direita.
  {
    key = '.',
    mods = 'LEADER',
    action = act.MoveTabRelative(1),
  },

  -------------------------------------------------------------------------
  -- WORKSPACES
  -------------------------------------------------------------------------

  -- Escolher workspace.
  {
    key = 'o',
    mods = 'LEADER',
    action = act.ShowLauncherArgs {
      flags = 'FUZZY|WORKSPACES',
      title = 'Workspaces',
    },
  },

  -- Criar workspace com nome.
  {
    key = 'W',
    mods = 'LEADER',
    action = act.PromptInputLine {
      description = 'Nome do novo workspace:',
      action = wezterm.action_callback(
        function(window, pane, line)
          if line and #line > 0 then
            window:perform_action(
              act.SwitchToWorkspace {
                name = line,
              },
              pane
            )
          end
        end
      ),
    },
  },

  -------------------------------------------------------------------------
  -- PROJETOS (~/.config/projetos.toml, comando "projeto")
  --
  -- fzf com shell na pasta, sessão, editor, docs, estado/logs e ações.
  -- A sessão de um projeto é uma janela WezTerm própria com um workspace do
  -- mesmo nome; workspaces do WezTerm não são os do Hyprland (Super+1..9).
  -------------------------------------------------------------------------

  {
    key = 'g',
    mods = 'LEADER',
    action = act.SpawnCommandInNewTab {
      args = { 'projeto', 'escolher' },
    },
  },

  -------------------------------------------------------------------------
  -- LAUNCHER GLOBAL
  --
  -- Pesquisa tabs, workspaces, comandos e launch menu.
  -------------------------------------------------------------------------

  {
    key = 'f',
    mods = 'LEADER',
    action = act.ShowLauncherArgs {
      flags =
        'FUZZY|TABS|LAUNCH_MENU_ITEMS|WORKSPACES|COMMANDS',
      title = 'WezTerm Launcher',
    },
  },

  -------------------------------------------------------------------------
  -- QUICK SELECT
  -------------------------------------------------------------------------

  {
    key = 'q',
    mods = 'LEADER',
    action = act.QuickSelect,
  },

  -------------------------------------------------------------------------
  -- SEARCH NO SCROLLBACK
  -------------------------------------------------------------------------

  {
    key = '/',
    mods = 'LEADER',
    action = act.Search {
      CaseSensitiveString = '',
    },
  },

  -------------------------------------------------------------------------
  -- COPY MODE
  -------------------------------------------------------------------------

  {
    key = '[',
    mods = 'LEADER',
    action = act.ActivateCopyMode,
  },

  -------------------------------------------------------------------------
  -- COMMAND PALETTE
  -------------------------------------------------------------------------

  {
    key = 'P',
    mods = 'LEADER',
    action = act.ActivateCommandPalette,
  },

  -------------------------------------------------------------------------
  -- FULLSCREEN
  -------------------------------------------------------------------------

  {
    key = 'Enter',
    mods = 'LEADER',
    action = act.ToggleFullScreen,
  },

  -------------------------------------------------------------------------
  -- RELOAD
  -------------------------------------------------------------------------

  {
    key = 'r',
    mods = 'LEADER',
    action = act.ReloadConfiguration,
  },

  -------------------------------------------------------------------------
  -- DEBUG
  -------------------------------------------------------------------------

  {
    key = 'd',
    mods = 'LEADER',
    action = act.ShowDebugOverlay,
  },
}

---------------------------------------------------------------------------
-- CTRL+SPACE -> 1..9
--
-- Troca diretamente para uma tab.
---------------------------------------------------------------------------

for i = 1, 9 do
  table.insert(config.keys, {
    key = tostring(i),
    mods = 'LEADER',
    action = act.ActivateTab(i - 1),
  })
end

---------------------------------------------------------------------------
-- KEY TABLE: RESIZE MODE
--
-- Ativar:
--
-- Ctrl+Space -> R
--
-- Depois:
--
-- h / esquerda
-- j / baixo
-- k / cima
-- l / direita
--
-- ENTER ou ESC para sair.
---------------------------------------------------------------------------

config.key_tables = {

  resize_pane = {

    {
      key = 'h',
      action = act.AdjustPaneSize { 'Left', 2 },
    },

    {
      key = 'j',
      action = act.AdjustPaneSize { 'Down', 2 },
    },

    {
      key = 'k',
      action = act.AdjustPaneSize { 'Up', 2 },
    },

    {
      key = 'l',
      action = act.AdjustPaneSize { 'Right', 2 },
    },

    {
      key = 'LeftArrow',
      action = act.AdjustPaneSize { 'Left', 2 },
    },

    {
      key = 'DownArrow',
      action = act.AdjustPaneSize { 'Down', 2 },
    },

    {
      key = 'UpArrow',
      action = act.AdjustPaneSize { 'Up', 2 },
    },

    {
      key = 'RightArrow',
      action = act.AdjustPaneSize { 'Right', 2 },
    },

    {
      key = 'Escape',
      action = 'PopKeyTable',
    },

    {
      key = 'Enter',
      action = 'PopKeyTable',
    },
  },
}

---------------------------------------------------------------------------
-- LAUNCH MENU
---------------------------------------------------------------------------

config.launch_menu = {

  {
    label = 'Projetos (fzf)',
    args = { 'projeto', 'escolher' },
  },

  {
    label = 'System Monitor - btop',
    args = { 'btop' },
  },

  {
    label = 'Zsh',
    args = { '/bin/zsh', '-l' },
  },

  {
    label = 'Bash',
    args = { '/bin/bash', '-l' },
  },
}

---------------------------------------------------------------------------
-- HELPERS
---------------------------------------------------------------------------

local function basename(path)
  if not path then
    return ''
  end

  -- remove trailing /
  path = path:gsub('/$', '')

  return path:match('([^/]+)$') or path
end

---------------------------------------------------------------------------
-- TAB TITLE
--
-- Mostra:
--
-- 1:MOSAIC-LLM
-- 2:ai-local-stack
-- 3:Postgres
--
-- em vez de títulos enormes/desnecessários.
---------------------------------------------------------------------------

wezterm.on('format-tab-title', function(tab)
  -- Respeita nomes definidos manualmente.
  if tab.tab_title and #tab.tab_title > 0 then
    return string.format(
      ' %d:%s ',
      tab.tab_index + 1,
      tab.tab_title
    )
  end

  local pane = tab.active_pane
  local title = ''

  -------------------------------------------------------------------------
  -- Primeiro tenta mostrar o diretório atual.
  -------------------------------------------------------------------------

  local cwd = pane.current_working_dir

  if cwd then
    if type(cwd) == 'userdata' then
      title = basename(cwd.file_path)
    else
      local path =
        tostring(cwd):gsub('^file://[^/]*', '')

      title = basename(path)
    end
  end

  -------------------------------------------------------------------------
  -- Fallback para o processo.
  -------------------------------------------------------------------------

  if title == '' then
    local process = pane.foreground_process_name

    if process and #process > 0 then
      title = basename(process)
    end
  end

  -------------------------------------------------------------------------
  -- Último fallback.
  -------------------------------------------------------------------------

  if title == '' then
    title = 'shell'
  end

  return string.format(
    ' %d:%s ',
    tab.tab_index + 1,
    title
  )
end)

---------------------------------------------------------------------------
-- STATUS DIREITO
--
-- Exemplos:
--
-- LEADER | WS:default | 23:41
--
-- RESIZE_PANE | WS:project | 23:41
---------------------------------------------------------------------------

wezterm.on('update-right-status', function(window, pane)
  local status = {}

  -------------------------------------------------------------------------
  -- Leader ativo
  -------------------------------------------------------------------------

  if window:leader_is_active() then
    table.insert(status, 'LEADER')
  end

  -------------------------------------------------------------------------
  -- Key table ativa, por exemplo RESIZE_PANE
  -------------------------------------------------------------------------

  local key_table = window:active_key_table()

  if key_table then
    table.insert(
      status,
      string.upper(key_table)
    )
  end

  -------------------------------------------------------------------------
  -- Workspace
  -------------------------------------------------------------------------

  local workspace = window:active_workspace()

  if workspace then
    table.insert(
      status,
      'WS:' .. workspace
    )
  end

  -------------------------------------------------------------------------
  -- Hora
  -------------------------------------------------------------------------

  table.insert(
    status,
    wezterm.strftime '%H:%M'
  )

  window:set_right_status(
    '  ' .. table.concat(status, ' | ') .. '  '
  )
end)

-- Hyprland: cores dinâmicas do DMS (geradas a partir do papel de parede).
-- O WezTerm recarrega sozinho quando o DMS regenera o tema. No GNOME fica como estava.
if (os.getenv('XDG_CURRENT_DESKTOP') or ''):find('Hyprland', 1, true) then
  local dank = os.getenv('HOME') .. '/.config/wezterm/colors/dank-theme.toml'
  local ok, colors = pcall(wezterm.color.load_scheme, dank)
  if ok and colors then
    wezterm.add_to_config_reload_watch_list(dank)
    local bg, fg = colors.background, colors.foreground
    local accent, accent_bg = colors.cursor_bg, colors.selection_bg
    local muted = wezterm.color.parse(fg):darken(0.35)
    colors.tab_bar = {
      background = bg,
      active_tab = { bg_color = accent_bg, fg_color = fg, intensity = 'Bold' },
      inactive_tab = { bg_color = bg, fg_color = muted },
      inactive_tab_hover = { bg_color = wezterm.color.parse(bg):lighten(0.06), fg_color = fg },
      new_tab = { bg_color = bg, fg_color = muted },
      new_tab_hover = { bg_color = accent_bg, fg_color = fg },
    }
    config.colors = colors
    config.color_scheme = nil
    config.window_frame.active_titlebar_bg = bg
    config.window_frame.inactive_titlebar_bg = bg
    config.window_frame.active_titlebar_fg = fg
    config.window_frame.inactive_titlebar_fg = muted
    config.window_frame.active_titlebar_border_bottom = bg
    config.window_frame.inactive_titlebar_border_bottom = bg
    config.command_palette_bg_color = accent_bg
    config.command_palette_fg_color = fg
    config.char_select_bg_color = accent_bg
    config.char_select_fg_color = fg
    config.inactive_pane_hsb = { saturation = 0.9, brightness = 0.75 }
    config.visual_bell = { fade_in_duration_ms = 60, fade_out_duration_ms = 120 }
    config.colors.visual_bell = accent_bg
    config.colors.split = accent
  end
  config.window_background_opacity = 0.94
  config.window_padding = { left = 12, right = 12, top = 10, bottom = 10 }
end
return config
