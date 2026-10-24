# OpenLogi: preferências, unidade e ativação

O pacote openlogi instala os binários e a unidade vendor em
/usr/lib/systemd/user/openlogi-agent.service. No contrato upstream 0.8.3,
o próprio agente cria/remove .config/systemd/user/openlogi-agent.service e chama
systemctl --user enable/disable segundo app_settings.launch_at_login. Também
reabilita a unidade numa reconciliação sem diferenças. Não assumir o comportamento
mais recente de master, que usa outros caminhos e regras de propriedade.

## Autoridade e consulta

- Preferências selecionadas: fragments/openlogi/config.toml e variante portable,
  mapeadas em files.json; gestor HOME, TOML parcial e backup completo.
- Unidade por utilizador e links de ativação: aplicação; não há outra fonte
  integral nem link desejado HOME para esses outputs. O pacote fornece o fallback.
- Limites da sessão Hyprland: drop-in session-lifetime.conf em home/; gestor HOME.
- Regras de acesso ao hardware: grupo peripheral-rules em system.json; gestor
  privilegiado, com aplicação/trigger separados e autorização própria.
- Runtime: systemd; emparelhamentos, identidades e capacidades ficam locais.

`sysworkspace inspect openlogi` reúne estes recursos. `inspect
service:user:openlogi-agent.service --live` consulta caminhos/relações carregados;
`paths service:user:openlogi-agent.service` localiza o input de ativação e o drop-in
sem os transformar numa seleção de apply. A política em applications.json deriva
o booleano do fragmento Git por tomllib, sem abrir HOME ou executar a aplicação.
Não prova conteúdo efetivo, origem do fragmento instalado ou execução do agente.

## Alterar, validar e recuperar

Alterar a preferência na fonte revista e consultar o plano HOME do target exato.
Alterar as restrições da sessão no drop-in. O gestor HOME não inicia clientes,
faz daemon-reload nem reconcilia os outputs da aplicação.

Numa instalação nova, instalar o grupo perifericos, restaurar as preferências e
o drop-in revistos e abrir a GUI localmente quando for apropriado. No Linux, a
GUI pode iniciar o agente quando não está acessível; este materializa a preferência
de autostart. Consultar depois status/enablement e o journal selecionado localmente.
Esta primeira ativação tem efeitos em dispositivos e não foi executada na auditoria.
Falhas de systemctl no agente são best-effort: ficheiro existente não prova enablement.

Retirar as duas declarações HOME não remove a unidade/link existentes. Não é
necessário apagá-los ou reiniciar o agente para adotar o novo contrato. As cópias
atuais são preservadas. A migração e os hashes estão no fixture de políticas HOME.
Journals antigos mantêm destinos/locks e recuperam os recursos históricos mesmo
sem declaração atual. Uma edição posterior da aplicação bloqueia rollback normal;
force pode apagar estado legítimo. Recuperar um histórico antigo pode reintroduzir
o controlo antigo: rever o plano/impacto antes de voltar a iniciar a aplicação.

Referências confirmadas da versão: [reconciliação Linux](https://github.com/AprilNEA/OpenLogi/blob/v0.8.3/crates/openlogi-agent/src/autostart/linux.rs),
[início do agente pela GUI](https://github.com/AprilNEA/OpenLogi/blob/v0.8.3/crates/openlogi-desktop/src/services/ipc/launch.rs),
[unidade do pacote](https://github.com/AprilNEA/OpenLogi/blob/v0.8.3/packaging/linux/systemd/openlogi-agent.service).
São contratos upstream revistos; não demonstram a revisão exata dos bytes do
binário instalado, efeitos HID ou idempotência do cliente real nesta máquina.
