# Arranque após esgotar a bateria — 09-11-2026

O utilizador pediu diagnóstico e correção de Ethernet/Wi-Fi, VPN, deprecações,
notificações repetidas e lentidão. A revisão começou pelo estado real da máquina;
o rascunho de interface ficou separado. As alterações Coucou da outra sessão
permanecem fora destes commits.

## Relógio e VPN

O kernel leu o RTC com data 18-03-2025. Os registos da aplicação usaram depois
18-10-2026 até chronyd corrigir 1 969 269 segundos, cerca de 169 segundos após
o arranque. O Proton tentou ligar aos 159 segundos e registou explicitamente
`NotYetValidCertificate`; a ligação manual posterior passou. O wrapper anterior
atingiu o limite de espera com uplink presente e NTP ainda não sincronizado.

Foi instalado pelo gestor SYSTEM apenas o drop-in do grupo opt-in
`clock-recovery`. Mantém o daemon e as opções locais existentes e acrescenta
`chronyd -s`: o mecanismo nativo pode usar o timestamp persistente do drift como
limite inferior quando RTC e relógio do sistema recuam. A configuração e o modo
foreground foram conferidos na unidade Fedora instalada; `chronyd -p` validou
as opções sem executar um daemon nem alterar o relógio.

A [documentação chrony 4.9](https://chrony-project.org/doc/4.9/chronyd.html)
descreve esta recuperação para RTC sem bateria. Não repara a retenção física do
RTC, não garante hora exata sem NTP e depende de um drift persistente válido.
Não se testou novo esgotamento da bateria ou reboot. A unidade foi recarregada,
mas o chronyd em execução não foi reiniciado; `-s` atuará no próximo arranque do
serviço. NTP está sincronizado e o RTC já mostrava 09-11-2026 na verificação.

O wrapper Proton passa a dar uma janela de espera após o primeiro uplink físico,
em vez de consumir essa janela enquanto a dock ainda está ausente. A espera
continua limitada; uma ligação intermitente não a prolonga repetidamente e a
falta de NTP não impede indefinidamente o bootstrap da VPN. Não foram alterados
certificados, kill switch, autenticação, contas, DNS ou protocolos VPN.

Backup SYSTEM: `/var/backups/fedora-hyprland/20261109-192906-8adjhc02`.
O plano só criou o drop-in e executou daemon-reload. Recuperação pelo gestor
SYSTEM e pelo journal exato, conforme [RECOVERY](../RECOVERY.md).

## Hyprland e aplicação HOME

Hyprland 0.57.0 reportava duas deprecações: `dwindle.special_scale_factor` e
`on_created_empty`. Retirou-se a primeira, mantendo os gaps explícitos existentes
dos workspaces especiais. O terminal suspenso passou a usar `workspace.created`,
com seleção exata de `special:terminal`, vazio, e destino explícito. Não se
alteraram animações, monitores, teclado, limpeza de workspaces ou janelas abertas.
O [binding da versão instalada](https://github.com/hyprwm/Hyprland/blob/v0.57.0/src/config/lua/bindings/LuaBindingsConfigRules.cpp)
indica a substituição do segundo campo pelo evento nativo.

O gestor HOME aplicou apenas look.lua, workspaces.lua e protonvpn-app-session,
preservando metadados e backup transacional:
`repo-20261109-192751-hbyj62gq`. Depois, `hyprctl configerrors` ficou vazio e
`hyprctl deprecated-config` devolveu `all good!`. O wrapper instalado passou
`--check` com os cinco patches aplicados em Proton GTK 4.19.0/API core 6.1.1;
isso confirma compatibilidade dos alvos, não uma nova aceitação completa dessas
versões. A VPN em execução não foi reiniciada por esta intervenção.

## Rede e limites do Wi-Fi

A dock Thunderbolt surgiu aos 59,6 segundos, o driver Ethernet aos 64,4,
carrier aos 67,5 e DHCP concluído aos 72,4 segundos. Ethernet e Proton estavam
ligados na consulta. HTTPS com interface `proton0` explícita devolveu HTTP 200;
a rota Internet usou a tabela Proton e a rota Tailscale a tabela 52.
Não se reinstalaram drivers nem se desligou a dock ou a Ethernet para ensaiar.

A tentativa Wi-Fi original chegou à mensagem 3 do handshake WPA2 e foi recusada
localmente com reason 17/IE_DIFFERENT: o RSN IE anunciado pelo AP de 5 GHz e o da
mensagem 3 tinham capabilities diferentes. O novo pedido de chave não demonstra
por si uma palavra-passe errada. O DMS removeu esse perfil quando o pedido foi
cancelado. A rede também oferece outro rádio de 2,4 GHz; foi preparado um teste
dirigido a esse rádio, sem desativar a verificação de segurança ou a VPN.

O perfil local foi fixado no rádio de 2,4 GHz e a tentativa WPS foi desativada
apenas nesse perfil, mantendo WPA2 e ligação automática. O utilizador guardou
a chave pelo editor nativo; não se recolheu ou forneceu a palavra-passe em
argumentos, logs ou chat. A associação e DHCP passaram. Desativou-se e reativou-se
apenas este Wi-Fi, mantendo Ethernet e VPN: a reconexão com o segredo guardado
passou sem novo pedido. O link confirmou 2437 MHz e três pings ao router pelo
Wi-Fi tiveram zero perdas. HTTPS pelo túnel continuou HTTP200, com as rotas
Proton/Tailscale preservadas.

SSID, BSSID, UUID e credenciais ficam privados, fora do Git. A configuração é
gerida pelo NetworkManager: para recuperar a escolha automática de rádio,
rever no editor nativo a restrição de banda/BSSID e a opção WPS deste perfil.
A seleção de 5 GHz só deve ser novamente ensaiada após rever a inconsistência
de segurança do AP; não se ignorou essa verificação nem se alterou o router.

## Alertas, serviços e carga

O histórico DMS retido tinha 49 notificações: 43 FUMonitor, das quais 39 de
API/worker PIF. Os contadores nativos mostraram 37/40 reinícios; os serviços
estabilizaram aos 169,6/171,5 segundos. O erro sanitizado era OperationalError;
a relação causal com relógio ou prontidão do backend continua por demonstrar.
Não se inferem durações a partir do campo de idade dos containers, afetado
pelo salto de relógio. A imagem ativa foi identificada sem ler credenciais.

Pelo contrato permanente dos consumidores, foi aberta a
[issue PIF #3](https://github.com/PedroMglo/PIF/issues/3), com evidência sanitizada
e pedido de investigação do arranque/retries pelo proprietário. Não se alteraram
core, SDK, registry, limites, deployment, conexões ou jobs PIF. Os monitores e
os alertas de falhas reais permanecem ativos.

`pdkp-recovery.service` mantém uma falha real de AssertionError no coordenador
do projeto. A consulta delimitada do journal confirmou `status=PASS` e
`recovery_complete=true`; hashes dos operadores PIF, protocolo e limites do
plano coincidem. A guarda recusa a alteração local de
`scripts/production_databases.py`: o plano ainda corresponde ao HEAD desse
ficheiro, que tem outra proposta não commitada. Não se adotou essa proposta,
mudou o plano para a aceitar, apagou o estado failed ou executou manutenção.
O proprietário desse projeto deve rever a alteração e o plano pelo coordenador
oficial antes da próxima captura; não há prova de perda do backup já concluído.

Na amostra anterior à bateria de testes, pressão CPU/memória era zero e pressão
de IO baixa; havia cerca de 20 GiB de memória disponível e espaço livre suficiente.
Não se fez tuning global, limpeza de caches ou terminação de aplicações/workloads
do utilizador. Um ensaio de interface iniciado nesta retoma foi interrompido.

## Validação

Passaram 13 testes Proton com relógio/rede simulados e 14 testes Lua de workspaces,
incluindo atraso da dock, ligação intermitente, ausência de NTP, seleção do
terminal vazio e preservação dos outros workspaces. Ruff dos Python alterados,
validação estrutural e diff-check passaram. Não houve auth/RTC/VPN reais nos
testes unitários. As consultas e aplicações na estação estão delimitadas acima.

A repetição completa passou: 2074 testes em 142,785 segundos, com 28 dispensas
dos ambientes opcionais. A primeira execução encontrou a nova fonte SYSTEM
ainda fora do índice usado pela fixture Git sintética. Incluiu-se a fonte no
índice e repetiu-se a suite, preservando os testes e controlos existentes.
