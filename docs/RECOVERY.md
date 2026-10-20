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

DNF, Flatpak e tooling não oferecem a mesma transação multirrecurso do gestor de
sistema. Reverter Git prepara fontes antigas, mas não desfaz pacotes nem comandos
já executados. Conservar as origens/versões disponíveis e rever a transação do
gestor nativo; não prometer rollback automático de todo o Fedora.

Para desfazer apenas a reorganização, reverter conjuntamente os commits de fontes,
manifesto e resolvedor. Não mover backups. O payload privilegiado e os caminhos
nele guardados mantêm-se iguais; os testes comprovam isso sem instalar na máquina.
