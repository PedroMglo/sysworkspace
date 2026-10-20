# Recuperação

A nova organização não move os destinos nem o histórico de backups/locks.
Os procedimentos completos continuam em [SYSTEM](SYSTEM.md),
[WORKSTATION](WORKSTATION.md) e [RESTORE](RESTORE.md).

```sh
./sysworkspace history
./sysworkspace rollback --layer system             # pré-visualiza
./sysworkspace recover                             # pré-visualiza
./sysworkspace rollback --layer home --backup /CAMINHO/DO/BACKUP
```

Acrescentar `--execute` só depois de rever a transação pretendida; delega no gestor
existente, com o respetivo sudo e validações. `--json` devolve apenas o comando,
nunca executa recuperação. `--force` pode sobrescrever alterações posteriores;
não é recomendado sem revisão. Não executar recuperação na rede ativa como teste.

O sistema guarda journal em `/var/backups/fedora-hyprland` e resumo em
`/var/lib/fedora-hyprland/last.json`. Interrupções bloqueiam novas aplicações até
`system.py recover`; rollback repõe ficheiros e ações, conservando alterações
posteriores salvo force. O lock continua `/run/lock/fedora-hyprland-system.lock`.
HOME guarda originais em `~/.local/state/hyprland-setup/backups`; valida hashes e
recusa repor ficheiros entretanto alterados. HOME não tem o mesmo protocolo de
recuperação após corte de energia que o gestor privilegiado.

Novos journals versão 2 incluem o identificador do arranque. Se a recuperação
provar que houve reboot e restaurar um ficheiro observado por um reload/restart
ainda pendente, renova também essa configuração no serviço ativo. No mesmo boot
mantém o comportamento anterior. Journals antigos, ou com identificador
indisponível, continuam recuperáveis e reportam `recovery_warnings` quando o
runtime precisa de revisão manual; `doctor --json` mostra `runtime_review_required`.
Uma recuperação de ficheiros concluída não elimina essa incerteza. O motor
atualizado conserva versão, caminhos e locks; leitores antigos não oferecem esta
garantia adicional. Decisão e limites no [ADR 0004](adr/0004-recovery-after-reboot.md).

DNF, Flatpak e tooling não oferecem a mesma transação multirrecurso do gestor de
sistema. Reverter Git prepara fontes antigas, mas não desfaz pacotes nem comandos
já executados. Conservar as origens/versões disponíveis e rever a transação do
gestor nativo; não prometer rollback automático de todo o Fedora.

Boot, firmware e os inputs/entradas geridos pelas ferramentas Fedora têm
[procedimento próprio](../domains/system/BOOT.md). `boot --json` só observa;
rollback de fontes Git ou ficheiros system.py não desfaz grubby, instalação de
bootloader, inscrições Secure Boot ou geração de initramfs. Preparar o backup
privado e o acesso a recuperação antes de qualquer mudança crítica autorizada.

Para desfazer apenas a reorganização, reverter conjuntamente os commits de fontes,
manifesto e resolvedor. Não mover backups. O payload privilegiado e os caminhos
nele guardados mantêm-se iguais; os testes comprovam isso sem instalar na máquina.

O [ensaio de VM](../automation/testing/VM.md) comprova aplicação real de journald,
idempotência, rollback após reboot e recuperação após interrupção de processo e
novo reboot. Verifica também a renovação do serviço ativo. Usa exclusivamente o
guest descartável; não testa recuperação na rede ou autenticação da estação.
