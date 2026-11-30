# Índice da estação

Continuação atual: [experiência diária](DAILY-WORKFLOW.md),
[estado UX](UX-DELIVERY.md) e [ADR da interface](adr/0030-task-oriented-terminal.md).
[Análise guiada por domínio, evidência e ações exatas](adr/0036-guided-domain-analysis.md).
[Nova decisão quando falta a intenção privada](adr/0037-fresh-intent-after-installation.md) e
[plano de adoção global da interface](UX-ADOPTION.md).
[Revisão de aceitação da experiência completa e pendências reais](reviews/2026-10-25-daily-ux-acceptance.md).
[Publicação, adoção local efetiva e validação do comando global](reviews/2026-10-25-ux-adoption.md).

[Aceitação P1 e revisão P2: provas, correções e pendências](reviews/2026-10-24-final-configuration-review.md).
[Adoção final seletiva no Fedora ativo e recuperação](reviews/2026-10-24-native-adoption.md).
[Organização local e migração do checkout principal](adr/0029-canonical-local-organization.md).
[Resultado da migração local, trabalho preservado e recuperação](reviews/2026-10-24-local-organization.md).

[DNS: fontes, responsáveis e validação isolada](../domains/networking/DNS.md).

[LinuxToys: instalação preservada e remoção cancelada](../domains/automation/LINUXTOYS.md).

Começar por [utilização](GETTING-STARTED.md), [fluxo diário sem fricção](DAILY-WORKFLOW.md), [arquitetura](ARCHITECTURE.md) e
[ADR da organização](adr/0001-domain-management.md) e
[migração de todas as fontes](adr/0002-complete-source-domains.md).
Continuação: [conciliação e instalações manuais](adr/0003-reviewed-reconciliation.md).
[Recuperação após reboot](adr/0004-recovery-after-reboot.md) documenta a garantia
adicional e a compatibilidade dos journals.
[Recuperação de sysctl](adr/0005-sysctl-runtime-recovery.md) acrescenta proteção
dos valores efetivos e a prova isolada do grupo performance.
[Seeds de outputs](adr/0006-application-output-seeds.md) separa criação inicial
de geração pela aplicação, com preservação e rollback.
[Fragmentos DMS](adr/0007-dms-rule-fragments.md) separa regras persistentes da
regra automática no mesmo destino, sem mudar o protocolo de recuperação.
[Inputs de layout](adr/0008-dms-layout-inputs.md) separa preferências xray dos
valores gerados, mantendo um fallback inicial revisto e ensaio Qt isolado.
[Recuperação HOME durável](adr/0009-durable-home-recovery.md) define fases por alvo,
lock, dry-run e migração de journals antigos sem inferir propriedade por hashes.
[Metadados HOME](adr/0010-home-inode-metadata.md) acrescenta contexto SELinux,
ACL/user.* e ownership ao protocolo privado, com compatibilidade explícita.
[Preparação de aplicações manuais](adr/0011-manual-application-prefix.md) separa
prefixo imutável de ativação HOME e registo da fonte da aplicação.
[Alias local Fedora](adr/0012-fedora-local-sbin-alias.md) resolve sbin → bin com
confiança root e pin físico, preservando journals e backups lógicos antigos.
[Estado local das aplicações](adr/0013-application-local-state.md) separa as
preferências declaradas da política explícita de preservação do restante namespace.
[Temas de terminal](adr/0014-terminal-theme-seeds.md) estende os seeds aos outputs
Kitty/WezTerm, mantendo configuração persistente e geração separadas.
[Migração Dux](adr/0015-dux-namespace-migration.md) regista a compatibilidade do
helper e a transição pendente dos destinos XDG, sem seguir aliases da aplicação.
[Preferências TOML parciais](adr/0016-partial-toml-preferences.md) conserva o
estado privado/gerado de Atuin e OpenLogi com TOML Kit e o mesmo protocolo HOME.
[Unidades escritas pelas aplicações](adr/0017-application-service-ownership.md)
retira a duplicação HOME da unidade/ativação OpenLogi e preserva a recuperação.
[Autostart privado KeePassXC](adr/0019-private-autostart-seed.md) conserva a escolha
local e limita a fonte genérica à criação inicial.

| Necessidade | Guia |
| --- | --- |
| Trabalhar normalmente no PC, experimentar, gerir e recuperar sem obrigatoriedade Git | [Uso diário atual e UX futura](DAILY-WORKFLOW.md) |
| Conferir no final duplicações, symlinks, precedências e arranques do Fedora gerido | [Revisão obrigatória de coerência](FINAL-CONFIGURATION-REVIEW.md) e [fila P0–P3](POST-DELIVERY-OPTIMIZATION.md) |
| Consultar componentes, origens e relações | [Operações](OPERATIONS.md) |
| Rede, Proton/Tailscale, firewall e DNS | [Domínio físico de rede](../domains/networking/README.md) |
| Reconstruir os onze ficheiros de rede e recuperar em isolamento | [Ensaio com serviços nativos e limites](../automation/testing/VM.md#grupo-network-completo-com-serviços-nativos) |
| Consultar o greeter e ensaiar a sua recuperação numa VM | [Fontes e gestores](../domains/desktop/README.md), [Ensaio nativo](../automation/testing/VM.md#pré-requisitos-gráficos-emulados-para-o-greeter), [Resultados](VALIDATION.md#seis-ficheiros-de-sessão-e-greeter-nativo--24-10-2026), [ADR](adr/0025-native-greeter-test-bootstrap.md) |
| Quem executa o diagnóstico de rede e como recuperar | [Netmap, Polkit, rede e timers](../domains/networking/DIAGNOSTICS.md) |
| Regras próprias Proton/Tailscale e limites do kill switch | [Contrato, escritores e ensaio em namespace](../domains/networking/ROUTING.md) |
| Zonas firewalld, validação antes da escrita e recuperação | [Fontes e parser oficial isolado](../domains/networking/FIREWALL.md) |
| Segurança e autenticação | [Domínio](domains/security.md), [controlos do repositório](SECURITY.md) |
| ABRT, preferências sealert e dados privados de diagnóstico | [Responsabilidades e limites](../domains/system/DIAGNOSTICS.md) |
| Inputs PAM/sudo, perfil authselect e recuperação separada | [Procedimento e ensaio authentication](../domains/security/AUTHENTICATION.md) |
| Sessão SSH/PAM por password num guest isolado | [Prova, recuperação e limites de consola/YubiKey](../domains/security/AUTHENTICATION.md#sessão-ssh-com-password-e-identidade-sintética) |
| SSH, fontes globais, crypto-policies e limites Match | [Responsabilidades e diagnóstico OpenSSH](../domains/security/SSH.md) |
| Porque existem sshd-unix-local.socket e o seu alias de template | [Gerador, inputs e consulta de alias runtime](../domains/security/SSH-LOCAL.md) |
| Serviços e Cockpit | [Domínio](domains/services.md), [gestor privilegiado](SYSTEM.md) |
| Energia: módulo SELinux, tuned e recuperação em VM | [Fontes e limites](../domains/hardware/README.md), [ensaio](../automation/testing/VM.md#power-módulo-selinux-e-tuned-reais) |
| CDI NVIDIA: helper PCI, condições systemd e recuperação | [Fontes e operação](../domains/hardware/README.md#cdi-e-áudio-bluetooth), [ensaio e limites](../automation/testing/VM.md#cdi-nvidia-com-consumidores-sintéticos) |
| Ativação temporária ou persistente de serviços | [Recuperação](RECOVERY.md), [prova com systemd nativo](VALIDATION.md#ativação-systemd-runtime-e-renovação-das-provas--23-10-2026) |
| Dependências efetivas de serviços | [Consulta systemd limitada e datada](../domains/services/README.md#dependências-efetivas) |
| Quem gere o ficheiro, a ativação e o runtime de uma unidade | [Responsabilidade por unidade](../domains/services/README.md#responsabilidade-por-unidade) |
| Fonte Git versus origem histórica e drop-ins do pacote | [Proveniência de unidades por âmbito](../domains/services/PROVENANCE.md) |
| Que ficheiros carregados correspondem às fontes Git | [Inspeção live de caminhos e limites](../domains/services/README.md#ficheiros-carregados-versus-declarações) |
| De onde vêm montagens e autostarts gerados | [Entradas, generators e saídas dinâmicas](../domains/services/README.md#unidades-geradas-e-configurações-de-origem) |
| Pacotes e tooling | [Domínio](domains/packages.md) |
| Bootstrap de repositórios/chaves com journal e recuperação | [Operação](../domains/packages/REPOSITORIES.md), [ADR](adr/0021-repository-bootstrap-transactions.md), [Ensaio VM](../automation/testing/VM.md#cenário-package-repositories), [Resultados](../domains/packages/VALIDATION.md) |
| Exclusões Proton/Terra e NVIDIA/CUDA; opções DNF configuradas | [Responsabilidades e consulta libdnf5](../domains/packages/POLICY.md), [ADR](adr/0022-dnf-configured-policy.md) |
| Verificar candidatos RPM de DBeaver/Docker Sandbox | [Verificação sem instalação](../domains/packages/MANUAL-RPM.md) |
| Verificar AppImage Bruno e tar.gz Lazydocker sem executar | [Bruno](../domains/development/BRUNO.md), [Lazydocker](../domains/containers/LAZYDOCKER.md), [contratos e migração](adr/0026-manual-file-and-gzip-review.md) |
| ChatGPT desktop: canal RPM, paths vendor e estado privado | [Consulta, alteração e recuperação](../domains/development/CHATGPT-DESKTOP.md) |
| Que aplicação fornece um binário | [Proveniência por nome e âmbito](../domains/packages/README.md#origem-de-executáveis) |
| Onde foi observado um executável sem fonte Git | [Paths datados, aliases e limites](OPERATIONS.md#localizar-executáveis-observados) |
| Scanners globais versus ferramentas do projeto | [Gitleaks, Actionlint, ShellCheck e Trivy: preservação e recuperação](../domains/development/NATIVE-TOOLS.md) |
| Identificar uma ferramenta global pipx sem executar o ambiente | [Recibo selecionado, privacidade e responsabilidade](../domains/development/PIPX.md) |
| Onde são mantidos os links globais Claude/Codex/HF? | [Instaladores nativos, candidato e recuperação separada](../domains/development/NATIVE-CLIS.md) |
| Como conferir o candidato Copilot e distinguir programa/instruções? | [Entrada manual, versão desconhecida e recuperação](../domains/development/COPILOT.md) |
| Antigravity agy: referência antiga, candidato e binário atual distintos | [Preservação manual, consulta e recuperação](../domains/development/ANTIGRAVITY.md) |
| O que se sabe do link externo tesy-ssd? | [Entrada preservada e destino não inspecionado](../domains/storage/EXTERNAL-ENTRIES.md) |
| Containers e projetos | [Domínio](domains/containers.md) |
| Configuração global Docker/Podman/libvirt e serviços selecionados | [Controlos do anfitrião](../domains/containers/HOST.md) |
| Fonte Docker opt-in, plano seguro e composição NVIDIA sem daemon | [Contrato e ensaio](../domains/containers/DOCKER-CONFIG.md), [ADR](adr/0018-docker-daemon-source.md), [publicação e recuperação em VM](../automation/testing/VM.md#docker-json-com-parser-público-sem-daemon) |
| Regra USB libvirt, âmbito de permissões e recuperação sem guests | [Fonte opt-in e limites](../domains/containers/LIBVIRT-USB.md), [ensaio privilegiado](../automation/testing/VM.md#regra-usb-libvirt-sem-dispositivos) |
| Ollama global, candidato fixado e serviço base opt-in | [Operação](../domains/services/OLLAMA.md), [ADR](adr/0020-ollama-base-service.md), [reconstrução privilegiada em VM](../automation/testing/VM.md#serviço-ollama-com-bundle-público-e-conta-descartável) |
| Semgrep, Poetry, Bruno, Go, Matplotlib, Jadx e Lazydocker: estado local e projetos | [Políticas, paths e recuperação](../domains/development/GLOBAL-TOOL-STATE.md) |
| Microsoft Fabric CLI global, Python uv e preferência parcial | [Responsabilidades, planos selecionados e recuperação](../domains/development/FABRIC-CLI.md) |
| Hardware e energia | [Domínio](domains/hardware.md), [diagnóstico](HARDWARE.md) |
| NVIDIA no Fedora: gaming, candidatos Ada e limites dos drivers experimentais | [Investigação 30-11 e recolha sem aplicação](reports/2026-11-30-nvidia-fedora.md) |
| Quem controla aparência, energia e saída de Apresentação | [Perfis, clientes e limites de recuperação](../domains/hardware/PROFILES.md) |
| Fontes de boot, argumentos e recuperação | [Contrato do domínio system](../domains/system/BOOT.md) |
| Reconstruir e recuperar um initramfs com dracut em VM | [Contrato e limites](../domains/system/BOOT.md#reconstrução-de-initramfs-em-isolamento), [ensaio](../automation/testing/VM.md#cenário-initramfs) |
| Reconstruir ficheiros shim/GRUB e recuperar em VM UEFI | [Contrato e limites](../domains/system/BOOT.md#recuperação-uefi-de-ficheiros-shimgrub), [ensaio](../automation/testing/VM.md#cenário-bootloader-recovery) |
| Conta de destino, grupos, subuid/subgid e limites de restauro | [Procedimento e consulta de contas](../domains/system/ACCOUNTS.md) |
| Desktop | [Domínio](domains/desktop.md), [guia existente](DESKTOP-GUIDE.md) |
| UWSM, template RPM e inputs da sessão Hyprland | [Consulta, observação seletiva e recuperação](../domains/desktop/UWSM.md) |
| Zsh, .zshrc e a preferência parcial Atuin | [Consulta e fontes do componente shell](../domains/desktop/README.md) |
| Dconf, contas GNOME, teclado/monitores, LibreOffice e clientes privados | [Preservação, fontes e recuperação](../domains/desktop/PRIVATE-ACCOUNT-STATE.md) |
| XFCE/Thunar, COSMIC/Nemo e interfaces alternativas observadas | [Responsabilidades e preservação local](../domains/desktop/ALTERNATIVES.md) |
| Áudio PipeWire/WirePlumber, pavucontrol e cookies privados | [Responsabilidades, consulta e recuperação](../domains/desktop/AUDIO.md) |
| Preparar Coucou e selecionar a versão global | [Prefixo manual e ativação HOME](../domains/desktop/COUCOU.md) |
| Preferências DMS versus outputs gerados | [Inputs, seeds e recuperação](../domains/desktop/GENERATED.md) |
| Paletas GTK3/GTK4 e import antes do arranque DMS | [Fonte partilhada, geração e prova GTK](adr/0014-terminal-theme-seeds.md#extensão-às-paletas-gtk-e-ao-import-gtk4) |
| Associações MIME, Qt e estado restante | [Gestores, fontes e políticas de preservação](../domains/desktop/PREFERENCES.md) |
| Seletores CLI, HOME temporário e migração de comandos ignorados | [Contrato de camadas](adr/0023-layer-selector-contract.md) |
| Desempenho do novo protocolo HOME, referência aprovada e recusas | [Contrato do benchmark](adr/0024-versioned-restoration-benchmark.md) |
| Recuperar | [Recuperação](RECOVERY.md), [restauro completo](RESTORE.md) |
| Cobertura, auditoria e fases seguintes | [Baseline](AUDIT-2026-10-20.md), [21-10](AUDIT-2026-10-21.md), [22-10](AUDIT-2026-10-22.md), [cobertura](COVERAGE.md) |
| Autoridades de fragmento, ativação e implementação externas | [Contrato e referências imutáveis](../domains/services/PROVENANCE.md#autoridade-de-projetos-externos) |
| AI Local/Symbiont ignorados e preservados; Ollama partilhado separado | [Decisão atual e referências históricas](../domains/containers/AI-LOCAL.md) |
| Aceitação da entrega integral | [Contrato e pendências](DELIVERY.md) |
| Revisão final obrigatória e melhorias opcionais posteriores | [Ordem P0/P1/P2/P3 e critérios](POST-DELIVERY-OPTIMIZATION.md) |
| Ensaiar restauro em Fedora isolado | [Contentor](../automation/testing/README.md), [VM com reboots e recover](../automation/testing/VM.md) |
| Alterar/recuperar montagens persistentes | [Autoridade, preflight e ensaio storage-mounts](../domains/storage/RECOVERY.md) |
| Downloads/Documents/etc., mapa XDG e marcador local de locale | [Responsabilidades e inicialização numa conta nova](../domains/storage/USER-DIRECTORIES.md) |
| SSD opcional, udev/helper e candidatos privados por Ansible | [Fontes, fronteiras e renderização sem deployment](../domains/storage/OPTIONAL-SSD.md) |
| Localizar o input Git a partir da unidade Zram; preservar a swap ativa | [Contrato declarado versus SourcePath](../domains/hardware/ZRAM.md#contrato-declarado-versus-sourcepath-nativo), [compatibilidade](adr/0027-deferred-zram-input.md), [VM](../automation/testing/VM.md#input-zram-sem-ativação-na-estação) |
| Repor opcionalmente o repo/chave do ChatGPT com DNF | [Fontes e limites](../domains/development/CHATGPT-DESKTOP.md), [contrato](adr/0028-component-repository-bootstrap.md) |
| Escolha de ferramentas | [Avaliação](TOOLS.md) |
| Manter fontes e preferências | [Gestão existente](WORKSTATION.md), [manutenção](MAINTENANCE.md) |

Catálogo vivo: `./sysworkspace list components`; tabela gerada:
`./sysworkspace docs`; JSON: `./sysworkspace docs --json`.
Não guardar cópias geradas independentes como novas fontes de verdade.

Domínios adicionais: [sistema](../domains/system/README.md),
[storage](../domains/storage/README.md), [desenvolvimento](../domains/development/README.md)
e [automação](../domains/automation/README.md). `paths --domain NOME` mostra as origens reais.
