# Preferências partilhadas e estado restante

As fontes desejadas continuam em domains/*/home e files.json. applications.json
regista as políticas de preservação; catalog.json reúne componentes consultáveis.
Nenhuma destas políticas lê a configuração privada ou acrescenta um escritor.
O plan por componente exige apenas --layer home; delega nos --target existentes.
Outras camadas, recursos vazios e alvos pedidos fora do componente são recusados.
--json só mostra comandos e a seleção; apply/capture conservam os seus seletores
explícitos. O catálogo não passa a ser um segundo motor de deployment.

```sh
sysworkspace inspect mime --json
sysworkspace paths mime --json
sysworkspace plan --component mime --layer home
sysworkspace drift --component mime --json
sysworkspace inspect qt-settings --json
sysworkspace paths qt-settings --json
sysworkspace inspect observed-config:rclone --json
sysworkspace inspect observed-config:Proton --json
```

## Documentos e inscrições privadas

As políticas de arkrc/okularrc/okularpartrc em applications.json preservam o estado
local das aplicações/utilizador. O [schema Ark](https://raw.githubusercontent.com/KDE/ark/master/kerfuffle/ark.kcfg)
nomeia arkrc; a [parte Okular](https://raw.githubusercontent.com/KDE/okular/master/part/part.cpp)
escolhe okularpartrc por omissão, com override possível. A
[shell](https://raw.githubusercontent.com/KDE/okular/master/shell/shell.cpp) usa
KSharedConfig e guarda recentes; o nome okularrc segue a identidade da aplicação
e a convenção KConfig. Isto é evidência de desenho upstream, não leitura dos
ficheiros privados ou prova da revisão exata do executável instalado.

Pacotes Okular/Ark e fragmentos MIME declarados conservam os seus gestores.
Não se capturam documentos, recentes, sessões, caminhos ou preferências inteiras.
Se houver preferências públicas a reproduzir, selecionar primeiro campos e
fonte no gestor HOME; estas políticas não criam desejado nem ampliam apply.
O restauro suportado pelo Git instala pacotes/associações; estes namespaces
locais exigem o procedimento/backup privado adequado, sem promessa de clone integral.

Yubico tem política de preservação privada no grupo administrativo KeePassXC/YubiKey,
sem atribuir todos os ficheiros ao KeePassXC. O [pam-u2f](https://developers.yubico.com/pam-u2f/index.html)
documenta o authfile individual por omissão em .config/Yubico/u2f_keys. O namespace
fica SENSITIVE e no domínio security; os inputs PAM/sudo declarados permanecem
system. Não se lê ou captura inscrições, nem se executa pamu2fcfg, login ou programação
da chave. Rever origem/hostname/permissões e confirmação física no restauro privado,
conforme [autenticação](../security/AUTHENTICATION.md).

Consultar `inspect observed-config:arkrc`, `inspect observed-config:okularpartrc`
e `inspect observed-config:Yubico`. A relação local-state-policy explica uma decisão
administrativa; não é dependência de deployment, writer atual ou integridade dos bytes.

## Associações MIME

O gestor HOME aplica/captura só as chaves INI presentes nas duas fontes MIME
declaradas, preservando as outras associações. O componente mime seleciona esses
dois recursos, sem instalar Okular, Ark, Loupe ou outro handler. app:documentos
reúne o contexto administrativo, sem ser o escritor exclusivo dos registos.

A [especificação XDG](https://specifications.freedesktop.org/mime-apps/latest/file.html)
define vários níveis. O nome específico do desktop deriva de XDG_CURRENT_DESKTOP,
com conversão ASCII para minúsculas; quando aplicável, o ficheiro específico de
configuração precede o genérico. Esse ficheiro específico serve apenas defaults,
não adições/remoções de associações. Não presumir que a variável contém Hyprland
ou que todas as aplicações seguem o mesmo percurso.

[Defaults](https://specifications.freedesktop.org/mime-apps/latest/default.html)
são listas ordenadas de IDs desktop; o handler precisa de existir e suportar o
tipo. Uma chave Git não prova a aplicação efetivamente escolhida. Added Associations
não é uma declaração de default. O drift verifica as chaves dos ficheiros geridos,
não a resolução final ou as associações mescladas de toda a sessão.

Para alterar uma associação suportada, editar a chave na fonte encontrada por
paths, rever o plano dos dois fragmentos e validar separadamente o handler no
desktop pretendido. Não capturar indiscriminadamente novas escolhas das aplicações.
HOME guarda o preimage completo em backup privado; uma edição posterior exige
revisão no rollback. [Contrato e comandos](../../docs/RECOVERY.md).

## Qt5ct e Qt6ct

qt-settings reúne as quatro fontes já existentes e o requisito Qt6ct, sem nova
lista de configurações desejadas. O INI Qt5ct é parcial; as paletas selecionadas
e qt6ct.conf têm os contratos integrais já declarados. O resto dos namespaces
fica na aplicação/utilizador, incluindo estilos adicionais. Não se acrescentou
Qt5ct como requisito ou se alterou QT_QPA_PLATFORMTHEME.

O [Qt5ct](https://sourceforge.net/projects/qt5ct/) é uma ferramenta de preferências
Qt5. O [Qt6ct](https://raw.githubusercontent.com/trialuser02/qt6ct/master/README)
documenta configuração, paletas e seleção por ambiente; o seu
[código](https://raw.githubusercontent.com/trialuser02/qt6ct/master/src/qt6ct-common/qt6ct.cpp)
resolve localizações XDG. Estas referências explicam o âmbito; não provam a versão
instalada, o plugin carregado ou a renderização de uma aplicação. Alterar fontes
declaradas, usar plan HOME e validar efeitos reais separadamente. O restauro segue
os mesmos journals HOME; não é preciso mover diretórios locais para imitar o Git.

## Configurações privadas de rede e sincronização

A política Proton preserva apenas o namespace restante: os dois ficheiros VPN
declarados conservam os seus contratos e o gestor HOME. Não foi alterado qualquer
valor, ligação ou kill switch. O
[código de localização](https://raw.githubusercontent.com/ProtonVPN/python-proton-core/stable/proton/utils/environment.py)
pode criar diretórios ao consultar path_config; a revisão leu fonte pública sem
importar os módulos. Autenticações e outros mecanismos privados, incluindo os
que ficam fora de .config, não são reconstruídos por essa política. Configuração
efetiva, captura mais granular e validação das políticas VPN continuam separadas.

O [rclone](https://rclone.org/docs/#config-config-file) admite caminhos alternativos
e atualiza tokens na configuração. Esse estado continua SENSITIVE e local, sem
captura, symlink ou adoção de remotes. A revisão não executa rclone nem procura
destinos. Recuperar a identidade/configuração pelo procedimento privado do seu
responsável; não publicar dumps, tokens ou nomes de remotes no Git. Backups e
workloads de projetos continuam nos respetivos repositórios/gestores.

## Alcance da decisão

Estas seis decisões fecham a revisão administrativa dos nomes correspondentes,
conservando classificação e gestores dos subconjuntos. Não identificam o criador
histórico, escritores atuais, bytes, runtime ou instalação. Remover a política
em applications.json reabre essa revisão, sem mudar ficheiros na máquina.
Novas preferências exigem seleção própria em files.json; não promover o observado.


## UWSM, portais e CAVA

applications.json acrescenta três decisões administrativas de preservação,
consultáveis por inspect/paths uwsm, desktop-portals e cava. Os inputs HOME já
declarados mantêm a respetiva origem/destino/gestor; os namespaces restantes não
são copiados, reconciliados ou executados. Remover uma política reabre a revisão,
sem alterar a estação. As referências upstream explicam caminhos convencionais;
não identificam os escritores atuais ou a raiz efetiva desta instalação.

[UWSM](https://github.com/Vladimir-csp/uwsm#4-environments-and-shell-profile)
carrega inputs env/env.d e específicos do desktop segundo a hierarquia XDG.
Só env-hyprland é fonte HOME declarada. Outros inputs/perfis podem conter dados
privados ou alterar precedência: não os fazer source, despejar ambientes ou
reiniciar a sessão para inventariar. Numa instalação limpa só esse input e os
requisitos declarados estão cobertos; restantes preferências públicas exigem
seleção revista ou recuperação local privada.

[Portals](https://flatpak.github.io/xdg-desktop-portal/docs/portals.conf.html)
seleciona configurações por desktop e precedência XDG. HOME gere apenas
hyprland-portals.conf; a política não afirma o backend carregado nem copia o
permission store, documentos exportados ou sessões. Validar efeitos da mudança
na sessão apropriada, depois do plano/backup do input; rollback usa o journal
HOME. Não reiniciar os portais para testar o catálogo.

[CAVA](https://github.com/karlstav/cava#configuration) cria configuração ao
primeiro arranque e admite -p. A entrada desta revisão só preserva o namespace
observado; packages/targets estão vazios e não nasce um requisito de instalação.
Não iniciar captura de áudio nem procurar o config efetivo. Coucou e projetos
conservam as suas integrações. Não há restauro declarativo dessas preferências;
rever campos públicos ou usar o procedimento privado do respetivo responsável.

## Namespaces partilhados GTK

app:gtk-settings reúne os três targets existentes: os dois seeds dank-colors.css
e o import GTK4 gtk.css. O restante gtk-3.0/gtk-4.0 fica local, por decisão
administrativa em applications.json. Não identifica um escritor exclusivo,
declara settings.ini como desejado ou captura favoritos/estado de seletores.
Os ficheiros/seeds declarados conservam gestor e escritor posterior; a geração
e a reconciliação Coucou/DMS permanecem nos âmbitos anteriores, sem ações nesta revisão.

[GTK3](https://docs.gtk.org/gtk3/class.Settings.html) e
[GTK4](https://docs.gtk.org/gtk4/class.Settings.html) documentam configurações
partilhadas, defaults por ficheiro, integração da plataforma e overrides.
Os contratos upstream guiam esta política de preservação, sem provar equivalência
com as versões instaladas ou valores usados por uma aplicação. Um namespace
convencional não resolve XDG, portais, XSettings, temas ou preferências efetivas.

```sh
sysworkspace inspect observed-config:gtk-3.0 --json
sysworkspace inspect observed-config:gtk-4.0 --json
sysworkspace paths gtk-settings --json
sysworkspace plan --layer home --component gtk-settings --json
```

O último comando só pré-visualiza os três alvos existentes. Esta decisão não
alarga apply/capture, instala GTK ou inicia aplicações. Para alterar um input
declarado, editar a fonte e rever seleção/backup/rollback HOME; um seed existente
não é reconciliado. Preferências adicionais exigem seleção pública revista ou
recuperação privada pelo seu responsável. Não se promete restauro do tema ou
aparência efetiva a partir destes três inputs.
