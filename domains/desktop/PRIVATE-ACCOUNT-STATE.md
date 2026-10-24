# Estado local da conta e preferências partilhadas

Gnome-account-state reúne sete políticas de preservação em applications.json,
sem targets, pacotes desejados ou ativação de serviços. Os conteúdos nativos não
foram abertos, exportados, copiados ou sincronizados nesta revisão. A autoria
histórica, raízes efetivas e valores privados continuam desconhecidos.

```sh
sysworkspace inspect gnome-account-state --json
sysworkspace paths gnome-account-state --json
sysworkspace inspect observed-config:dconf --json
sysworkspace inspect observed-config:goa-1.0 --json
sysworkspace inspect observed-config:evolution --json
sysworkspace inspect observed-config:gnome-initial-setup-done --json
```

Paths apresenta convenções HOME sem verificar a raiz efetiva, source=null e
deployment=false. O componente não tem plano HOME. A existência de um nome na
baseline não prova uma aplicação instalada, credenciais, configuração carregada
ou intenção de a reconstruir.

## Dconf

A [documentação de perfis](https://help.gnome.org/system-admin-guide/dconf-profiles.html)
distingue a base gravável do utilizador, normalmente sob .config/dconf, de bases
de sistema. As últimas são
[compiladas de keyfiles](https://help.gnome.org/system-admin-guide/dconf-keyfiles.html).
Perfil, backend, raízes, defaults e locks influenciam os valores efetivos; uma
listagem de nomes não os resolve. Não tratar a base user como output descartável,
capturá-la inteira ou aplicar a base de outra conta.

A classificação observada dconf passou de generated-state para private-state
em 23-10, sem alterar a data da captura original de 20-10. SENSITIVE é uma decisão
conservadora para valores potencialmente privados partilhados por aplicações,
sem afirmar presença de credenciais. O catálogo mantém essa classe mesmo quando
um subconjunto público vier a ser declarado; não se executam dumps globais.

Uma futura preferência declarativa exige schema/key/valor publicável, efeito,
writer e backup/recuperação próprios. Avaliar o
[módulo dconf de Ansible](https://docs.ansible.com/projects/ansible/latest/collections/community/general/dconf_module.html)
quando existir esse recurso concreto, revendo sessão D-Bus, comparação GVariant,
requisitos e limites do check mode; o módulo não pertence a ansible-core e não
foi instalado por esta revisão. Não introduzir um segundo motor ou gravar a base
binária com o gestor HOME. Nenhuma chave nova foi escolhida nesta etapa.

## Contas e dados

[GNOME Online Accounts](https://gnome.pages.gitlab.gnome.org/gnome-online-accounts/configuration.html)
separa accounts.conf com identidades/parâmetros, credenciais no keyring e política
de serviço em goa.conf. O formato privado das contas pode migrar entre versões.
Preservar goa-1.0 e usar a aplicação/gestor de segredos para recuperação privada;
não copiar identidades ou alterar providers numa reinstalação sem revisão.

[Evolution](https://gnome.pages.gitlab.gnome.org/evolution/help/data-storage.html)
separa configuração e fontes de contas dos dados, caches e GSettings partilhados.
O seu [backup/restauro](https://gnome.pages.gitlab.gnome.org/evolution/help/backup-restore.html)
inclui preferências e dados pessoais, requer fechar a aplicação e tem limites,
incluindo filtros externos. Não o tratar como fonte publicável ou promessa de
recuperação de keyring, certificados, contas remotas ou todos os consumidores.
Nenhum correio, contacto, calendário ou arquivo foi lido por sysworkspace.

O [marcador GNOME Initial Setup](https://github.com/GNOME/gnome-initial-setup/blob/main/CONTRIBUTING.md)
é estado do fluxo de inicialização, com comportamento dependente da versão.
Preservá-lo localmente; não o restaurar noutra conta para simular uma inicialização
ou login concluídos. A referência pública não identifica quem o criou na estação.

As políticas não alteram autenticação, PAM, keyrings ou a sessão. Modificações e
restauro privados seguem cada aplicação, com backup revisto e validação no destino.
Os journals HOME/system só recuperam as transações suportadas e não contêm esses
stores. As referências descrevem contratos upstream, sem provar a versão instalada.

## Teclado e monitores

O [marcador de teclado GNOME](https://raw.githubusercontent.com/GNOME/gnome-settings-daemon/master/plugins/keyboard/gsd-keyboard-manager.c)
evita repetir uma migração de gtk-im-module. É um stamp local, não o mapa de teclas
ou uma prova de migração concluída. Não o copiar para outra conta nem removê-lo
para validar o contrato. Os schemas de preferências e políticas de input são separados.

A [biblioteca IBus](https://raw.githubusercontent.com/ibus/ibus/main/src/ibusshare.c)
usa ibus/bus para metadados de sessão e admite IBUS_ADDRESS_FILE/IBUS_ADDRESS.
Esses outputs não são inputs estáticos para outra instalação. Preservar o namespace
sem recolher endereços/PIDs/identidades, consultar engines ou iniciar o daemon.
Isso não prova o conteúdo restante ou a implementação instalada.

O [contrato Mutter](https://raw.githubusercontent.com/GNOME/mutter/main/doc/monitor-configuration.md)
descreve monitors.xml user/system, precedência e substituição do XML user quando
uma mudança é aceite pelo painel. Preservar estado local de monitores, sem copiar
identificadores ou aplicar o ficheiro ao greeter/outra máquina. A presença do nome
não prova Mutter ativo. Os inputs Hyprland declarados conservam os seus gestores.
Preferências físicas novas exigem plano por dispositivo e recuperação local;
não testar resoluções ou migrações na sessão para validar estas políticas.

## Perfil LibreOffice

office-local-state preserva libreoffice, sem instalação ou targets novos.
A [documentação de paths](https://help.libreoffice.org/latest/en-US/text/shared/optionen/01010300.html)
explica que o perfil inclui dados: dicionários pessoais, autotexto, templates e
backups de documentos. A classificação OBSERVED não certifica conteúdo público.
Não abrir/copiar o perfil, documentos ou macros durante inventário; a raiz
efetiva, versão e histórico continuam desconhecidos. Consultar inspect/paths
office-local-state para a convenção e a política administrativa.

Alterações/restauro privados seguem a aplicação com backup revisto, compatibilidade
e validação no destino. Uma preferência pública futura exige campos selecionados,
um único writer e ensaio próprio. Reverter estas decisões no catálogo só retira
as políticas de applications.json; não restaura ou elimina ficheiros da conta.

## PDF Arranger

office-local-state preserva também pdfarranger. A [fonte de configuração](https://raw.githubusercontent.com/pdfarranger/pdfarranger/main/pdfarranger/config.py)
resolve config.ini por domínio no diretório de configuração e cria diretórios
durante inicialização. Não importar o módulo ou iniciar a aplicação como inventário.
Preferências de janela/impressão são distintas dos PDFs, metadados e dados pessoais;
não abrir, alterar ou imprimir documentos para verificar a política. Não se
confirmam versão, raiz ou bytes nativos pelo nome publicado.

Uma seleção pública futura exige campos e formato revistos, plano/recuperação e
validação no destino. O restante perfil e documentos conservam backup privado
da aplicação/projeto, sem captura recursiva ou adoção de um ambiente Python.
Não há novos requisitos ou targets HOME; a reversão de metadados não muda o perfil.

## Dicionários pessoais Enchant

office-local-state também reúne administrativamente enchant; a biblioteca pode
ser partilhada por vários clientes, sem escritor exclusivo atribuído. O
[manual upstream](https://rrthomas.github.io/enchant/lib/enchant.html) e o manual
local enchant2 2.8.21 distinguem ordenação de providers, listas pessoais .dic/.exc
e overrides ENCHANT_CONFIG_DIR/XDG. Preferências e palavras pessoais têm âmbitos
distintos; OBSERVED não certifica conteúdo público ou raiz efetiva.

Não ler palavras, iniciar corretores, fundir listas ou seguir symlinks para
inventário. Uma adoção futura exige seleção pública e um único gestor; dados
pessoais continuam em backup privado dos clientes/utilizador, com compatibilidade
e validação no destino. Os journals HOME não guardam essas listas. A reversão
da política só retira metadados, sem mudar dados, dicionários ou instalações.

## Outros clientes privados

private-client-state preserva mozilla, google-chrome-for-testing e warp-terminal,
sem instalação, targets ou mudanças de classificação SENSITIVE. inspect/paths
expõem a política e as convenções; não abrem perfis nem certificam a raiz efetiva.

A [documentação Firefox](https://support.mozilla.org/en-US/kb/profiles-where-firefox-stores-user-data)
mostra que os perfis incluem preferências e dados privados, como passwords e
histórico. Não prova que o namespace XDG mozilla observado seja esse perfil.
Preservar sem atribuir uma aplicação/escritor histórico só pelo nome ou seguir aliases.

O [contrato Chromium](https://chromium.googlesource.com/chromium/src/+/main/docs/user_data_dir.md)
documenta google-chrome-for-testing como default Linux, overrides de raiz e mistura
de histórico/cookies/estado. Isso não declara instalação global ou identifica
um projeto consumidor. Os browsers, perfis e dados dos ambientes de teste de
projetos continuam sob esses projetos; não os capturar ou gerir pelo sysworkspace.

As [settings atuais Warp](https://docs.warp.dev/terminal/settings/) usam TOML,
escrita bidirecional UI/ficheiro e hot reload, com migração de versões anteriores.
Não assumir que essa versão/formato está instalado, copiar JSON antigo sobre TOML
ou criar um writer concorrente. Preferências de agentes podem alterar permissões;
não são uma seleção publicável automática. Bases, históricos, contas e sessões ficam privados.

Uma alteração futura exige confirmar versão, raiz, campos publicáveis, consumidores
e efeito antes de escolher um gestor. Backup/restauro privados pertencem ao cliente
responsável, com compatibilidade e validação locais. Esta revisão não inicia
aplicações, agentes, login/sync, executa resets ou restaura stores através de HOME.
Reverter a política só retira os metadados; não limpa ou modifica esses conteúdos.

## Sete nomes preservados por decisão do utilizador — 23-10-2026

O utilizador escolheu conservar Antigravity, Codex, JOPDF, connections.db,
org.gnome.Ptyxis, phtland e session apenas como estado local observado, sem
selecionar preferências para reconstrução. A fonte dessa decisão é
app:observed-account-state em manifests/applications.json; este agrupamento é
administrativo, sem targets ou pacotes. Não atribui produtor, formato, versão ou
instalador a partir do nome. A classificação SENSITIVE mantém-se onde já existia.

```sh
sysworkspace inspect observed-account-state --json
sysworkspace paths observed-account-state --json
sysworkspace inspect observed-config:connections.db --json
sysworkspace coverage --pending --json
```

Uma leitura nativa limitada a lstat dos sete caminhos convencionais encontrou seis
diretórios e connections.db regular, sem abrir conteúdos, enumerar filhos, ler
headers ou seguir destinos de links. O sufixo .db não confirma um formato de base
de dados. Não se procuraram sessões, identidades, notas ou preferências privadas;
Coucou não foi inspecionado. A observação é sequencial e datada, não um snapshot
atómico ou prova do path usado por cada aplicação.

A [especificação XDG](https://specifications.freedesktop.org/basedir-spec/latest/)
explica apenas a convenção HOME/.config e os overrides de localização. A referência
não identifica estes produtores; em particular, não associa automaticamente Codex
ao RPM ChatGPT nem Antigravity à CLI agy. Instalações/fontes já declaradas para
outras responsabilidades conservam os seus gestores e seleções anteriores.

O sysworkspace não move, captura, limpa ou restaura esses sete conteúdos. Uma
recuperação privada exige identificar primeiro o produtor, dados necessários e
formato/versão, e escolher backup compatível; não executar scripts ou importar
stores desconhecidos como inventário. Uma futura adoção de preferências exige
uma nova seleção pública, plano, validação e recuperação próprios. Reverter esta
política só reabre a revisão administrativa; não remove ficheiros ou aplicações.

As sete decisões fecham a disposição desses nomes, conservando os desconhecidos
explícitos. A única configuração ainda na fila atual é Coucou, excluída desta
reconciliação por instrução anterior. Pacotes, unidades e executáveis mantêm as
suas revisões separadas; esta escolha não conclui o objetivo integral.
