# sysworkspace

Gestão declarativa e conhecimento da estação pessoal Fedora: fontes revistas,
inventário, catálogo, relações, planos e recuperação. Estado observado nunca é
adotado automaticamente como configuração desejada.

```sh
./sysworkspace coverage
./sysworkspace paths --domain networking
./sysworkspace list components
./sysworkspace inspect tailscale
./sysworkspace binary ip --json
./sysworkspace boot --json
./sysworkspace dependencies routing --mermaid
./sysworkspace audit --output local/audit.json
./sysworkspace drift --grupo rede --json
./sysworkspace plan --layer system --system-group network
```

[Começar](docs/GETTING-STARTED.md) · [Índice](docs/INDEX.md) ·
[Operações](docs/OPERATIONS.md) · [Arquitetura](docs/ARCHITECTURE.md) ·
[Recuperação](docs/RECOVERY.md) · [Restauro](docs/RESTORE.md)

Para chamar `sysworkspace` de qualquer diretório, usar o
[registo seletivo da CLI](docs/OPERATIONS.md#registar-a-cli-na-conta).

| Responsabilidade | Fonte autoritativa | Gestor |
| --- | --- | --- |
| Rede privilegiada | `domains/networking/files/`, mapeada por `manifests/system.json` | `system.py` / `system_root.py` |
| Outras configurações privilegiadas | `domains/*/files/`, `manifests/system.json` | mesmos gestores, mesmos journals/locks |
| Preferências da conta | `domains/*/home/`, `domains/*/profiles/`, `manifests/files.json` | `manage.py` |
| Pacotes e aplicações | `domains/packages/`, manifestos packages/flatpak/tooling | `packages.py`, `tooling.py` |
| Consulta transversal | catálogo gerado; metadados adicionais em `manifests/catalog.json` | `workstation_core/`, sem deployment |
| Estado observado | snapshots privados em `local/`, metadados revistos em `manifests/observed/` | inventário e auditoria |

A [organização física por domínios](docs/adr/0002-complete-source-domains.md)
abrange todas as fontes declaradas, com origens relativas ao checkout e destinos
Linux explícitos. CLI antiga e gestores continuam disponíveis. `coverage` distingue
essa migração da adoção declarativa de todo o Fedora, que ainda está incompleta. [Cobertura e fases seguintes](docs/COVERAGE.md) delimitam
a reprodução suportada; [auditoria](docs/AUDIT-2026-10-20.md) regista a baseline.

As fontes e os 24 mapeamentos HOME Dux 2 usam agora os caminhos canónicos dms;
a migração está preparada no Git, com aliases e históricos legados preservados.
[Decisão, aplicação controlada e limites](docs/adr/0015-dux-namespace-migration.md).

Fedora 44, Hyprland + DMS/Dux Shell e hardware ASUS/AMD/NVIDIA são o ambiente
observado, não requisitos universais. O [guia do desktop](docs/DESKTOP-GUIDE.md)
conserva funcionalidades, atalhos e detalhes existentes.

Projetos, workloads, dados, credenciais, cofres, perfis autenticados e identidades
permanecem sob a sua gestão. Não é uma imagem de disco nem um restauro automático
de autenticação, boot ou dados. Ver [privacidade](docs/PRIVACY-AND-SOURCES.md).

Validar: `python3 scripts/check.py`, `python3 -m unittest discover -s tests` e os
[scanners e hooks](docs/SECURITY.md). Não aplicar mudanças críticas sem revisão e
autorização. Não fazer merge automaticamente.
