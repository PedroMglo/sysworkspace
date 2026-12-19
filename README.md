# sysworkspace

Gestão declarativa e conhecimento da estação pessoal Fedora: fontes revistas,
inventário, catálogo, relações, planos e recuperação. Estado observado nunca é
adotado automaticamente como configuração desejada.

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

## Acesso à VPS Contabo (produção)

Referência operacional provisória para a VPS `pedrolabs-prd`. A configuração
da VPS pertence ao projeto `contabo-vps-base`; o sysworkspace documenta apenas
o acesso a partir do Fedora. Não guardar passwords, PINs, chaves ou tokens aqui.

### SSH normal (Tailscale + YubiKey)

Em qualquer terminal do Fedora, com o Tailscale ligado:

```sh
ssh -F ~/Projects/contabo-vps-base/private/ssh_config pedrolabs-prd
```

Confirmar o PIN e o toque na YubiKey quando solicitados. O perfil SSH utiliza
a rede privada Tailscale; não substituir o destino pelo IP público.
Diagnóstico, se necessário:

```sh
tailscale status
ssh -v -F ~/Projects/contabo-vps-base/private/ssh_config pedrolabs-prd
```

### Consola VNC de emergência (independente do SSH/Tailscale)

1. No [painel Contabo](https://my.contabo.com/), abrir **Compute → VPS**,
   selecionar a VPS e consultar **VNC Control** no menu de três pontos.
2. Confirmar que o VNC está ativo e consultar o endereço/porta e a password VNC
   atuais. Não partilhar nem guardar a password no Git.
3. Se o TigerVNC ainda não estiver instalado no Fedora, instalar com
   `sudo dnf install tigervnc` (rever a intenção de pacote no sysworkspace).
4. Abrir o cliente:

   ```sh
   vncviewer
   ```

   Introduzir `ENDERECO::PORTA` com os valores atuais do painel (dois pontos
   duplos para indicar uma porta TCP explícita). Em alternativa:

   ```sh
   vncviewer 'ENDERECO::PORTA'
   ```

5. Verificar os avisos de segurança do cliente antes de introduzir a password VNC.
   Na consola Linux, premir Enter; se necessário, mudar de consola virtual
   com Alt+F2. Iniciar sessão com o utilizador local e a sua password própria
   (distinta da password VNC). Confirmar com `whoami`; para recuperação
   administrativa, confirmar também `sudo -v` quando autorizado.
6. Antes de alterações críticas de rede/firewall, manter a consola VNC aberta
   e validar uma nova sessão SSH após a alteração. Não reiniciar a VPS apenas
   para consultar uma consola já ativa. Terminar a sessão VNC quando não for
   necessária.

Os dados VNC podem mudar; consultar sempre o painel em vez de assumir um
endpoint fixo. O VNC é uma via de recuperação, não um substituto do SSH privado.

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

Após concluir a missão principal, realizar a [revisão final obrigatória da coerência do Fedora gerido](docs/FINAL-CONFIGURATION-REVIEW.md): symlinks, fontes/serviços duplicados, configurações sobrepostas e arranques incorretos, **não tuning genérico de performance**. Seguir a ordem de [DELIVERY](docs/DELIVERY.md), com alterações críticas só mediante autorização.

Validar: `python3 scripts/check.py`, `python3 -m unittest discover -s tests` e os
[scanners e hooks](docs/SECURITY.md). Não aplicar mudanças críticas sem revisão e
autorização. Não fazer merge automaticamente.
