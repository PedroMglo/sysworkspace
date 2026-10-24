# KeePassXC: arranque inicial e preferências locais

As preferências públicas selecionadas e os seus mapeamentos continuam em
manifests/files.json e neste domínio. Cofres, backups, identidades KeeShare,
seleção de bases/YubiKey e autenticação permanecem locais. O
[guia anterior de dispositivos e KeePassXC](../../docs/BAR-DEVICES-KEEPASS.md)
conserva o diagnóstico e as operações específicos; este documento delimita o
bootstrap, a unidade gerada e a preservação dos três nomes auxiliares locais.

## Três entradas auxiliares locais — 24-10-2026

```sh
sysworkspace inspect keepassxc-local-helpers --json
sysworkspace paths keepassxc-local-helpers --json
sysworkspace inspect binary:keepassxc-use-yubikey --json
```

A vista MANUAL agrupa três nomes já observados em HOME/.local/bin:
keepassxc-remember-yubikey, keepassxc-use-yubikey e keepassxc-yubikey-check.
O nome sugere relação com KeePassXC/YubiKey, mas a implementação, finalidade exata,
dependências e consumidores não foram confirmados. Não são atribuídos ao pacote
KeePassXC, ao fabricante da chave ou a um projeto pelo nome.

Uma leitura nativa selecionada limitou-se a lstat, sem abrir bytes ou seguir
links: três entradas regulares da conta, executáveis, modo 0700 e metadados
estáveis entre duas consultas. Isso não prova origem, segurança, integridade do
código ou funcionamento. Os detalhes ficam privados; a observação publicada
anterior conserva a sua data, sem ser apresentada como uma leitura atual.

A decisão única em capture-policy.json, executables, preserva essas entradas
sob administração manual da conta, aceitando o instalador histórico desconhecido.
O catálogo não pede reinstalação automática, captura ou adoção do código. Essa
retenção evita tratar uma entrada desconhecida como configuração desejada;
não é uma decisão de que os helpers sejam dispensáveis. Uma futura reconstrução
exige rever separadamente a fonte e os parâmetros privados. O componente do
catálogo só agrupa os três nomes e aponta para este procedimento, sem outros
membros de deployment, novos pacotes ou dependências inferidas.

manual_entry_preservation_review cobre apenas as entradas regulares/executáveis
da localização selecionada, sem provider ou writer concorrente. Symlink, outra
localização, metadados ausentes/ambíguos ou fonte declarativa sobreposta mantêm a
parte por rever. A classificação do recurso-nome continua OBSERVED/manager=none,
declarative=false e a integridade atual fica não verificada. A vista MANUAL não
certifica os bytes ou os efeitos destes programas.

### Alteração, validação e recuperação

Não executar --help/check/use/remember ou outro argumento dos helpers para fazer
inventário: os seus efeitos são desconhecidos. Não se abriram cofres, seleção
de bases/chave, slots, inscrições, cache, ambiente privado ou autenticadores.
O bootstrap e as preferências HOME abaixo conservam o âmbito anterior; inspect
keepassxc continua a resolver a aplicação existente, sem estes helpers serem
novos targets de restauro.

Para alterar um helper, rever privadamente a fonte/proveniência e os consumidores,
separar código publicável dos parâmetros privados e preparar plano, backup privado
e ensaio isolado. Conservar dono/modo e atributos apropriados; não tornar um
ficheiro 0700 público por ser código. Só depois dessa revisão pode existir uma
fonte Git selecionada e um único writer. A decisão atual não os cria e os gates
validam apenas catálogo, limites e seletores, sem testar os programas ou a chave.

Recuperação manual exige um backup privado revisto e compatível, com os atributos
e parâmetros necessários, antes de qualquer substituição. Não se criou ou testou
esse backup nesta auditoria; o Git não contém estes bytes e rollback HOME/system
não os restaura. Não executar automaticamente um script recuperado. Cofres,
identidades, seleção e fatores têm os seus métodos privados separados; restaurar
um helper não recria uma inscrição ou um segredo da chave.

A [FAQ oficial KeePassXC](https://keepassxc.org/docs/) descreve a proteção
challenge-response e a recuperação dos respetivos fatores. Essa documentação não
identifica estes scripts locais ou demonstra que a conta usa essa implementação.
Não se copiam comandos de programação da chave para o inventário ou restauro.
Retirar a decisão reabre três revisões administrativas; retirar a vista só remove
o agrupamento consultivo. Nenhuma das operações apaga ficheiros ou altera fatores.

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
