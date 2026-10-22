# Docker Sandbox no anfitrião

O RPM docker-sbx observado reporta Docker, origem DNF @commandline e build el8.
A receita recipes/docker-sbx-rpm.json aponta para o candidato oficial Linux amd64
Rocky Linux 8 da release correspondente. Compatibilidade com esta workstation Fedora
e origem histórica da instalação não são provadas por essa correspondência.

`sysworkspace inspect app:docker-sbx` localiza o candidato; `inspect observed-package:docker-sbx`
mantém a revisão aberta. RPM/DNF gere o pacote. KVM, permissões, serviços e integração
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
