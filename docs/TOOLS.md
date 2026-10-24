# Ferramentas: decisão da primeira entrega

Avaliação em 20-10-2026, a partir das fontes primárias abaixo. A adequação ao
sysworkspace é uma decisão arquitetural nossa; as ferramentas não garantem por
si só recuperação de todos os efeitos no Fedora. Não foi instalado nenhum novo
pacote global, serviço ou UI.

| Ferramenta | Capacidade e ganho concreto | Sobreposição, segurança e custo de manutenção | Git, drift, validação e recuperação | Decisão / Fedora |
| --- | --- | --- | --- | --- |
| Ansible | módulos maduros para configuração do anfitrião e orquestração multi-host | YAML/collections e versões exigem manutenção; become e logs/diffs podem revelar dados; não escrever destinos já geridos | playbooks em Git, check/diff conforme módulo; validação e idempotência não equivalem a transação/rollback geral | observação e renderização local privada do SSD; nenhum destino nativo adotado |
| Chezmoi | templates e gestão de dotfiles em várias máquinas | sobrepõe-se a manage.py; migração precisa preservar fragmentos INI/JSON, symlinks externos e backups; scripts/hooks precisam de revisão | source state em Git, diff e apply dry-run; não importar a expectativa de journal privilegiado | manter HOME existente; não instalar sem benefício concreto demonstrado |
| Nix / Home Manager | ambientes e gerações declarativas; HM standalone em Linux | nova linguagem, store, instalação/daemon e integração com software Fedora/GPU aumentam custo; sobreposição de HOME e pacotes | configuração em Git, builds e gerações; rollback HM não recupera PAM, DNS ou dados do Fedora | não migrar o anfitrião; avaliar apenas para ambiente concreto isolado |
| Terraform | ciclo de vida de recursos via providers e estado | sem recurso remoto concreto nesta missão; usar provisioners para /etc acrescentaria dois mecanismos e estado potencialmente sensível | plan/refresh e state em backend próprio; reverter código não desfaz operações nem restaura dados | não introduzir; só com recursos de infraestrutura identificados |
| OpenTofu | modelo de providers/plan/state; encriptação de state/plan disponível | mesmos problemas de âmbito; gerir chaves e backups do estado passa a ser outra responsabilidade | drift via refresh, state/plan não pertencem ao Git; encriptação não evita perda/replay | não introduzir agora |
| Cockpit | observação e administração interativa de serviços, logs e armazenamento | já integrado; ações interativas alteram a máquina e exigem posterior registo pelo owner | não é a fonte declarativa nem oferece rollback global; complementa planos e Git | conservar socket localhost e autenticação existentes, sem ampliar acesso |
| Semaphore UI | executar playbooks/tarefas a partir de Git com histórico e inventários | adiciona servidor, DB, credenciais, runners, atualizações e superfície de ataque; prematuro para uma workstation | UI/histórico não substituem validação/backup do playbook; permissões e templates definem alcance | adiar até haver necessidade multi-host/equipa ou workflows concretos |
| LinuxToys | catálogo de scripts/aplicações, registo das suas ações e exportação de manifestos | ações podem sobrepor rede, drivers, desktop e pacotes; não é inventário integral dos outros escritores | manifesto executável não fixa todos os artefactos históricos nem substitui os journals/locks do sysworkspace | revisão em 23-10: utilizador confirmou nunca usado e pediu remoção, adiada para preservar atualização offline; [decisão e procedimento](../domains/automation/LINUXTOYS.md) |
| DNF/Flatpak/systemd e gestores atuais | integração Fedora, manifests revistos, fragmentos HOME e transação privilegiada já testados | manter contratos explícitos em vez de reescrever o motor de rollback | planos, checksums, journals e testes existentes; lacunas de rollback de pacotes/tooling documentadas | continuam owners dos seus recursos |
| bootc/rpm-ostree | deployment de sistemas por imagem | mudança do modelo do sistema operativo, não uma reorganização do checkout | gerações de imagem não substituem backups de dados nem todos os procedimentos de boot | fora da primeira entrega numa instalação Fedora convencional |

A validação de zonas passa pelo cliente oficial firewall-offline-cmd --check-config
numa sandbox Bubblewrap. O gestor system mantém o deployment/journal; o parser
especializado valida os candidatos sem substituir esse contrato ou criar outro
writer. [Âmbito e limites da integração](../domains/networking/FIREWALL.md).

## Piloto Ansible

[Playbook e utilização](../automation/ansible/README.md). Executa apenas
`doctor --json`, sem gather_facts, become ou módulos de escrita. O resultado é
validado e oculto dos logs. Foram ensaiados syntax-check, check e execução normal,
com changed=0 nas duas execuções. Isto valida a ponte; não demonstra deployment
nem idempotência de futuras roles. O core e dependências têm lock com hashes,
isolado do Python global. Ansible pode criar temporários, mesmo nesta utilização.

Antes da primeira role de escrita: escolher um recurso global sem owner, provar
benefício sobre o gestor atual, definir exclusão de gestão concorrente, plano,
validação, backup, recuperação e testes de falha. Não usar check mode como prova
universal de ausência de efeitos nem substituir o journal de `system_root.py`.

## Fontes consultadas

- [Ansible: check/diff e limites por tarefa](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html), [command/argv/check_mode](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html) e [facts de pacotes RPM/Fedora](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/package_facts_module.html).
- [Chezmoi apply e dry-run](https://www.chezmoi.io/reference/commands/apply/).
- [Home Manager: projeto e instalação standalone](https://github.com/nix-community/home-manager), [gerações e rollback](https://github.com/nix-community/home-manager/blob/master/docs/home-manager.1).
- [Terraform plan/refresh-only](https://developer.hashicorp.com/terraform/cli/commands/plan).
- [OpenTofu: dados sensíveis no estado](https://opentofu.org/docs/language/state/sensitive-data/), [encriptação e limites](https://opentofu.org/docs/v1.10/language/state/encryption/).
- [Cockpit: bind do socket](https://cockpit-project.org/guide/latest/listen.html).
- [Semaphore: templates](https://semaphoreui.com/docs/user-guide/task-templates), [modelo de segurança](https://semaphoreui.com/docs/introduction/security-model).
- [Fedora: modelo de imagem bootc/OSTree](https://fedoraproject.org/wiki/Changes/OstreeNativeContainerStable).
