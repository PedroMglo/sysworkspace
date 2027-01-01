# sysworkspace

Gestão declarativa e conhecimento da estação pessoal Fedora: fontes revistas,
inventário, catálogo, relações, planos e recuperação. Estado observado nunca é
adotado automaticamente como configuração desejada.

**Missão: estabilidade first.** Fedora continua o alvo primário; o perfil VPS é
opcional. O [roadmap #97](https://github.com/PedroMglo/sysworkspace/issues/97) e
[STABILITY.md](docs/STABILITY.md) definem a arquitetura, a redução de redundâncias
que se pretende realizar e os limites de recuperação. Não implementar outro DNF,
backup manager, monitorização ou gestor de workloads. CLI quotidiana, sem GUI:

```sh
./sysworkspace status --maintenance
./sysworkspace recovery-readiness --check
./sysworkspace boot --json
```

O preflight observa apenas a estação e não autoriza uma atualização. Para
recuperar boot a partir de uma sessão Live, consultar STABILITY.md, com /boot e
ESP explicitamente identificados. A qualificação e recuperação integral continuam
por demonstrar no hardware. O [contrato máquina](docs/MACHINE-CONTRACT.md)
distingue ausência de findings e prova de saúde.

A experiência diária está disponível no checkout canónico: `sysworkspace` abre
a interface de qualquer diretório. No repositório, `./sysworkspace` faz o mesmo e apresenta
um resumo sem bloquear quando a entrada não é interativa. Preparar a dependência
opcional **apenas neste projeto**:

```sh
./sysworkspace ui --setup
./sysworkspace ui
./sysworkspace search VPN
./sysworkspace component tailscale
./sysworkspace changes --component hyprland
```

Pesquisar → abrir componente → expandir fontes/relações → voltar funciona por
teclado. Nos ficheiros HOME suportados, a interface também permite editar a
fonte, avaliar/confirmar aplicação seletiva, adotar campos revistos e recuperar
uma transação escolhida e guardar um commit focado com assinatura nativa.
Adoção de um RPM já instalado: escolher “Aplicações globais”, indicar a intenção,
rever o patch e preparar o requisito; o registo Git usa o mesmo mecanismo nativo.
A preparação de instalação já permite escolher origem/versão e rever dependências
resolvidas pelo DNF, rever/confirmar execução seletiva e continuar para adoção/Git.
Esse percurso foi ensaiado em raízes temporárias. “Recuperar” também permite
consultar operações RPM escolhidas, sem as confundir com rollback HOME.
As revisões RPM têm encerramento explícito com exclusão nativa e preservação de
provas. “Analisar máquina” permite escolher um domínio, consultar achados/evidência
e preparar uma ação suportada por recurso. A análise não corrige automaticamente;
leituras indisponíveis continuam explícitas. A [adoção local e validação](docs/reviews/2026-10-25-ux-adoption.md)
registam a versão efetivamente disponibilizada. A CLI técnica e a
recuperação existentes continuam disponíveis sem Textual. O launcher global
permanece no checkout canónico; [começar a usar](docs/DAILY-WORKFLOW.md#abrir-a-interface-desta-continuação).

Consultas técnicas existentes:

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

[Começar](docs/GETTING-STARTED.md) · [Dia a dia](docs/DAILY-WORKFLOW.md) · [Índice](docs/INDEX.md) ·
[Operações](docs/OPERATIONS.md) · [Arquitetura](docs/ARCHITECTURE.md) ·
[Recuperação](docs/RECOVERY.md) · [Restauro](docs/RESTORE.md)

**Usar o Fedora normalmente não exige Git:** pastas pessoais, documentos, projetos e experiências não são automaticamente capturados nem revertidos. Para configurações geridas, consultar → rever plano → aplicar seletivamente; uma fonte alterada no checkout é uma proposta, não um commit aprovado; reaplicar fontes também não é rollback. O fluxo sem fricção e as futuras melhorias estão em [Dia a dia](docs/DAILY-WORKFLOW.md).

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

A [revisão de coerência histórica](docs/FINAL-CONFIGURATION-REVIEW.md) e [DELIVERY](docs/DELIVERY.md) preservam evidência; a sequência atual é #97 / STABILITY.md. Alterações críticas só mediante revisão, recuperação e autorização.

Validar: `python3 scripts/check.py`, `python3 -m unittest discover -s tests` e os
[scanners e hooks](docs/SECURITY.md). Não aplicar mudanças críticas sem revisão e
autorização. Não fazer merge automaticamente.
