# KeePassXC: arranque inicial e preferências locais

As preferências públicas selecionadas e os seus mapeamentos continuam em
manifests/files.json e neste domínio. Cofres, backups, identidades KeeShare,
seleção de bases/YubiKey e autenticação permanecem locais. O
[guia anterior de dispositivos e KeePassXC](../../docs/BAR-DEVICES-KEEPASS.md)
conserva o diagnóstico e as operações específicos; este documento delimita o
bootstrap do autostart e a revisão da unidade gerada.

## Bootstrap privado e unidade gerada — 24-10-2026

O alvo .config/autostart/org.keepassxc.KeePassXC.desktop tem install_policy=create-only,
capture=false e application_writer no manifesto HOME. O gestor inicializa apenas
um alvo ausente a partir de seeds/autostart/org.keepassxc.KeePassXC.desktop. O
ficheiro existente conserva o controlo local da conta/aplicação, incluindo modo
e seleção privada. Os testes confirmam preservação sem ler o seu texto durante
plan/apply/capture, além de recusa de links/FIFO e proteção de edições posteriores.

```sh
sysworkspace inspect home:.config/autostart/org.keepassxc.KeePassXC.desktop --json
sysworkspace inspect service:user:app-org.keepassxc.KeePassXC@autostart.service --json
sysworkspace paths service:user:app-org.keepassxc.KeePassXC@autostart.service --json
sysworkspace plan --layer home --home-target .config/autostart/org.keepassxc.KeePassXC.desktop --json
```

input_preservation_policy no recurso HOME e generated_input_preservation_review
na unidade derivam esse contrato existente. manage tem âmbito initial-creation-only;
existing_input_authority vem de application_writer. Os metadados do generator
devem estar completos e associados ao input declarado. Isso revê bootstrap e
retenção, sem declarar a intenção literal do ficheiro atual: a revisão literal
generated_input_policy_review continua incompleta e activation.declared não ganha
um pedido de arranque. Identidade, condições, conteúdo/modo atuais e execução
continuam não verificados. O catálogo não abre o input privado para preencher isso.

Para mudar o bootstrap de uma instalação nova, editar a fonte Git e rever o plano
do alvo. Para mudar as preferências existentes, usar o procedimento local revisto
da aplicação e validar a escolha nessa conta; não capturar argumentos, cofres,
identidades ou seleção da YubiKey. O preview JSON só mostra comandos e não prova
o estado da aplicação ou futuros efeitos da instalação.

Rollback HOME cobre apenas a criação própria registada. Edições posteriores
bloqueiam a reversão normal; preservar os valores locais e rever o journal,
[RECOVERY](../../docs/RECOVERY.md). Não há backup histórico de um ficheiro que
já existia e foi mantido intacto. Recuperar cofres/identidades/fatores pelos seus
métodos separados, sem programar a chave ou abrir o cofre como teste de inventário.
