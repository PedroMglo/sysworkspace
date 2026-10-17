# Definições do DMS e ícones da barra

DMS e DankMaterialShell são a mesma aplicação. Auditoria em 17-10-2026 com
DMS 1.6.3, Quickshell 0.3.2 e Hyprland 0.56.2. O
[relatório por entrada](reports/dms-settings-1.6.3.json) inclui as 612 entradas
do índice de pesquisa, o ficheiro/linha dos controlos identificáveis e o estado
observado. As páginas de dispositivos, atalhos, regras e plugins também têm
controlos gerados dinamicamente; carregar essas páginas não testa todas as suas
ações nem todas as combinações possíveis.

## Resultado e limites da validação

| Verificação | Resultado |
| --- | --- |
| Separadores disponíveis nesta sessão | 42 carregados, sem loaders ativos em erro após as correções |
| Entradas com controlo visível e ativo | 387 |
| Entradas ocultas por modo/opção dependente | 112 |
| Entradas indisponíveis neste compositor/hardware | 70 |
| Entradas visíveis mas desativadas por dependências | 7 |
| Entradas de navegação ou secções dinâmicas | 36 |
| Limites numéricos observados | sem intervalos inválidos nem valores fora dos limites |
| Guardar/ler com dados fictícios | 576 preferências + 101 valores de sessão, sem falhas |
| Exceções à persistência | 7 propriedades de deteção/runtime, explicitamente excluídas pelo upstream |

Os testes de persistência executam os próprios `SettingsStore.js` e
`SessionStore.js` do pacote, com valores fictícios, fora da sessão. Demonstram
o percurso de serialização; não demonstram o efeito de cada preferência no
respetivo backend. Cada entrada conserva `action_test: not-exercised` para não
confundir inspeção de interface com execução da ação.

Foram também exercitados na sessão: ocultar/reativar clipboard, notificações e
centro de controlo; abrir/fechar o centro de controlo; mudar e repor as opções
de movimento reduzido, segundos e números das semanas pelo sinal da interface.
A inclusão dos ficheiros Lua de layout e regras foi confirmada pelo DMS;
o editor de atalhos está disponível e não está em modo de leitura.

Continuam a exigir ensaio específico: suspender/hibernar, desligar monitores,
mudar resolução, ligar/desligar redes e VPN, imprimir, atualizar pacotes,
alterar contas/autenticação/greeter, instalar plugins e configurar calendários
ou serviços externos. Nenhuma destas ações recebe um resultado de sucesso por
ter apenas carregado a página. Não foi feito um novo login nem um reboot.

## Correções aplicadas

### Ícones à direita dos discos

`WidgetHost.qml` escondia o próprio botão ao desativar um widget, embora o
contentor já o fizesse. Ao reativar, o botão podia conservar `visible=false`.
Os objetos `{id, enabled}` guardados nas listas são suportados; não era um
ficheiro JSON inválido nem uma falha do tray.

A correção remove essa ligação redundante. Mantém a visibilidade condicional
própria de cada widget, por exemplo a ausência de bateria ou de uma aplicação
multimédia. O teste nativo Qt reproduz o erro original e verifica o restauro e
a visibilidade condicional. Os três botões passaram também o teste na barra real.

### Editor da disposição da Island

Em **Barra → Widgets → Home Compact**, o `IslandHomeLayoutEditor` não recebia
a propriedade obrigatória `barId`. O loader ficava em erro e o editor vazio.
A correção fornece `widgetsTab.selectedBarId`, para editar a barra selecionada.
A auditoria voltou a abrir todos os separadores e deixou de encontrar o erro.

### Aplicação e atualizações do pacote

`dms.service.d/30-local-ui.conf` inicia `dms-session-local`. Este helper valida
os dois trechos upstream e cria uma cópia na cache da conta com as alterações.
Os ficheiros de `/usr/share` permanecem os do RPM. O conteúdo de todos os ficheiros
do pacote participa na chave da cache, pelo que uma atualização gera outra cópia.
O DMS CLI encontra a shell em execução para IPC, conforme a
[resolução documentada pelo upstream](https://github.com/AvengeMedia/DankMaterialShell/blob/master/CONTRIBUTING.md).

```sh
dms-session-local --check
systemctl --user daemon-reload
systemctl --user restart dms.service
```

Se o código upstream mudar de forma incompatível, `--check` falha com o motivo;
o arranque regista o aviso no journal e usa o DMS original. O patch precisa então
de revisão. Para retirar apenas este override e regressar ao lançador do pacote:

```sh
mv ~/.config/systemd/user/dms.service.d/30-local-ui.conf \
   ~/.config/systemd/user/dms.service.d/30-local-ui.conf.disabled
systemctl --user daemon-reload
systemctl --user restart dms.service
```

Os ficheiros estão no manifesto HOME e usam o backup/rollback habitual. Esta
intervenção aplicou apenas o helper e o drop-in; as fontes de plugins/configuração
de outras sessões foram preservadas.

## Como interpretar as opções condicionais

- **Teclado e rato/touchpad:** estas páginas do DMS são específicas do Niri e
  ficam ocultas no Hyprland. A configuração atual continua nos ficheiros Lua.
- **Frame, rede móvel e impressoras:** aparecem quando há Frame ativo, modem
  móvel ou CUPS disponível, respetivamente. Não foi ativado um serviço de
  impressão só para fazer aparecer um menu.
- **Impressão digital e chave de segurança:** os controlos dependem de PAM,
  hardware e gestão externa. Os dois controlos do lock screen e o de impressão
  digital do greeter estão desativados nesta sessão. A disponibilidade depende
  dos respetivos backends e da configuração PAM. Alterar preferências não deve
  reconfigurar os fatores da YubiKey.
- **Quatro opções de satélites da Island:** dependem do fundo e posicionamento
  escolhidos. Ficam desativadas quando não têm efeito nesse modo.
- **Brilho:** há controlo do painel interno; o diagnóstico não detetou DDC do
  monitor externo. O slider não demonstra controlo do brilho físico desse monitor.
- **Calendário:** não há `khal`/`dankcalendar` nem aplicação calendar predefinida;
  eventos exigem configuração própria. Relógio e calendário de datas não dependem
  de contas de calendário.
- **Atualizador:** o backend ficou disponível após a deteção assíncrona; foi
  solicitada a verificação de disponibilidade, sem instalar atualizações.

## Repetir a auditoria

```sh
# Inspeção estática, sem abrir a interface:
python3 scripts/audit_dms_settings.py --output local/dms-static.json

# Abre brevemente cada página disponível e testa os stores em isolamento:
python3 scripts/audit_dms_settings.py --live --roundtrip \
  --output local/dms-settings-audit.json

python3 -m unittest discover -s tests -p test_dms_settings.py
```

A auditoria live instala um plugin temporário de leitura e remove-o ao sair;
não altera os valores dos controlos. Evitar usar o menu durante o percurso.
O relatório exporta chaves, estados e verificações de limites, sem conteúdos de
campos, clipboard, contas, localização, dispositivos ou credenciais. A execução
estática é identificada como `static-only`, sem alegar validação da sessão.

## Cobertura por separador

| Separador | Entradas no índice | Estado na sessão |
| --- | ---: | --- |
| wallpaper | 16 | carregado |
| time_weather | 17 | carregado |
| keybinds | 1 | carregado |
| dankbar_settings | 26 | carregado |
| workspaces | 19 | carregado |
| dock | 32 | carregado |
| dankbar_appearance | 14 | carregado |
| network_status | 2 | carregado |
| printers | 1 | oculto por capacidade/modo |
| launcher | 37 | carregado |
| theme | 82 | carregado |
| lock_screen | 31 | carregado |
| plugins | 1 | carregado |
| about | 1 | carregado |
| typography | 21 | carregado |
| sounds | 10 | carregado |
| media_player | 12 | carregado |
| notifications | 33 | carregado |
| osd | 12 | carregado |
| running_apps | 2 | carregado |
| updater | 8 | carregado |
| power_sleep | 19 | carregado |
| dankbar_widgets | 1 | carregado |
| clipboard | 12 | carregado |
| display_config | 1 | carregado |
| display_gamma | 6 | carregado |
| display_widgets | 1 | carregado |
| desktop_widgets | 2 | carregado |
| audio | 4 | carregado |
| locale | 3 | carregado |
| greeter | 15 | carregado |
| multiplexers | 4 | carregado |
| frame | 20 | oculto por capacidade/modo |
| default_apps | 5 | carregado |
| users | 5 | carregado |
| autostart | 4 | carregado |
| compositor_layout | 32 | carregado |
| window_rules | 1 | carregado |
| network_ethernet | 1 | carregado |
| network_wifi | 3 | carregado |
| network_vpn | 1 | carregado |
| battery | 17 | carregado |
| dank_dash | 1 | carregado |
| mouse_touchpad | 21 | oculto por capacidade/modo |
| keyboard | 8 | oculto por capacidade/modo |
| dank_island | 45 | carregado |
| network_cellular | 2 | oculto por capacidade/modo |
