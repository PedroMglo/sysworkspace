# ADR 0013 — Responsabilidade pelo estado local das aplicações

Estado: aceite; 21-10-2026. Só metadados e consultas, sem migração nativa.

## Contexto

O catálogo distingue os ficheiros/chaves HOME declarados do restante namespace
observado. Os fragmentos de KeePassXC e VS Code já têm gestor e procedimentos,
mas o restante estado continuava unknown. Brave já tem instalação e autenticação
manual documentadas, sem captura de perfis. O nome observado ou um pacote RPM
não provam o autor dos ficheiros nem justificam adotar os seus conteúdos.

Manter tudo unknown perde decisões que já podemos tomar de forma explícita.
Inferir o proprietário de todos os nomes observados seria uma atribuição sem
evidência. Criar outra lista de ficheiros desejados duplicaria files.json.
Escolhe-se declarar na aplicação apenas a política de preservação do estado
restante, com âmbito e referências revistos, mantendo os gestores existentes.

## Fonte e contrato

`manifests/applications.json` é a autoridade de local_config_namespaces. Cada
entrada contém name, reason, references HTTPS e reviewed_at. É uma decisão
administrativa: preservar o restante estado local da aplicação/utilizador,
sem captura, deployment ou reconciliação. Não identifica o criador/escritor atual,
instalador histórico, tipo live, configuração efetiva ou integridade dos bytes.
Não declara presença nem preenche configuração desejada com estado observado.

`application_state` valida o contrato e projeta-o no catálogo. Um namespace
direto de .config só pode ter uma política; paths, globs, campos desconhecidos,
referências autenticadas, datas inválidas e alvos já declarados como ficheiro
completo são recusados. Não há leitura de HOME, rede ou carregamento de aplicações.
Uma política sem observação não cria um recurso supostamente instalado.

Os recursos observados correspondentes passam a manager=external,
declarative=false, remaining_configuration=application-local. A classificação
de privacidade fica intacta. Os recursos/gestores dos ficheiros/chaves declarados
continuam em configuration_responsibilities.resources. A relação local-state-policy
é declarada, não efetiva, e não expande a seleção de apply/capture/drift para a
aplicação, pacotes ou conteúdos privados. Uma aplicação pode ter requisitos e
preferências declarados e, simultaneamente, estado privado fora dessa gestão.

O domínio do namespace sem subconjunto declarado deriva do domínio da aplicação
administrativa, por omissão desktop. Quando já existe domínio confirmado por um
subconjunto HOME, preserva-se esse domínio. Assim Yubico pode aparecer em security
sem mudar classificação SENSITIVE, captar inscrições ou transferir os inputs PAM
para HOME. O domínio computado não é uma segunda propriedade editável na política.

## Primeiras decisões revistas

| Namespace | Política e fontes primárias | Limites |
| --- | --- | --- |
| Code | Fragmento settings.json e extensões conservam os seus gestores. A [documentação de settings](https://code.visualstudio.com/docs/configure/settings) e de [user data](https://code.visualstudio.com/docs/setup/portable) distingue conta e workspace. | Restante conta, perfis, MCP e armazenamento de extensões ficam locais; projetos conservam .vscode. O symlink nativo foi apenas observado por lstat, sem seguir o destino. |
| keepassxc | Fragmento INI selecionado fica no gestor HOME; o [guia](https://keepassxc.org/docs/KeePassXC_UserGuide) e o [código de configuração](https://github.com/keepassxreboot/keepassxc/blob/develop/src/core/Config.cpp) documentam configuração própria e overrides. | Cofres, identidades e seleção local não são capturados. Preferências restauradas não programam a YubiKey nem removem autenticação. |
| BraveSoftware | Perfil e restante estado ficam na aplicação/utilizador; [código Linux](https://github.com/brave/brave-core/blob/master/chromium_src/chrome/common/chrome_paths_linux.cc) e [flags documentadas](https://support.brave.com/hc/en-us/articles/360044860011-How-Do-I-Use-Command-Line-Flags-in-Brave). | Não capturar perfis/cookies, assumir canal ou efetividade de defaults/overrides. As referências upstream não provam igualdade com o binário instalado. |

Estas políticas não cobrem automaticamente outro nome semelhante, uma instalação
noutra raiz ou recursos externos de um projeto. Novas preferências exigem seleção
e revisão próprias em files.json, sem promover o namespace completo.

A revisão seguinte acrescenta btop, yazi, wezterm e kitty pelo mesmo contrato,
sem novo adaptador. As configurações já declaradas continuam nos seus gestores;
os três outputs de terminal seguem o [ADR 0014](0014-terminal-theme-seeds.md).
Logs/temas/plugins adicionais ficam locais. A política não declara instalação de
Kitty, estado de execução nem a origem de variáveis de ambiente de ativação.
Referências primárias adicionais: [Btop](https://github.com/aristocratos/btop#configurability),
[Yazi](https://yazi-rs.github.io/docs/configuration/overview/),
[WezTerm](https://wezterm.org/config/files.html) e [Kitty](https://sw.kovidgoyal.net/kitty/conf/).

## Restante conteúdo de ficheiros parciais e família Dux

A política também pode abranger campos não selecionados de um ficheiro direto
de .config. O catálogo deriva os partial_targets exclusivamente de ini_keys ou
json_keys ou install_policy=toml-fragment em files.json; applications.json não pode autoatribuir esse âmbito.
scope_kind distingue unselected-fields de remaining-namespace. Um alvo completo
continua recusado, incluindo quando uma aplicação tenta declarar o âmbito na
própria política. Não há outro mapa de deployment, parser de preferências ou escritor.

As cinco políticas KDE preservam o restante conteúdo de dolphinrc, kdeglobals,
kservicemenurc, baloofilerc e konsolerc. As chaves INI selecionadas conservam o
gestor HOME. kdeglobals/KIO são partilhados: a aplicação do catálogo reúne a
decisão administrativa, não identifica um escritor exclusivo ou os valores
efetivos mesclados. Referências: [KConfig](https://develop.kde.org/docs/features/configuration/introduction/),
[KIO](https://raw.githubusercontent.com/KDE/kio/master/src/widgets/kfileitemactions.cpp),
[Baloo](https://community.kde.org/Baloo/Configuration) e
[perfis Konsole](https://docs.kde.org/stable_kf6/en/konsole/konsole/profiles.html).
Os registos MIME partilhados tiveram revisão própria posterior, descrita abaixo.

A entrada app:dms referencia os requisitos existentes e component:dms, sem
duplicar a lista de ficheiros. Preserva o restante estado canónico dms, o nome
legado DankMaterialShell, dsearch/danksearch e dgop. O [ADR 0015](0015-dux-namespace-migration.md)
continua a reger a migração; esta política não segue aliases, instala versões,
adota plugins, índices, caminhos de pesquisa ou binds de API. Referências:
[família Dux](https://duxlabs.dev/docs/getting-started),
[pesquisa atual](https://duxlabs.dev/docs/dsearch/configuration),
[nome legado](https://duxlabs.dev/docs/1.6/danksearch/configuration) e
[dgop](https://duxlabs.dev/docs/dgop/configuration).
O namespace htop também fica local, respeitando o override HTOPRC documentado no
[manual upstream](https://raw.githubusercontent.com/htop-dev/htop/main/htop.1.in).

Após o ADR 0016 eram 20 políticas, 18 com nomes na observação publicada; as duas sem observação
não criam recursos supostamente instalados. Nove revisões ficam resolvidas por
preservação. A classificação dos observados, os membros component:dms, as fontes
e os gestores dos subconjuntos mantêm-se. O [ADR 0016](0016-partial-toml-preferences.md)
acrescenta Atuin/OpenLogi após converter as fontes completas em preferências TOML
parciais. O restante estado fica local. A unidade/ativação OpenLogi têm agora
contrato da aplicação no [ADR 0017](0017-application-service-ownership.md);
origem dos bytes, restantes drop-ins e efeitos reais continuam por rever.

## Registos partilhados, Qt e configuração privada

Acrescentam-se seis políticas, totalizando 26, das quais 24 têm nome observado.
mimeapps.list e hyprland-mimeapps.list preservam os campos não selecionados; o
agrupamento administrativo app:documentos não é um escritor exclusivo. O primeiro
é genérico, o segundo depende do desktop e só admite defaults. As chaves INI
declaradas conservam o gestor HOME, sem resolver handlers ou avaliar a sessão.

qt5ct e qt6ct preservam apenas o restante namespace: quatro fontes já declaradas
mantêm os seus contratos, incluindo INI parcial Qt5ct e ficheiro integral Qt6ct.
Não se declara Qt5ct instalado ou se altera a seleção de plugins por ambiente.
rclone continua SENSITIVE e local; o namespace restante Proton também fica
preservado, sem alterar os dois ficheiros VPN já declarados ou as ligações.
Não foram abertos ficheiros privados nem importados módulos Proton.

Esta decisão fecha seis revisões administrativas, sem mudar classificações,
preferências ou requisitos de instalação. component:mime seleciona só os dois
fragmentos HOME; component:qt-settings reúne as quatro fontes e o Qt6ct já
declarado. [Procedimentos, fontes primárias e limites](../../domains/desktop/PREFERENCES.md).

## Validação e reversão

Os quatro namespaces containers/libvirt/gnome-boxes/virt-viewer passam pelo mesmo
contrato, no domínio containers definido em app:virtualizacao. Mantêm classificação,
pacotes, fontes e limites de seleção. Defaults de runtime conservam DNF/RPM;
ligações, autenticações e guests conservam recuperação privada. Presença de pasta
não declara aplicação instalada. São agora 34 políticas/32 nomes observados;
[fontes, consulta e recuperação](../../domains/containers/HOST.md#namespaces-da-conta-e-restauro-privado)
ficam junto ao domínio, sem novo adaptador ou motor de descoberta.

`inspect observed-config:Code --json` mostra gestor, política e subconjunto
declarado; `coverage --pending --json` conserva os restantes casos desconhecidos.
O gate check.py valida estas entradas através do catálogo. Testes cobrem validação,
conflitos de propriedade, ausência de observação, classificação privada e fronteira
de seleção. Os gestores de aplicação, backups e recuperação não mudam.

Para alterar/reverter uma decisão, rever o diff de applications.json e repetir
check/testes/consultas. Remover a entrada reabre a revisão do restante estado;
não remove, copia ou restaura qualquer ficheiro da máquina. A aplicação de um
ficheiro HOME continua a exigir o seu plano e backup/rollback pelo gestor HOME.

## Consulta de locais preservados — 22-10-2026

O catálogo publica application_local_policies gerado pelo mesmo validador dos
manifestos, sem nova fonte de verdade. paths deriva application_local_locations
desses contratos: target relativo ao HOME convencional, gestor externo, origem
da política, scope_kind, source=null e deployment=false. O path efetivo da
aplicação não é resolvido e native_path_verified=false é explícito. Quando não
há observação publicada, os campos observed_resource/classification são null;
não se inventa presença. Subconjuntos geridos conservam os próprios escritores.

O campo JSON é aditivo; resources, external_locations e a seleção de membros
continuam compatíveis. A consulta não lê HOME, não alarga apply/capture e não
instala pacotes. As políticas Semgrep/Poetry/Bruno exemplificam a distinção entre
ferramenta global já gerida, estado privado e dados/configuração de projetos.
[Procedimentos e limites](../../domains/development/GLOBAL-TOOL-STATE.md).


## Sessão, editor e periféricos — 22-10-2026

Cinco decisões pelo mesmo contrato preservam nvim, uwsm, xdg-desktop-portal, cava
e solaar. São 43 políticas e 229 revisões ainda pendentes: 71 configurações,
66 pacotes, 40 unidades e 52 nomes de executáveis. Os inputs/pacotes já declarados
mantêm gestores e seleção; CAVA não ganha requisitos ou targets. Não foram lidos
os namespaces, iniciadas aplicações, seguidos links ou alterados dispositivos.
As decisões não provam instalação/origem, configuração efetiva ou reconstrução
dessas preferências privadas. Procedimentos/referências ficam junto dos domínios:
[desktop](../../domains/desktop/PREFERENCES.md#uwsm-portais-e-cava),
[development](../../domains/development/README.md#restante-configuração-neovim) e
[hardware](../../domains/hardware/README.md#configuração-local-solaar).

## Namespaces partilhados e registo da plataforma — 22-10-2026

Quatro decisões adicionais preservam gtk-3.0, gtk-4.0, systemd e sysworkspace
pelo mesmo contrato: 47 políticas, 225 revisões pendentes, das quais 67 são
configurações; as 40 revisões de unidades permanecem. A decisão de namespace
não atribui origem, escrita exclusiva ou intenção a cada ficheiro/serviço.

GTK reúne três targets já declarados: dois seeds de cores e o import GTK4.
Preferências privadas, outros settings.ini e escolhas efetivas de portais/temas
continuam externos. O registo sysworkspace conserva template/capture=false e a
seleção do componente existente. systemd-user é um agrupamento administrativo
de preservação, sem targets ou pacotes; administrador, aplicações e projetos
conservam responsabilidades por recurso. Nada é capturado, executado ou migrado.

Os dois testes de âmbito confirmam a redução exata de quatro revisões, os mesmos
recursos declarativos completos, fontes, classificações e gestores de subconjuntos;
os seeds conservam os seus escritores. As consultas não leem HOME ou iniciam
aplicações. [GTK](../../domains/desktop/PREFERENCES.md#namespaces-partilhados-gtk),
[systemd da conta](../../domains/services/README.md#restante-namespace-systemd-da-conta)
e [registo da CLI](../../domains/automation/README.md#restante-registo-local-do-sysworkspace)
reúnem procedimentos e limites.

### Campos de aplicação e compatibilidade

O catálogo passa a rejeitar campos de aplicação desconhecidos. Antes eram
ignorados; um teste encontrou components sem ligação real aos targets.
São suportados id, name, domain, packages, targets, manual, provenance,
local_config_namespaces e service_policies, com os contratos existentes de cada
campo. O teste adicional recusa components e variantes incorretas sem IO nativo
ou reprodução de valores privados no erro.

Manifestos válidos mantêm comportamento e schema=1. Anotações/campos não
suportados antes ignorados devem ser removidos ou integrados num contrato explícito
com implementação/testes. Para o registo da CLI, consultar o componente sysworkspace;
o agrupamento sysworkspace-account apenas preserva estado restante e não seleciona
deployment. Não foram criados novos links de componentes, formatos de journal,
writers, requisitos de instalação ou caminhos de transação/recuperação.

## Ambiente, diagnóstico e namespaces da sessão — 22-10-2026

Cinco decisões seguintes preservam desktop-doctor, environment.d, hypr,
quickshell e matugen, totalizando 52 políticas e 220 revisões pendentes, das quais
62 de configuração. Não mudam recursos desejados, fontes, classificações ou
gestores dos subconjuntos. app:diagnostico conserva os seus dois targets;
app:account-environment referencia apenas o input 50-config-layout.conf existente.
app:desktop-session-state é um agrupamento sem targets/pacotes: as três políticas
não declaram um único escritor ou intenção de instalação para toda a sessão.

Os inputs de ambiente têm fonte no domínio system, expectativas desktop-doctor
no domínio hardware e scripts do diagnóstico no domínio system. Não deslocar
os destinos Linux ou uma fonte apenas para forçar um domínio uniforme. Os
subconjuntos Hyprland de hardware também conservam o seu domínio e gestor.
O restante estado fica externo; referências upstream e código local sustentam a
decisão administrativa, sem atribuir autor histórico ou provar conteúdo efetivo.

O ensaio nativo do generator systemd usou apenas a fonte e HOME temporário em
sandbox, sem inputs da máquina ou ambiente privado. Provou os dois caminhos,
precedência de override sintético, idempotência e rollback preservando esse
ficheiro não selecionado; não prova herança pela sessão. As consultas/testes da
política não leem HOME, executam aplicações ou expandem deployment/capture.
[Ambiente/diagnóstico e recuperação](../../domains/system/README.md#inputs-de-ambiente-e-diagnóstico-da-conta),
[sessão e recuperação](../../domains/desktop/README.md#restante-estado-hyprland-quickshell-e-matugen).

## Terminal, GitHub e registo de projetos — 22-10-2026

Três decisões seguintes preservam os namespaces Terminal/GitHub e o registo
projetos.toml. Existem agora 55 políticas e 217 revisões pendentes: 59 de
configuração, 66 pacotes, 40 unidades e 52 nomes executáveis. O catálogo tem
2452 recursos/2127 relações; as 245 referências/242 fontes mantêm-se.

Terminal mantém Starship como subconjunto HOME, com STARSHIP_CONFIG no input
público partilhado de ambiente. GitHub conserva SENSITIVE; gh já pertence ao
grupo dev e só referencia esse input. O agrupamento project-launcher referencia
apenas o helper e exemplo existentes. Não há novos pacotes, destinos ou writers
declarativos, leitura de credenciais/registro, enumeração ou adoção de projetos.
As classificações e responsabilidades anteriores dos subconjuntos mantêm-se.

As fontes de ambiente e do helper sustentam os mapeamentos, sem provar ambiente
herdado, conteúdo privado, autoria histórica ou instalação. As novas consultas
não mudam a resolução de inspect gh, que continua a identificar o pacote.
Recuperação do input/helper usa HOME; credenciais e registo pessoal exigem
recuperação privada. [Consulta e fronteiras](../../domains/development/README.md#github-cli-e-registo-de-projetos).
