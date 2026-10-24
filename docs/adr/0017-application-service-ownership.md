# ADR 0017 — Outputs systemd de aplicações com um único escritor

Estado: aceite; 21-10-2026. Migração das fontes, sem alterações à sessão ativa.

## Evidência e decisão

O [código Linux do OpenLogi 0.8.3](https://github.com/AprilNEA/OpenLogi/blob/v0.8.3/crates/openlogi-agent/src/autostart/linux.rs)
escreve/remove a unidade por utilizador e habilita/desabilita o serviço conforme
launch_at_login. A ativação também é reconciliada quando o texto da unidade não
muda. A [unidade do pacote](https://github.com/AprilNEA/OpenLogi/blob/v0.8.3/packaging/linux/systemd/openlogi-agent.service)
fornece o fallback. O HOME tinha outra cópia completa e um link .wants desejado,
enquanto o drop-in já reconhecia que o agente reescreve a unidade.

Manter os três escritores perpetuaria o conflito. Transformar apenas a unidade
num seed não resolveria a concorrência no link de ativação. Acrescentar Ansible
como escritor não resolve a propriedade. Atualizar a aplicação para obter outro
contrato de autostart seria uma mudança distinta, sem justificação nesta migração.

Retiram-se as declarações HOME da unidade e do link e remove-se a fonte duplicada.
A aplicação passa a gerir esses outputs. HOME continua responsável pelo input
TOML parcial launch_at_login e pelo drop-in independente session-lifetime.conf.
O pacote e o gestor privilegiado conservam instalação e regras udev, respetivamente.
Não se força a aplicação a usar caminhos novos nem se move um destino Linux.

## Política e consulta

applications.json acrescenta service_policies: scope, unit, preference_target,
preference_key, procedure e os metadados públicos reason/references/reviewed_at.
Cada unidade user só pode ter uma política. O target deve pertencer à aplicação,
ser um fragmento TOML e conter uma folha booleana selecionada; metadados só de
criação não podem controlar a ativação. O valor continua exclusivamente na fonte
HOME; a política só referencia o seu caminho segmentado.

application_services valida as fontes revistas por tomllib e projeta a política
depois dos contratos de serviços. Não lê HOME, consulta systemd, carrega TOML Kit
ou executa clientes. Recusa uma unidade/máscara/link/ação de ativação já geridos
por outro contrato e preserva os drop-ins independentes. O âmbito explícito é o
perfil original; paths --profile portable resolve a fonte de consulta do outro
perfil, sem alegar intenção/estado efetivos mesclados.

As relações application-service-policy e activation-input têm evidência declarada
e effective=false. paths localiza o input a partir dessa relação, sem alargar
catalog.members ou a seleção de deployment. inspect openlogi reúne pacote,
preferências, serviço, drop-in e udev. Não cria uma segunda declaração de instalação.

A política administrativa atribui o fragmento base à aplicação e expressa o input
de ativação. Origem histórica do fragmento, outros drop-ins não inspecionados e
runtime continuam desconhecidos. A revisão de origem/configuração do serviço
permanece na fila: esta mudança não força o contador a descer.

## Migração e recuperação

Retirar entradas não remove ficheiros da máquina. O agente atual, a unidade e o
link ficam intactos, sem daemon-reload ou restart. Os dois --target antigos passam
a ser recusados para novas operações HOME; usar inspect/paths e o input de
preferências. Uma aplicação nova exige a primeira ativação local descrita em
[OPENLOGI](../../domains/hardware/OPENLOGI.md), cujos efeitos HID não são simulados
como se fossem comprovados. A existência da unidade não prova enablement bem sucedido.

O fixture reviewed-home-policy-changes.json conserva contratos/hashes e posições
históricas das duas retiradas. A baseline original não é reescrita. Os testes
reconstituem essa comparação incluindo somente as retiradas explicitamente revistas.
Journals de HOME gravam os seus próprios targets/bytes/metadados: a recuperação
atual não depende de os targets continuarem no manifesto. Caminhos/locks/schema
mantêm-se. Testes provam rollback após a retirada e conflito com uma edição
posterior da aplicação; forçar um histórico pode reintroduzir a política antiga.

O ensaio em temporários/VM não inicia OpenLogi, programas capturados ou devices.
Confirma a preservação dos outputs existentes, a sua ausência numa instalação
HOME nova, a restauração dos inputs/drop-in e recuperação dos históricos.
Reverter o contrato exige rever as duas entradas e a concorrência com o cliente;
não basta restaurar a cópia antiga e afirmar que existe um escritor exclusivo.
