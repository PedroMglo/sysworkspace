# Perfil de energia em bateria

Escolha do utilizador em 21-11-2026: ao retirar o carregador selecionar Balanced;
a poupança automática começa aos 20% de carga, inclusive. Na corrente mantém-se
Performance. O DMS gere os três estados através de PowerProfiles.

O limite pode ser alterado nas definições DMS, em Bateria → Alerts → Low threshold.
Em Power profiles, manter Auto power saver ativo, Profile on battery=Balanced e
Profile on AC=Performance. O limite usa a carga real da bateria, independentemente
de uma eventual escala visual pelo limite de carga.

## Causa confirmada e correção

O asusd 6.5.0 tinha `platform_profile_on_battery: Quiet` e a troca automática
ativa em `/etc/asusd/asusd.ron`. A primeira correção mudou esse perfil para
Balanced e ativou a poupança DMS aos 20%, mantendo os perfis automáticos DMS vazios.
Essa correção foi insuficiente: na retirada real do carregador às 20:14:14,
os registos ASUS confirmaram Balanced no firmware, mas o daemon PowerProfiles
continuou em performance, sem holds. A leitura simultânea confirmou firmware
balanced, governor powersave e EPP balance_power, com ActiveProfile=performance.

O firmware e ActiveProfile são estados distintos. A configuração atual delega
as transições no DMS, que escreve no daemon PowerProfiles, e desativa as duas
trocas automáticas ASUS. As preferências ASUS Balanced/Performance ficam guardadas,
sem serem executadas nas transições. Não alterar governors, EPP, ventoinhas,
limites de carga ou afinações GPU como parte desta correção.

## Reproduzir e rever

As preferências revistas estão na fonte `settings.json` de desktop e nas
`json_keys` do manifesto HOME:

| Preferência DMS | Valor | Efeito |
| --- | --- | --- |
| acProfileName | "2" | Performance na corrente |
| batteryProfileName | "1" | Balanced ao retirar o carregador |
| batteryAutoPowerSaver | true | Poupança automática em descarga |
| batteryLowThreshold | 20 | Limite de carga real para a poupança |

Rever `python3 scripts/manage.py plan --target .config/dms/settings.json` antes
de aplicar a fonte. Se houver outras diferenças locais, aplicar apenas estas
quatro preferências pela API nativa, preservando o restante ficheiro:

```sh
dms ipc call settings get acProfileName
dms ipc call settings get batteryProfileName
dms ipc call settings get batteryLowThreshold
dms ipc call settings get batteryAutoPowerSaver
dms ipc call settings set acProfileName 2
dms ipc call settings set batteryProfileName 1
dms ipc call settings set batteryLowThreshold 20
dms ipc call settings set batteryAutoPowerSaver true
```

Registar antes os valores anteriores. Para desativar apenas as trocas concorrentes
ASUS, usar os setters nativos, que persistem a preferência sem substituir o RON:

```sh
busctl --system get-property xyz.ljones.Asusd /xyz/ljones xyz.ljones.Platform ChangePlatformProfileOnBattery
busctl --system get-property xyz.ljones.Asusd /xyz/ljones xyz.ljones.Platform ChangePlatformProfileOnAc
busctl --system set-property xyz.ljones.Asusd /xyz/ljones xyz.ljones.Platform ChangePlatformProfileOnBattery b false
busctl --system set-property xyz.ljones.Asusd /xyz/ljones xyz.ljones.Platform ChangePlatformProfileOnAc b false
```

Confirmar false nas duas propriedades e nos campos RON correspondentes.
Não capturar o RON completo: inclui comandos locais e afinações de hardware
fora deste pedido. A API conserva esses campos e dispensa restart do daemon;
este procedimento é a fonte revista dessa parte da alteração.

Se a máquina já estiver em descarga acima dos 20%, aplicar uma vez
`powerprofilesctl set balanced`. Aos 20% ou menos, manter power-saver.
Consultar sempre a carga antes de decidir essa correção runtime. Mudar uma
preferência DMS não substitui a observação de uma transição de alimentação.

## Recuperação

Antes desta segunda correção, os dois perfis DMS eram vazios, Auto power saver
estava ativo e o limite era 20. As duas trocas ASUS estavam ativas, com Balanced
em bateria e Performance na corrente. Para repor esse estado, definir os dois
perfis DMS para a string vazia pela API e repor true nos dois setters ASUS.
Para o estado original anterior à primeira correção, repor também
`asusctl profile set --battery quiet` e desativar batteryAutoPowerSaver.

Repor o perfil ativo é uma decisão separada, através de `powerprofilesctl set`.
Reverter fontes Git não executa essas ações runtime. As alterações não exigem
restart do DMS/ASUS nem reinstalação de pacotes.

## Verificação

Na aplicação corretiva, o DMS confirmou AC="2", bateria="1", poupança automática
ativa e limite 20. ASUS confirmou as duas trocas automáticas desativadas e
persistidas. O perfil corrente foi explicitamente reposto para balanced enquanto
a bateria descarregava acima dos 20%. Depois da correção, o utilizador confirmou
ter ligado/retirado o carregador e que passou a Balanced. A monitorização do
agente não captou esse ciclo; esta validação física é o relato explícito do
utilizador, complementado pela leitura final do daemon. A descarga até aos 20%
ainda não foi observada. Não escrever percentagens sysfs nem substituir
ficheiros de hardware para simular esses eventos.

As verificações estruturais (`scripts/check.py`), os 26 testes de perfis,
os cinco testes de namespace DMS, os dez testes de restauro e Ruff sobre o
teste alterado passaram. Estes ensaios isolados não provam o ciclo físico.
A suite completa da primeira correção tinha falhas de ambiente/sandbox e uma
divergência anterior de hashes Coucou; não se alteraram esses componentes.
