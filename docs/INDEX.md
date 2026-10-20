# Índice da estação

Começar por [utilização](GETTING-STARTED.md), [arquitetura](ARCHITECTURE.md) e
[ADR da organização](adr/0001-domain-management.md) e
[migração de todas as fontes](adr/0002-complete-source-domains.md).
Continuação: [conciliação e instalações manuais](adr/0003-reviewed-reconciliation.md).
[Recuperação após reboot](adr/0004-recovery-after-reboot.md) documenta a garantia
adicional e a compatibilidade dos journals.

| Necessidade | Guia |
| --- | --- |
| Consultar componentes, origens e relações | [Operações](OPERATIONS.md) |
| Rede, Proton/Tailscale, firewall e DNS | [Domínio físico de rede](../domains/networking/README.md) |
| Segurança e autenticação | [Domínio](domains/security.md), [controlos do repositório](SECURITY.md) |
| Serviços e Cockpit | [Domínio](domains/services.md), [gestor privilegiado](SYSTEM.md) |
| Dependências efetivas de serviços | [Consulta systemd limitada e datada](../domains/services/README.md#dependências-efetivas) |
| Quem gere o ficheiro, a ativação e o runtime de uma unidade | [Responsabilidade por unidade](../domains/services/README.md#responsabilidade-por-unidade) |
| Que ficheiros carregados correspondem às fontes Git | [Inspeção live de caminhos e limites](../domains/services/README.md#ficheiros-carregados-versus-declarações) |
| De onde vêm montagens e autostarts gerados | [Entradas, generators e saídas dinâmicas](../domains/services/README.md#unidades-geradas-e-configurações-de-origem) |
| Pacotes e tooling | [Domínio](domains/packages.md) |
| Que aplicação fornece um binário | [Proveniência por nome e âmbito](../domains/packages/README.md#origem-de-executáveis) |
| Containers e projetos | [Domínio](domains/containers.md) |
| Hardware e energia | [Domínio](domains/hardware.md), [diagnóstico](HARDWARE.md) |
| Fontes de boot, argumentos e recuperação | [Contrato do domínio system](../domains/system/BOOT.md) |
| Desktop | [Domínio](domains/desktop.md), [guia existente](DESKTOP-GUIDE.md) |
| Recuperar | [Recuperação](RECOVERY.md), [restauro completo](RESTORE.md) |
| Cobertura, auditoria e fases seguintes | [Baseline](AUDIT-2026-10-20.md), [cobertura](COVERAGE.md) |
| Aceitação da entrega integral | [Contrato e pendências](DELIVERY.md) |
| Ensaiar restauro em Fedora isolado | [Contentor](../automation/testing/README.md), [VM com reboots e recover](../automation/testing/VM.md) |
| Escolha de ferramentas | [Avaliação](TOOLS.md) |
| Manter fontes e preferências | [Gestão existente](WORKSTATION.md), [manutenção](MAINTENANCE.md) |

Catálogo vivo: `./sysworkspace list components`; tabela gerada:
`./sysworkspace docs`; JSON: `./sysworkspace docs --json`.
Não guardar cópias geradas independentes como novas fontes de verdade.

Domínios adicionais: [sistema](../domains/system/README.md),
[storage](../domains/storage/README.md), [desenvolvimento](../domains/development/README.md)
e [automação](../domains/automation/README.md). `paths --domain NOME` mostra as origens reais.
