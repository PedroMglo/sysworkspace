# Perfil de energia em bateria

Escolha do utilizador em 21-11-2026: retirar o carregador deve selecionar
Balanced; a poupança automática deve começar apenas aos 20% de carga, inclusive.
O limite pode ser alterado nas definições DMS, em Bateria → Alerts → Low threshold.
Em Power profiles, manter Auto power saver ativo. O limite usa a carga real da
bateria, independentemente de uma eventual escala visual pelo limite de carga.

## Causa e autoridades

O asusd 6.5.0 tinha `platform_profile_on_battery: Quiet` e
`change_platform_profile_on_battery: true` em `/etc/asusd/asusd.ron`.
O perfil Quiet corresponde a power-saver no backend instalado. O DMS tinha
os perfis automáticos AC/bateria vazios e Auto power saver desativado.

O asusd continua responsável pela transição AC/bateria, agora para Balanced.
O DMS faz a passagem para power-saver quando a carga em descarga atinge o limite.
Não configurar também batteryProfileName no DMS: isso duplicaria a decisão da
transição e poderia competir com a política ASUS. A escolha ASUS na corrente
é preservada.

## Reproduzir e rever

As preferências DMS revistas estão na fonte `settings.json` de desktop e nas
`json_keys` do manifesto HOME: `batteryAutoPowerSaver=true` e
`batteryLowThreshold=20`. Antes de aplicar essa fonte completa, rever:

```sh
python3 scripts/manage.py plan --target .config/dms/settings.json
```

Se houver outras diferenças locais nesse ficheiro, aplicar apenas estas duas
preferências através da API nativa, em vez de repor todas as preferências DMS:

```sh
dms ipc call settings get batteryLowThreshold
dms ipc call settings get batteryAutoPowerSaver
dms ipc call settings set batteryLowThreshold 20
dms ipc call settings set batteryAutoPowerSaver true
```

Registar os dois valores anteriores para recuperação. Para o hardware ASUS,
consultar primeiro a API e usar o setter nativo, que persiste apenas a preferência
selecionada sem substituir o ficheiro RON completo:

```sh
busctl --system get-property xyz.ljones.Asusd /xyz/ljones xyz.ljones.Platform PlatformProfileOnBattery
asusctl profile set --battery balanced
```

Verificar `PlatformProfileOnBattery` (Balanced=0 nesta versão),
`ChangePlatformProfileOnBattery=true` e a linha correspondente no RON.
Não capturar o RON completo: inclui comandos locais e afinações de hardware
que não fazem parte desta escolha. A API nativa conserva esses campos e dispensa
restart do daemon. Este procedimento é a fonte revista dessa parte da alteração.

Se a máquina já estiver em descarga acima dos 20% e continuar em poupança,
aplicar uma vez `powerprofilesctl set balanced`. Aos 20% ou menos, manter
power-saver. Consultar sempre a carga antes de decidir essa correção runtime.

## Recuperação

Nesta intervenção, o perfil ASUS anterior era Quiet e Auto power saver era false.
Para os repor explicitamente, usar `asusctl profile set --battery quiet` e
`dms ipc call settings set batteryAutoPowerSaver false`; o limite anterior já
era 20 por omissão. Repor o perfil ativo é uma decisão separada, através de
`powerprofilesctl set power-saver`, se esse for o estado pretendido.
Reverter fontes Git não executa estas ações runtime.

## Verificação

Aplicado pelas APIs nativas, sem restart: ASUS confirmou
`PlatformProfileOnBattery=0` (Balanced) e a troca em bateria ativa; o ficheiro
RON persistiu Balanced. `PlatformProfileOnAc=1` (Performance) foi preservado.
DMS confirmou `batteryLowThreshold=20` e `batteryAutoPowerSaver=true`; o seu
serializador guarda o booleano e omite o limite por coincidir com o default 20.
O perfil ativo confirmou balanced, em descarga acima dos 20%.

Não se retirou/religou fisicamente o carregador nem se aguardou a descarga até
aos 20%. Esses dois eventos continuam por observar; não se escreveram percentagens
sysfs nem se substituíram ficheiros de hardware para os simular.
