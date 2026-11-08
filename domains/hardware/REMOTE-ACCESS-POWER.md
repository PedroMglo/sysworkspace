# Acesso remoto com o portátil ligado à corrente

Escolha do utilizador em 08-11-2026: manter o sistema acordado na corrente,
com bloqueio automático e ecrãs apagados, para disponibilizar Tailscale e serviços.

O grupo opt-in `remote-access-power` instala
`/etc/systemd/logind.conf.d/60-remote-access-ac.conf` com
`HandleLidSwitchExternalPower=lock`. Fechar a tampa na corrente bloqueia a sessão
sem pedir suspensão. A política de tampa em bateria continua `suspend` e a
política docked existente continua `ignore`. Suspensão manual continua disponível.

A preferência DMS revista `acSuspendTimeout=0` explicita a ausência de suspensão
por inatividade na corrente; `acLockTimeout=600` bloqueia após dez minutos e
`acPostLockMonitorTimeout=60` apaga os ecrãs um minuto depois. Em bateria,
`batterySuspendTimeout=900` mantém suspensão após quinze minutos. DMS tem de
estar em execução para aplicar os seus temporizadores e integrar o bloqueio
logind (`loginctlLockIntegration=true`, valor por omissão instalado).

## Aplicação e recuperação

Rever `python3 scripts/system.py plan --group remote-access-power`, aplicar com
`python3 scripts/system.py apply --group remote-access-power` e executar
`sudo systemctl reload systemd-logind` (suportado nesta versão, sem reiniciar a
sessão). As preferências DMS têm fonte parcial no manifesto HOME; na sessão
ativa usar `dms ipc call settings set acSuspendTimeout 0`, sem substituir o
resto das preferências da aplicação.

Para desfazer a parte do sistema, selecionar o journal desta tarefa em
`python3 scripts/system.py rollback DIR` e voltar a recarregar logind.
A preferência AC anterior já era efetivamente zero por omissão; o novo campo
apenas a torna explícita e reproduzível.

## Verificação em 08-11-2026

O apply criou apenas o drop-in, com backup/journal transacional. Após reload,
D-Bus confirmou `HandleLidSwitchExternalPower=lock` e `HandleLidSwitch=suspend`.
DMS confirmou AC suspend=0, lock=600, ecrãs após lock=60 e battery suspend=900.
Tailscale permaneceu ligado e o ping ao peer pif-host respondeu.
Não se simulou fechar a tampa, retirar alimentação ou esperar os temporizadores;
o ensaio físico de longa duração continua por verificar.
