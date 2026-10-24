# Docker Sandbox no anfitrião

O RPM docker-sbx observado reporta Docker, origem DNF @commandline e build el8.
A receita recipes/docker-sbx-rpm.json aponta para o candidato oficial Linux amd64
Rocky Linux 8 da release correspondente. Compatibilidade com esta workstation Fedora
e origem histórica da instalação não são provadas por essa correspondência.

`sysworkspace inspect app:docker-sbx` localiza o candidato; `inspect observed-package:docker-sbx`
mantém a observação e a preservação administrativa revista. RPM/DNF gere o pacote. KVM, permissões, serviços e integração
de rede do anfitrião precisam de revisão própria antes de instalar ou atualizar.
O sysworkspace não gere sandboxes, kits, imagens, volumes, credenciais de agentes,
portas ou dados dos workloads. Não executar setup, login, daemon ou sandbox durante a auditoria.

Usar o [procedimento RPM](../packages/MANUAL-RPM.md): `prepare docker-sbx --rpm FILE`
verifica o candidato sem instalação; --json só mostra o comando. Uma transação DNF
é separada e exige plano, autorização e RPM anterior disponível. Backup e recuperação
das sandboxes pertencem ao projeto/utilizador; não limpar dados nem assumir que
um downgrade do pacote reverte os formatos internos ou as alterações de rede.

Fontes primárias: [instalação](https://docs.docker.com/ai/sandboxes/install/),
[arquitetura](https://docs.docker.com/ai/sandboxes/architecture/) e
[release selecionada](https://github.com/docker/sbx-releases/releases/tag/v0.34.0).
O instalador remoto sugerido upstream não é executado pelo sysworkspace.

## Responsabilidade administrativa — 24-10-2026

A [decisão explícita](../packages/MANUAL-RPM.md#preservação-administrativa-dos-pacotes--24-10-2026)
mantém as transações no gestor nativo e aceita o instalador histórico desconhecido,
sem requisito de reinstalação, daemon, acesso KVM ou ativação de rede. O cabeçalho
atual coincide com a identidade candidata; a associação não certifica suporte
Fedora ou os bytes/efeitos instalados. A documentação atual do fornecedor distingue
artefactos Linux de suporte da distribuição; a receita fixada conserva o seu âmbito.
Licença, dependências, permissões e recuperação precisam da revisão da operação
futura. Os projetos/utilizador conservam sandboxes, kits, modelos, imagens, volumes
e dados. Não se executaram setup, login, daemon ou workloads nesta decisão.
