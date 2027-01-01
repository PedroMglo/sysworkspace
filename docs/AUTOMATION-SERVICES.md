# Automação pessoal: fronteira com projetos

n8n, Windmill e as respetivas dependências pertencem ao projeto
`~/_projects/automation-stack`. Compose, imagens, ambientes, databases, roles,
certificados, secrets, volumes e dados têm essa autoridade. A instância
PostgreSQL usada está na VM Contabo e pertence ao seu gestor. As fontes Fedora
do SysWorkspace excluem a instalação, as unidades e as sondas do PostgreSQL
local. Inventário e restauro do Fedora funcionam sem consultar a VM.

| Responsabilidade | Autoridade |
| --- | --- |
| Runtime global Docker/Podman e integração do anfitrião | sysworkspace, apenas onde declarados |
| Aplicações, redes/limites de containers, PostgreSQL e persistência | repositórios/gestores dos projetos |
| Backup, atualização e recuperação dos workloads | README/OPERATIONS do projeto |
| Contas web e credenciais | gestão privada existente; sem cópias em sysworkspace |

A observação de 18/10/2026 registou interfaces em loopback: n8n em
`http://localhost:5678` e Windmill em `http://localhost:8000`. Não é uma garantia
sobre o estado atual nem uma declaração de portas/firewall a aplicar. Essa
intervenção não requereu novos RPM, ferramentas globais ou unidades do anfitrião.

Consultar o README e `OPERATIONS.md` do projeto para estado, recursos, recuperação
ou testes autenticados. Não criar bases de dados, contas ou certificados a partir
de um restauro sysworkspace. Integrações futuras com Coucou devem usar um contrato
explícito e continuar a conservar código e dados no respetivo projeto.

Esta referência substitui a duplicação de detalhes internos no catálogo do host.
A informação histórica importada provém da revisão local d5e1da6; a branch original
continua preservada. Não foram inspecionados ou alterados os workloads nesta migração.

## PIF e Knowledge Base pessoal — retirados

Decisão do proprietário em 24-12-2026: serviços legados descontinuados.
Não utilizar as receitas anteriores; o [aviso PIF](PIF-TAILNET.md) remete para
histórico Git. As novas integrações pertencem aos consumidores PedroMglo-Labs
e gestores existentes. O sysworkspace observa as unidades de projeto e
preserva apenas a integração de anfitrião revista (ver #78).
