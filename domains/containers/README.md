# Containers e virtualização

Sysworkspace declara instalação global de runtimes/ferramentas nos grupos
`docker` e `virtualizacao`. Projetos conservam Compose, redes, imagens, volumes,
dados, ambientes e máquinas virtuais. O catálogo classifica o componente como
EXTERNAL e liga-o às declarações globais existentes.

[AI Local/Symbiont ignorados por decisão atual](AI-LOCAL.md) preserva instalações e histórico. A referência relaciona o bridge Ollama e a telemetria
externos com os ficheiros globais já geridos, mantendo geração e workloads nos
projetos. `inspect ai-local` e `paths ai-local` mostram essa fronteira e as lacunas.

[Docker Sandbox](DOCKER-SANDBOX.md) tem candidato RPM manual verificável com
prepare docker-sbx; a revisão não instala o pacote nem acede aos seus workloads.

[Lazydocker](LAZYDOCKER.md) tem candidato tar.gz verificável por prepare
lazydocker-native, sem iniciar a TUI ou consultar daemons. As preferências locais
e os workloads conservam as suas políticas e gestores anteriores.

[Controlos do anfitrião](HOST.md) separa docker-host, podman-host e libvirt-host:
inspect, paths e consulta live reutilizam os adaptadores systemd/RPM existentes.
A seleção de 47 unidades mantém os workloads nos projetos. A [fonte Docker/NVIDIA](DOCKER-CONFIG.md)
é revista e opt-in, com parser nativo no plano/preflight, captura proibida e
recuperação pelo gestor system; adoção nativa e configuração efetiva por validar.
As [políticas da conta](HOST.md#namespaces-da-conta-e-restauro-privado) preservam
containers/libvirt/Boxes/virt-viewer, sem captar ligações, credenciais ou workloads.

[Permissões USB para libvirt](LIBVIRT-USB.md) têm uma fonte própria e grupo system
opt-in, separados da montagem do SSD e dos guests. O plano/preflight valida a
regra sem eventos; permissões por grupo, ACL de sessão e passthrough são âmbitos
distintos. A fonte preserva a ordenação nativa, sem reload/trigger ou adoção de contas.

Consultar inspect containers, list packages e audit: a sonda apenas lista
entradas de diretórios de integração Quadlet/Docker/libvirt e serviços/timers.
Não executa podman/docker/virsh, evitando inicializar storage, arrancar daemons ou
ler contextos autenticados. A ausência de diretório não prova ausência de workloads.
O inventário de workloads, volumes e redes está deliberadamente pendente de um
contrato de metadados com cada projeto, sem leitura dos respetivos dados.

Alterar runtimes via gestor de pacotes; qualquer configuração global futura exige
owner exclusivo, plano e rollback antes de adoção. Serviços globais existentes
não declarados continuam observações. Não reiniciar runtimes para validar o catálogo.
Recuperação de dados pertence ao projeto; [limites](../../docs/RECOVERY.md).
