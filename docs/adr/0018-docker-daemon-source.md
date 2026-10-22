# ADR 0018 — Fonte Docker revista, um escritor e ativação separada

Estado: aceite para preparação no repositório; aplicação nativa pendente de autorização.

## Problema e alternativas

/etc/docker/daemon.json combina preferências globais e registo NVIDIA. nvidia-ctk
sabe compor esse registo; dockerd sabe validar opções. Nenhum deles oferece o
histórico, locks, backup e recuperação já presentes no gestor system. Um template
Ansible paralelo ou chamadas de nvidia-ctk diretamente no destino criariam dois
escritores. Gerir apenas algumas chaves exigiria outro contrato de merge no
gestor privilegiado, sem necessidade demonstrada para esta pequena fonte revista.

## Decisão

A fonte autoritativa é domains/containers/files/etc/docker/daemon.json, mapeada por
manifests/system.json para o destino Linux normal. O grupo docker-daemon é opt-in,
sem instalação implícita de pacotes, enable, restart, reload ou mudança de socket.
system.py/system_root.py são o único escritor previsto. Ansible não gere o alvo.
nvidia-ctk compõe apenas cópias de trabalho; um resultado só entra na fonte após
revisão do diff, teste e passagem pelo mesmo gestor. Não há composição no apply.

A revisão escolhe conservar logging local com limites de 50m e três ficheiros,
o registo opcional nvidia-container-runtime sem mudar o runtime default, e o campo
buildkit já existente. A aceitação deste último pelo parser não prova que tenha
efeito na versão atual; removê-lo ou mudar builders exige revisão separada.
Não se transportam flags de rede/storage, API, credenciais ou dados dos projetos.

O contrato é de **ficheiro completo**. Campos/runtimes locais adicionais não são
fundidos automaticamente: antes de aplicar, rever todos os campos e os escritores
externos, e recusar a adoção se a máquina precisar de um ficheiro partilhado ou
privado sem contrato próprio. capture=false proíbe captura antes de qualquer
leitura comum ou privilegiada. Uma alteração legítima é revista na fonte; não se
resolve um conflito copiando cegamente o ficheiro ativo para o Git.

O preflight valida só o alvo exato com dockerd --validate, candidato privado
limitado a 128 KiB e JSON não ambíguo. Bubblewrap tem namespaces separados,
ambiente limpo, /usr read-only e apenas o candidato read-only; sem HOME, sockets,
rede, /etc ou /var do anfitrião. Ausência de ferramentas/namespace, timeout ou
rejeição bloqueia toda a transação antes de backups/destinos. Não existe fallback.
O mesmo verificador serve o plano. A implementação fixa fica no helper stdlib,
sem importar módulos adicionais para a fronteira privilegiada.

## Migração e recuperação

Adicionar a declaração não instala o ficheiro. O catálogo mostra fonte desejada
opt-in, sem afirmar que o daemon a carrega ou que a adoção local ocorreu. Validar
flags/--config-file do serviço e conflitos antes da autorização, incluindo runtime
NVIDIA instalado e compatibilidade com workloads. A ativação e eventual restart
precisam de plano específico; nunca usar um apply global para os testar.

Conservar locks, journals e backups legados. O gestor guarda bytes anteriores em
cópia 0600, modo e uid/gid; usa escrita atómica e restorecon. Rollback/recover
repõem o ficheiro e preservam edições posteriores com status kept. Os journals
não guardam o JSON. Não se promete preservar ACLs/xattrs arbitrários nesta camada;
esses atributos exigem revisão antes de aplicar. Recuperar o ficheiro não restaura
configuração já carregada, containers, redes ou dados. Não há reconciliação periódica.

## Validação e limites

[Ensaios e operação](../../domains/containers/DOCKER-CONFIG.md),
[contrato system](../SYSTEM.md), [recuperação](../RECOVERY.md).
Fixtures temporárias cobrem os caminhos de falha, captura, transação, conflito e
interrupção. Parser/compositor nativos em sandbox provam apenas o candidato;
não provam daemon ativo, flags reais, boot, SELinux aplicado, runtime/GPU ou workloads.
