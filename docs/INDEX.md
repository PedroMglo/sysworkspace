# Índice da estação

Começar por [utilização](GETTING-STARTED.md), [arquitetura](ARCHITECTURE.md) e
[ADR da organização](adr/0001-domain-management.md).

| Necessidade | Guia |
| --- | --- |
| Consultar componentes, origens e relações | [Operações](OPERATIONS.md) |
| Rede, Proton/Tailscale, firewall e DNS | [Domínio físico de rede](../domains/networking/README.md) |
| Segurança e autenticação | [Domínio](domains/security.md), [controlos do repositório](SECURITY.md) |
| Serviços e Cockpit | [Domínio](domains/services.md), [gestor privilegiado](SYSTEM.md) |
| Pacotes e tooling | [Domínio](domains/packages.md) |
| Containers e projetos | [Domínio](domains/containers.md) |
| Hardware e energia | [Domínio](domains/hardware.md), [diagnóstico](HARDWARE.md) |
| Desktop | [Domínio](domains/desktop.md), [guia existente](DESKTOP-GUIDE.md) |
| Recuperar | [Recuperação](RECOVERY.md), [restauro completo](RESTORE.md) |
| Cobertura, auditoria e fases seguintes | [Baseline](AUDIT-2026-10-20.md), [cobertura](COVERAGE.md) |
| Escolha de ferramentas | [Avaliação](TOOLS.md) |
| Manter fontes e preferências | [Gestão existente](WORKSTATION.md), [manutenção](MAINTENANCE.md) |

Catálogo vivo: `./sysworkspace list components`; tabela gerada:
`./sysworkspace docs`; JSON: `./sysworkspace docs --json`.
Não guardar cópias geradas independentes como novas fontes de verdade.
