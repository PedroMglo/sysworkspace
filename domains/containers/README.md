# Containers e virtualização

Sysworkspace declara instalação global de runtimes/ferramentas nos grupos
`docker` e `virtualizacao`. Projetos conservam Compose, redes, imagens, volumes,
dados, ambientes e máquinas virtuais. O catálogo classifica o componente como
EXTERNAL e liga-o às declarações globais existentes.

Consultar `inspect containers`, `list packages` e `audit`: a sonda apenas lista
entradas de diretórios de integração Quadlet/Docker/libvirt e serviços/timers.
Não executa podman/docker/virsh, evitando inicializar storage, arrancar daemons ou
ler contextos autenticados. A ausência de diretório não prova ausência de workloads.
O inventário de workloads, volumes e redes está deliberadamente pendente de um
contrato de metadados com cada projeto, sem leitura dos respetivos dados.

Alterar runtimes via gestor de pacotes; qualquer configuração global futura exige
owner exclusivo, plano e rollback antes de adoção. Serviços globais existentes
não declarados continuam observações. Não reiniciar runtimes para validar o catálogo.
Recuperação de dados pertence ao projeto; [limites](../../docs/RECOVERY.md).
