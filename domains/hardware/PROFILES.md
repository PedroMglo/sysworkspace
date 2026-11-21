# Perfis de sessão e energia

`sysworkspace inspect perfil` reúne o helper, unidade de início de sessão,
preferências DMS, plugin, aparência Hyprland e backend. `paths perfil` localiza
as fontes; `dependencies perfil --mermaid` distingue execução, pedidos de cliente
e ordenação systemd. As relações são declaradas, não prova de execução atual.

## Responsabilidades

| Recurso | Autoridade e gestor | Limites |
| --- | --- | --- |
| .local/bin/perfil e perfil-sessao.service | Fontes HOME deste domínio; manage | Instalar o helper não o executa. A unidade é user, ligada à sessão gráfica. |
| DMS acProfileName/batteryProfileName | Folhas vazias selecionadas em settings.json; manage | Exclui troca automática AC/bateria pelo DMS, sem capturar o restante estado. |
| DMS batteryAutoPowerSaver/batteryLowThreshold | Preferências selecionadas em settings.json; manage | Poupança automática aos 20% em descarga; limite ajustável no DMS. A transição ASUS para Balanced tem procedimento próprio em [BATTERY-PROFILE.md](BATTERY-PROFILE.md). |
| Aparência e plugin Perfis | Fontes Hyprland/DMS revistas; manage | Consomem .local/state/hypr/perfil, ou XDG_STATE_HOME equivalente. |
| Estado atual/anterior | Helper e UI local; dinâmico | Não é configuração desejada nem deve ser capturado. |
| power-profiles-daemon | Pacote/backend de sistema; powerprofilesctl é cliente | Outros clientes/holds podem alterar energia runtime. O helper não é dono exclusivo do daemon. |
| performance-run | Helper HOME com powerprofilesctl launch | Pede um hold temporário; não substitui o perfil persistente do utilizador. |

After= em perfil-sessao ordena apenas unidades do mesmo gestor user. Não pode
ordenar power-profiles-daemon.service do gestor de sistema; o pedido passa pelo
cliente/API. A referência user incorreta foi retirada. Na observação de 21-10,
esse nome era not-found no user manager e loaded/active no gestor de sistema.
[systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)
documenta os caminhos separados e a semântica de ordenação;
[API PowerProfiles](https://freedesktop-team.pages.debian.net/power-profiles-daemon/gdbus-org.freedesktop.UPower.PowerProfiles.html)
documenta perfis e holds. Não confundir relação de cliente com After= entre gestores.

## Alterar e validar

Alterar as fontes que paths indica e rever o plano HOME dos targets exatos.
As duas folhas DMS vazias tornam explícita uma intenção antes apenas documentada;
defaults vazios da aplicação não garantem que uma preferência local existente
esteja vazia. Não se adotaram valores observados como requisitos.

`perfil arrancar` reaplica energia e sai de Apresentação. Tenta limpar DND e
inibição independentemente, mesmo se a energia falhar. Retorna 1 se uma operação
necessária falhar, permitindo ao systemd assinalar a falha em vez de aparentar
sucesso com RemainAfterExit. O fallback balanced permanece e é avisado; energia
real e esperada podem diferir. Erros parciais não desfazem alterações de estado,
aparência ou IPC já feitas: o helper de runtime não é uma transação HOME.

Há timeout de 10 s por cliente, espera DMS de 30 s com até uma chamada em curso
e limite de 90 s da unidade, reservando espaço para fallback/reload e ambas as
limpezas. Não foi ativado Restart= automático, que repetiria efeitos na sessão.
Se a limpeza falhar, o estado conserva Apresentação para uma próxima tentativa
explícita ou início de sessão. Não é necessário criar um segundo marcador privado;
os efeitos de energia/IPC já feitos não são desfeitos. Uma falha exige consulta
local e não prova que o bloqueio foi reposto.

Os testes usam mocks e clientes executáveis sintéticos com PATH/HOME isolados,
incluindo falha real do processo do helper e as duas tentativas de limpeza.
A VM executa essa suite sem clientes, daemon de energia, compositor ou IPC reais.
Não iniciar/reiniciar a unidade nativa como ensaio nem consultar o helper sem
rever os seus efeitos: mesmo o estado pede energia atual através do cliente.

## Aplicação e recuperação

O plano/cópia HOME tem backup/rollback; instalar fontes não recarrega o compositor
nem muda energia. Ativar a unidade/helper é um passo separado a rever na sessão.
Rollback de fontes não desfaz energia, holds, inibição ou estado runtime anteriores.
Consultar localmente o estado real antes de uma correção explícita. Não desativar
login, bloqueio ou fatores de autenticação para validar o helper.

A baseline e os contratos antes/depois mantêm-se nos fixtures de políticas HOME
e migração Dux. Destinos, locks e journals existentes não mudam. Não se copiam
dados privados ou estado de energia para o Git.

### Instalação seletiva de 22-10-2026

Depois do plano de dois UPDATE e do parser systemd nativo, o gestor HOME instalou
apenas `.local/bin/perfil` e `.config/systemd/user/perfil-sessao.service`. O journal
schema=3 está aplicado, com os dois registos done; o plano posterior tem zero
alterações e o preflight de rollback valida os dois alvos e metadados suportados.
O backup privado é `repo-20261022-024737-w4qtbm7b` no caminho legado HOME.

Não se executaram o helper, clientes de energia, IPC DMS, reload do compositor ou
ações de serviço. Na leitura antes/depois, a unidade manteve active/exited, PID,
invocação e timestamps; o perfil ACPI permaneceu performance. `NeedDaemonReload`
passou a yes: a unidade carregada conserva a definição anterior até à recarga do
gestor, que não foi feita neste passo. Instalação e recuperação dos ficheiros estão
verificadas; ativação e efeitos completos na sessão continuam por validar.

### Revisão posterior da unidade carregada

Ainda em 22-10-2026, o plano dos mesmos dois targets encontrou zero alterações.
Uma consulta dirigida encontrou NeedDaemonReload=no, TimeoutStartUSec=90 s e
Requisite=graphical-session.target. After conserva dms.service e já não contém
a referência user incorreta a power-profiles-daemon.service. A unidade continua
loaded/active/exited/enabled e sem job; metadados de execução e perfil ACPI
performance permaneceram estáveis durante a consulta. Não se executou reload,
helper, powerprofilesctl, IPC DMS ou qualquer ação de serviço nesta revisão.

A recarga deixou de ser uma pendência observada. Não se conhece o seu momento
ou autor, nem se deduz execução do helper novo a partir do estado active/exited.
Os settings consultados e a conformidade no disco não provam toda a configuração
carregada, energia/holds, aparência, inibição ou limpeza DND na sessão real.

### Comparação do helper entre branches — 23-10-2026

Uma nova consulta drift selecionou apenas o executável declarado perfil, sem
executá-lo ou ler o estado energético/DMS. O modo coincide, mas o conteúdo difere
da fonte desta worktree. A leitura regular limitada confirmou que os bytes nativos
coincidem com home/.local/bin/perfil no commit local
1825ba7162f1f91b2a41872f4af5fb59b90501d3, branch fix/dms-estabilidade;
esse ficheiro também não tinha alterações não commitadas na outra worktree.
Não se copiou, reverteu ou aplicou nenhuma das versões. A comparação não identifica
o instalador histórico nem prova os efeitos de energia, IPC ou locking.

A versão dessa branch acrescenta sincronização com escolhas externas de energia
e serialização das ações. A conciliação futura precisa de preservar esse trabalho,
os seus consumidores/testes e o mapeamento por domínio; um apply da fonte anterior
substituiria uma alteração que já existe em Git. Não usar um contador de drift
para decidir automaticamente qual branch prevalece. A exclusão Coucou/DMS e a
suspensão de commits continuam em vigor. Repetir o plano e preflight de recuperação
depois da revisão conjunta, antes de qualquer instalação autorizada.

### Conciliação da fonte global já versionada

A fonte domains/hardware/home/.local/bin/perfil foi depois conciliada com o
ficheiro do commit local d47b66f7613bac305bfd22cda5ae95f65bd0a10d, preservado em
fix/dms-estabilidade. Não é captura automática do ficheiro ativo: os bytes vêm
da revisão Git existente, cujo hash coincide com a leitura nativa anterior.
O mapeamento HOME, modo 0755, capture, paths de estado e histórico não mudam.
O registo de compatibilidade conserva o payload anterior e fixa o hash novo.

sincronizar acompanha a energia escolhida externamente sem escrever de volta
no daemon de energia. Balanced preserva Apresentação; um modo desconhecido não
altera o estado local. As ações são serializadas pelo lock do próprio helper
em XDG_STATE_HOME/hypr/perfil.lock, ou no fallback HOME/.local/state. Consultas
de estado não criam nem adquirem esse lock. Este lock de runtime é distinto dos
locks/journals de deployment HOME/system, que permanecem nos caminhos legados.

Os quatro testes de sincronização da revisão anterior foram preservados/adaptados
ao source resolver do domínio. Dois controlos adicionais verificam estado sem
escrita/lock e libertação do ficheiro de lock após falha do dispatch. Os 26 testes
da CLI usam HOME temporário e clientes de energia/DMS/compositor simulados; os
cinco testes de layout conservam os contratos históricos original/portable.

O drift nativo selecionado passou a ok, sem escrever o destino, executar o helper
ou criar backup/journal novo. Journals anteriores não foram alterados para
atribuir a esta intervenção a instalação feita por outra sessão; uma recuperação
antiga pode recusar essa edição posterior, conforme o seu preflight. Plugins,
preferências, providers e componentes ativos Coucou/DMS continuam excluídos da
conciliação. Os consumidores dessa outra branch foram preservados, sem os copiar.
Não é uma prova nova de energia, aparência, IPC ou concorrência gráfica real.

## Verificação do perfil de energia do PX13

No checkout que contém a política revista, executar `python3 scripts/workstation.py power-status` ou acrescentar `--json`. A função também está acessível como `sysworkspace power-status` quando o launcher aponta para esse checkout. O comando identifica o SKU pelo DMI e consulta os valores carregados nos serviços e na sessão. As consultas D-Bus usam `--auto-start=no` e as consultas DMS pedem apenas quatro preferências de energia.

O campo `status` compara a escolha ASUS documentada para bateria, Balanced com mudança automática ativa, e as quatro definições DMS com a fonte do desktop deste checkout. Isto inclui o limiar de 20% e os seletores de perfil vazios. A resposta da API DMS permite verificar o limiar mesmo quando o serializador omite o valor por omissão. A escolha ASUS em AC aparece como observação. Nesta plataforma o enum 0 representa Balanced e o enum 1 representa Performance. [Política e procedimento de recuperação](BATTERY-PROFILE.md)

`runtime` mostra o PPD, o perfil escolhido na sessão, a correspondência entre ambos, o perfil ACPI, a alimentação e os limites por grupo de políticas CPUFreq. `automatic_saver_condition` indica se os valores observados satisfazem a condição para poupança automática. Uma escolha manual, um hold ou uma transição podem produzir momentaneamente outro perfil. A leitura isolada não atribui autoria. `historical_2ghz_signature` deteta boost local ligado, máximo CPUInfo superior e máximo de política a 2 000 000 kHz.

Os códigos de saída são 0 para política coerente ou SKU fora de âmbito, 1 para desvio comprovado e 2 para dados de configuração insuficientes. `null` indica que uma observação não ficou disponível. Os dados de runtime contextualizam o resultado de configuração. A execução dispensa rollback.
