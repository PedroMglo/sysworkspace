# ADR 0020 — Serviço base Ollama opt-in e validação nativa de unidades

Estado: aceite para preparação no Git; aplicação nativa não autorizada nesta etapa.

## Problema e alternativas

O runtime global manual tem um candidato upstream fixado, mas isso não restaura
a conta, bibliotecas ou serviço. O fragmento base local tem os oito valores
públicos do template upstream v0.24.0 e uma atribuição Environment apenas de PATH.
Esse PATH inclui segmentos fora dos prefixos públicos revistos; não o capturar.
A coincidência do template não prova quem executou o instalador histórico.

Ansible unarchive reconhece tar.zst, mas tem check/diff parciais e não oferece
operações seguras de ficheiro segundo o seu contrato. Também não remove ficheiros
estranhos ao arquivo. Usá-lo diretamente nos prefixos nativos não resolve a
recuperação conjunta do binário/bibliotecas. Uma role copy para o serviço duplicaria
o gestor system, que já tem escrita atómica, locks, backup, rollback e recover.
O instalador upstream pode remover bibliotecas, criar grupos, instalar drivers e
reiniciar serviços; não é um plano nem a ferramenta de auditoria.

## Decisão e fonte única

O fragmento revisto vive em domains/services/files/etc/systemd/system/ollama.service,
com destino Linux normal declarado em manifests/system.json. system é o único
gestor previsto desse ficheiro. O grupo novo ollama-service é opt-in, sem depends
de uma unidade já instalada, sem instalação de pacote/conta e sem enable/start/
restart. Há daemon-reload condicional quando o ficheiro muda, incluindo recuperação.
WantedBy descreve a possibilidade de enablement; não declara que deva ser ativado.

A fonte escolhe PATH público fixo em vez do ambiente herdado da sessão. Conserva
ExecStart absoluto, conta/grupo, restart e relação After revistos. Não define
OLLAMA_HOST, modelos ou parâmetros de workloads. O grupo ollama existente conserva
o override de afinação e o seu restart condicional, sem alteração do contrato.
90-ai-local.conf e bridge continuam nos projetos. Não voltar a executar install.sh
sobre o serviço gerido; uma mudança de ferramenta/owner exige revisão explícita.

capture=false proíbe copiar o fragmento ativo para esta fonte, incluindo com sudo.
Uma mudança legítima é revista no Git. O componente ollama reúne os dois grupos,
serviço e candidato manual, sem declarar o bundle instalado por este grupo.

## Validação e compatibilidade

O campo opcional validation=systemd-unit seleciona validação de uma unidade service
completa diretamente em /etc/systemd/system. Plan e preflight usam a mesma função
stdlib do helper privilegiado. O parser é systemd-analyze verify, com man desativado
e avisos do candidato como erro (--recursive-errors=no, systemd 250+). A cópia privada tem basename original, limite de
128 KiB, sem NUL e timeout de 30 s. Bubblewrap tem namespaces separados, capabilities
removidas, /usr read-only, /usr/share oculto, /run e /tmp privados, /etc vazio e só
o candidato read-only. Não há rede, HOME, sockets, contas ou drop-ins da estação.

Nome/contrato inválidos, ferramenta/namespace ausentes, timeout ou rejeição impedem
a transação antes de backups/destinos. Nenhum fallback executa o parser fora da
sandbox. O plano não prova conta/grupos, libraries, GPU, modelo, listener, ambiente
fundido, disponibilidade no próximo boot ou funcionamento do serviço. A resolução
do executável usa o /usr visível; runtime ausente pode bloquear a validação.
Dry-run mostra validation mas explicita preflight_performed=false.

A extensão mantém payload/journal versão 2 e todos os paths/locks históricos.
Payloads sem validation conservam o contrato antigo. Usar o gestor atualizado
para os manifestos novos: versões antigas não impõem esta validação opcional.
Não alterar ou migrar journals antigos para lhes acrescentar garantias ausentes.

## Migração, recuperação e prova

Adicionar a fonte não altera o Fedora ativo. O plano nativo mostra UPDATE porque
o PATH desejado difere. Antes de autorizar, rever necessidades dos clientes, conta,
runtime, dependências fora do PATH público e configuração efetiva de todos os
drop-ins. Não aplicar o grupo default ollama como parte desta adoção seletiva.

O gestor guarda bytes anteriores em backup 0600, modo e uid/gid, escreve de forma
atómica e usa restorecon. Rollback/recover conservam edições posteriores e usam o
mesmo lock/histórico. Não prometem recuperar ACLs/xattrs arbitrários, bibliotecas,
contas, modelos ou configuração já carregada. Ver [contrato system](../SYSTEM.md)
e [operação Ollama](../../domains/services/OLLAMA.md).

Fixtures temporárias provam falhas antes da escrita, idempotência, backups privados,
rollback/recover e conflito posterior. O parser nativo aceitou os dois candidatos
válidos e recusou falta de ExecStart/binário e uma diretiva desconhecida. O plano passou e o hash nativo ficou
inalterado. Não foi iniciado/reiniciado serviço ou executado o binário pelo parser.

Fontes primárias: [template e efeitos do instalador fixado](https://github.com/ollama/ollama/blob/v0.24.0/scripts/install.sh),
[limites de unarchive](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/unarchive_module.html),
[verificação systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html#verify%20FILE%E2%80%A6).

## Prova privilegiada posterior — 23-10-2026

O [cenário ollama-service](../../automation/testing/VM.md#serviço-ollama-com-bundle-público-e-conta-descartável)
passou bundle root/labels, conta sintética, aplicação/idempotência pelo mesmo
gestor e API privada após reboot. Rollback/recover da unidade e recuperação das
tabelas ativas/inventário RPM passaram no guest Enforcing. O writer e o âmbito
do grupo não mudaram: setup do runtime/conta e drop-in /run pertencem apenas ao
fixture. Não há novo instalador nativo, ativação declarada, gestão de modelos,
prova de upgrade ou power loss do par binário/bibliotecas.

A extensão posterior passou também o grupo separado ollama: drop-in derivado da
mesma fonte, try-restart com consumidor privado ativo/inativo e recuperação após
reboot com outra InvocationID e preferências retiradas. São dois journals/grupos
do mesmo gestor, sem transferir a afinação para a unidade base ou para Ansible.
A API vazia não prova efeitos dos parâmetros em GPU/inferência.
[Evidência e limites](../VALIDATION.md#afinação-ollama-e-restart-nativo--23-10-2026).
