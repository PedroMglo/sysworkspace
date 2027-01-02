# SysWorkspace: estabilidade antes de funcionalidades

Missão: manter e recuperar a **estação Fedora PX13**, sem transformar a máquina
num segundo sistema operativo ou produto de gestão de projetos. O roadmap
[#97](https://github.com/PedroMglo/sysworkspace/issues/97) orienta o trabalho.
A VPS Debian é opcional; não faz parte da recuperação local. Um desktop que
arranca, um CI verde, um snapshot e um commit publicado são evidências de
coisas diferentes; nenhum deles prova sozinho uma geração recuperável.

## Decisões de consolidação (main 6ae1f35, 01-01-2027)

| Componente | Decisão | Razão e limite |
|---|---|---|
| `domains`, `manifests`, catálogo, drift, inventory e `status` | **Manter** | Fonte declarativa e observação distintas. Não capturar HOME, workloads ou segredos. Não transformar inventário em requisito. |
| `manage.py`, `system.py`, `system_root.py` e respectivos journals/locks | **Manter** | São os gestores de configuração e recuperação seletiva; não duplicar transações nem mover caminhos de recovery. |
| `package_*`, `packages.py`, `tooling.py` | **Manter e limitar** | DNF/Flatpak e gestores nativos são autoridades. Preparação RPM individual não é upgrade integral; não construir package manager, resolver dependências ou rollback universal próprios. |
| `desktop-doctor`, `boot`, `health`, `recovery-readiness`, `doctor` | **Compor, não duplicar** | `status --maintenance` reúne sinais para revisão prévia; cada sonda mantém a autoridade e incerteza. A verificação pós-update tem de reconhecer checks não executados. |
| `automation/testing` e CI | **Manter** | Fixtures, Fedora container e VM exercitam boot/PAM/recovery; CPU/GPU, UEFI e periféricos precisam de janela física. Sem CI de produção na VPS. |
| CLI/TUI e Security Center | **Manter sem ampliar** | UX existente usa os mesmos gestores; CLI sem Textual é necessária em TTY. Inventário de segurança não é gestor de segredos. |
| `archive/legacy-home` | **Retirar da árvore ativa** | Sem manifestos/consumidores; executáveis de rollback pré-DMS não devem ser usados. Histórico no commit de partida, ver `archive/README.md`. |
| PIF e Knowledge Base pessoal | **Retirar fontes instaláveis** | Consolidar revisão #87, remover unidades de backup/recovery antigas, probe e writer. Tombstone de contexto evita que restauro reintroduza instruções PIF; remover residual local apenas no plano #82 autorizado. |
| `domains/networking/pdkp-gpu` e fixture correspondente | **Retirar da árvore ativa** | Candidato exclusivo do backend Knowledge antigo, não referido por manifestos ativos; histórico Git conserva guardas e rollback. Não parar unidades ou retirar firewall real sem inventário de dependências. |
| `domains/networking/hosts/contabo-vps` | **Preservar isolado** | Model Pool DEV/PRD usa integração de host atual, inclusive nome histórico da bridge. Não substituir nem remover por substring `pdkp`. Não generalizar ao Fedora. |
| Políticas de storage e recibos | **Manter** | Retenção protege worktrees, journals, dados e backups. Nomes de projeto descontinuados podem ser necessários para proteger dados residuais. Não limpar por nome. |
| `scripts/benchmarks`, experiências, tuning | **Separar operacionalmente/deferir** | Preservar ensaios e fixtures que documentam regressões; não promover experiências ao arranque/uso diário. Sem novo tuning até qualificar recuperação. |
| ADRs, relatórios/revisões datados, evidências | **Manter como histórico** | Não eliminar evidência para reduzir contagem. Os guias normativos são este documento, README, AGENTS, MAINTENANCE, RECOVERY e RESTORE; guias datados não são um roadmap concorrente. |
| SentinelX, Coucou/Guardian, serviços de projeto | **Consumidores/owners externos** | SysWorkspace observa interfaces nativas e propõe planos; nenhum novo agente, scheduler, BD, sistema de backups ou segunda gestão do Mesh. |

A redução deliberada é de fontes instaláveis e autoridade duplicada, não da
segurança/recuperação já qualificada. Não substituir DNF, systemd, Btrfs, backups
independentes ou ferramentas nativas. Não apagar history Git, dados locais,
backups, credenciais, containers ou configurações reais nesta revisão.

## Percurso diário já implementado

```sh
sysworkspace status
sysworkspace status --maintenance
sysworkspace status --maintenance --json
sysworkspace doctor --json
sysworkspace health --json
sysworkspace recovery-readiness --check
```

`status --maintenance` é **preflight read-only**, não autorização de update.
Compõe as sondas existentes (diferenças, journals, transação DNF offline, refs
remotas em cache, boot-files Fedora x86_64, health de unidades). Exit 0 = sem
findings nestas sondas, 1 = atenção, 2 = incompleto. O relatório separa a
qualificação de candidato e prova de backup/restore independente, ambas
`not-assessed`; nunca satisfaz a autorização real de aplicar. O código 0 não
certifica toda a máquina. Disponibilidade ausente não é PASS. Serviços de projeto
só são observados; estado da unidade não equivale a saúde da aplicação.

`packages.py compat` é observação pós-update. Sem sessão/versão/doctor/atalhos
legíveis, com warnings/falhas ou pacotes anteriormente capturados em falta,
retorna 1 em vez de declarar sucesso. Uma captura `packages.py capture` é
inventário declarado revisto, não promoção a last-known-good. Não alterar os
locks/receipts existentes. Não executar `dnf upgrade` automaticamente.

## Recuperação de boot sem sessão gráfica (Ventoy/Live Linux)

Primeiro preservar dados e recolher evidência: boot não reconhecido pela BIOS
não prova perda do root. Confirmar no firmware se o NVMe é detetado e se houve
mudanças de UEFI. Arrancar a pen Live, não selecionar instalação nem formatar.
Usar os comandos nativos read-only `lsblk -f`, `findmnt` e (em UEFI, com acesso
adequado) `efibootmgr -v` **sem flags de escrita**. Identificar root, subvolumes,
/boot e ESP individualmente; não adivinhar nomes de dispositivo. Se houver
sinais de falha física/corrupção, preservar a unidade e procurar cópia
independente antes de qualquer montagem/reparação. A montagem read-only e a
identificação de subvolumes dependem do estado e layout do disco; seguir
[RESTORE](RESTORE.md) e [BOOT](../domains/system/BOOT.md), com operador local.

Com `/boot` e a ESP corretamente montados read-only em caminhos confirmados,
uma cópia do SysWorkspace acessível no Live (por exemplo em media independente,
Python 3.12+ e dependências do próprio runtime quando necessárias) permite:

```sh
./sysworkspace boot --recovery --boot-root /mnt/boot --esp-root /mnt/esp --check
./sysworkspace boot --recovery --boot-root /mnt/boot --esp-root /mnt/esp --json
```

Os caminhos são exemplos de montagem, não instruções para montar ou formatar
um dispositivo. Não passar o root inteiro como `/boot`, não inspecionar a ESP
da sessão Live por engano, nem assumir que um diretório vazio é a partição real.
O modo examina apenas BLS Type 1 e presença/tamanho não nulo de referências a
kernel/initrd, os ficheiros Fedora x86_64 shim/GRUB e fallback EFI. Omitir ESP
marca a observação incompleta. Não imprime identificadores, argumentos, ficheiros
privados ou nomes de entradas; não segue symlinks. `--check`: 1 findings, 2
incompleto sem findings, 0 sem findings no âmbito (nunca «bootable»). Dois
conjuntos de ficheiros observados não provam que algum seja last-known-good.

Não valida NVRAM, assinatura Secure Boot, integridade de imagens, partição root
ou seleção de entrada pelo firmware. Não monta, repara, chroot, reinstala GRUB,
realiza `btrfs check --repair` nem executa ferramentas de boot. Com evidência de
falha, escolher recuperação nativa específica e conservar a opção de voltar
atrás. Conferir o acesso de emergência e restaurar cópia independente em teste
antes de aplicar mudanças a boot/EFI. Guia detalhado e ensaios existentes em
[BOOT](../domains/system/BOOT.md). Uma versão deste guia deve estar acessível
independentemente do SSD interno, GUI, GitHub e VPS; o operador decide suporte e
custódia. Nenhuma cópia ou instalação física realizada por esta revisão.

## Sequência e gates

1. Completar o baseline no PX13 (#98) e provar cópia independente e restore (#99).
   Rever as autoridades e provas propostas na [ADR 0039](adr/0039-stability-first-authorities.md).
   #78/#82 exigem verificação operacional. A PIF e a antiga Knowledge Base estão
   totalmente descontinuadas. A presença de recursos nativos residuais requer
   inventário, paridade e autorização por recurso antes da retirada.
2. Definir conjunto candidato e política de updates DNF (#100/#36), com artefactos
   exatos, recuperação provada e sem congelar indefinidamente patches de segurança.
3. Usar testes Fedora VM/sandbox existentes para qualificar os conjuntos
   Hyprland/DMS, kernel, NVIDIA, PAM e fallback (#101/#102/#68). Não fingir prova
   física ausente; recuperar falhas deliberadas numa VM, não no portátil.
4. Integrar lifecycle no mesmo core (#103), mantendo LKG e promoção só após
   reboot e aceite. Sem segundo motor de transação; sem rollback destrutivo
   automático. RPO/RTO e política dependem de prova/decisão do operador.
5. Consolidar documentação/UX/release (#104), hardening por risco (#105), e só
   depois suporte opcional Contabo (#106).

## Evidência do primeiro ensaio

Em 01-01-2027, o PR #108 (`682f75f`) foi observado no Fedora 44 sem sudo.
O preflight assinalou uma transação DNF offline pendente e diferenças no âmbito
declarado. O acesso às entradas BLS e à ESP ficou incompleto. O relatório de
configuração publicada encontrou risco a partir de refs remotas em cache.
As três consultas conservam o âmbito de observação.

Em VM Fedora descartável, `home-recovery` passou após três arranques e dois cortes
simulados. `bootloader-recovery` passou em quatro arranques com os artefactos
fixados pelo harness, incluindo recuperação após interrupção. `initramfs`
confirmou o arranque com a imagem original após recuperar uma publicação
interrompida. `storage-mounts` confirmou a recuperação seletiva de fstab e
preservou os dados sintéticos após reboot.

O #99 regista a verificação de uma cópia independente e cifrada de boot/EFI,
o restauro de uma amostra isolada e um ensaio sintético de falta de espaço.
O acesso físico de emergência, o retorno do conjunto completo e a medição do
tempo de recuperação integral continuam necessários para qualificar a estação.
