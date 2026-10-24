# Origem declarada e proveniência das unidades

Uma unidade pode ter fonte Git conhecida, instalação histórica desconhecida,
drop-ins do pacote e estado runtime separado. Nenhuma dessas dimensões substitui
as restantes. O sysworkspace usa systemd e RPM para as observar; não introduz um
segundo gestor de serviços nem transforma observações em deployment.

## Fonte autoritativa de deployment

`inspect service:user:perfil-sessao.service --json` distingue:

- responsibilities.deployment_origin: manifesto, fonte, target e gestor do
  fragmento integral ou máscara declarados; não identifica quem criou o ficheiro
  instalado nem verifica o conteúdo efetivo.
- responsibilities.installation_origin: associação RPM publicada, ambiguidade
  ou desconhecido; uma fonte própria não inventa um instalador histórico.
- configuration/activation/runtime: ficheiros selecionados, intenção e execução
  continuam âmbitos separados. Outros overrides podem permanecer desconhecidos.

A origem de deployment é derivada de files.json/system.json, sem outro manifesto.
Fragmentos parciais, seeds e um drop-in isolado não provam autoridade sobre a
unidade inteira. Mais de um fragmento/máscara elegível é ambiguidade, não escolha
silenciosa. A fila de revisão conserva o restante âmbito desconhecido.

## Preservação manual com candidatos de reconstrução

Uma autoridade manual-native explícita pode referenciar um componente externo
com procedimento e template mapeado exatamente para /etc/systemd/system/UNIT.
O [contrato SSD](../storage/OPTIONAL-SSD.md#autoridade-manual-consultável--24-10-2026)
mantém administração local, sem enablement ou deployment desejado novo. A relação
unit-manual-preservation-authority é autoridade administrativa declarada; não é
provider, origem histórica, prova dos ficheiros nativos ou dependência de execução.

Os slots de fonte/ativação usam scope=reviewed-manual-native-contract e
effective=false. O procedimento e os candidatos ficam consultáveis em inspect e
paths da unidade, separados dos destinos geridos. Declarações concorrentes,
providers observados e saídas geradas são recusados; a ausência de observação
mantém presença e runtime desconhecidos. Uma referência de template, isolada,
não atribui autoridade nem fecha a revisão. O código não executa o renderer,
helper, udev ou operações de montagem para consultar esse contrato.

## Caminhos carregados e associação RPM

```sh
sysworkspace inspect service:user:perfil-sessao.service --live --origins
sysworkspace inspect service:system:systemd-journald.service --live --origins --json --check
```

--origins exige --live e é opt-in: a inspeção normal conserva os seus comandos e
formato. A partir dos mesmos FragmentPath/DropInPaths, consulta apenas caminhos
canónicos de unidades/drop-ins em /usr/lib/systemd/system ou /usr/lib/systemd/user,
conforme o gestor selecionado. Não procura instâncias para templates, abre unidades/EnvironmentFiles ou percorre
HOME/projetos. A comparação do adaptador é lexical e não valida a resolução de links. Caminhos privados,
/etc, /run, outros prefixos e representações não canónicas ficam fora desta consulta.

ownership.rpm_candidates reutiliza o RPM nativo, só com -qf e formato de nome/summary.
--noplugins e os ficheiros RPM de sistema explícitos excluem plugins e configurações
RPM da conta deste comando. Não há instalação, execução de scripts de pacote,
importação de chaves ou mudança de confiança. Uma associação continua a ser
metadado da base RPM, não verificação dos bytes/symlinks, instalador histórico ou
autoridade sobre overrides locais. Os destinos não se tornam desejados.

O resultado por referência é associated, ambiguous, unconfirmed ou
unsupported-vendor-path. Só uma associação confirmada por metadados permite
publicar o caminho vendor tipado; ambiguidades conservam todos os candidatos.
Uma consulta sem resultado não publica o caminho nem transforma falha em ausência.
Mesmo com associação, status=uninspected/content_verified=false permanecem: não
foi inspecionado o conteúdo ou determinada a política efetiva desse ficheiro.

A seleção mantém o limite de unidades existente. Há cache por caminho e até 256
consultas vendor distintas por snapshot; indisponibilidade do probe interrompe as
consultas seguintes. Campos incompletos, unidade não loaded ou limite excedido
mantêm a cobertura parcial. --check exige metadata systemd completa/atual e,
quando pedido, associação vendor única em todo o âmbito suportado. Exit=0 não
prova que a unidade inteira esteja gerida, segura ou a funcionar corretamente.
As leituras systemd/RPM são separadas e não atómicas; atualizações ou mudanças
locais podem ocorrer entre elas. Datas e freshness não são provas dos bytes.

## Validar e recuperar

### Instâncias carregadas com template público

owners --instance UNIT --scope user|system consulta uma instância service
selecionada, com identidade e path de template exatos, sem varrer instâncias,
abrir ficheiros ou executar ações. Duas leituras systemd delimitam a associação
RPM do path; não são um snapshot atómico ou verificação de bytes. Transient,
reload pendente, alias de outra Id, template ausente/local e associação
indisponível impedem publicação; ambiguidade conserva todos os candidatos.

--write atualiza só essa identidade em ownership.json. O método
rpm-loaded-instance-template exige loaded_template com path público e data
própria. A enumeração antiga conserva data/scopes/contagens; seleções não contam
como nomes listados nessa enumeração. Uma recolha global posterior conserva
seleções que não enumerou, com as datas anteriores visíveis. Outros registos não
são renovados por uma consulta selecionada. [UWSM: uso e recuperação](../desktop/UWSM.md).

O provider identifica apenas o template associado pelo RPM; não declara ativação,
assume overrides ou prova instalador histórico. O leitor precisa de suportar o
método antes de receber a observação. Um rollback de código deve repor os dados
compatíveis em conjunto; leitores antigos recusam esta extensão fechada.

### Copropriedade de um fragmento vendor

```sh
sysworkspace owners --verify-shared systemd-network-generator.service --json
# Só a revisão selecionada é acrescentada à baseline existente:
sysworkspace owners --verify-shared systemd-network-generator.service --write --json
sysworkspace inspect service:system:systemd-network-generator.service --json
```

Esta seleção explícita é diferente da consulta de metadados normal. Confirma
LoadState/FragmentPath exatos em /usr/lib/systemd/{system,user}/UNIT, múltiplos
nomes RPM e SHA256 coincidente do ficheiro regular com todos os registos RPM.
O hash lê até 64 KiB, sem interpretar/exportar bytes. Recusa symlinks/pais externos,
ficheiros não root ou graváveis por grupo/outros, FIFO, tamanho excessivo, mudança
durante leitura, ghost/config files, algoritmo diferente e instâncias duplicadas
ou incompletas. Os comandos RPM continuam a ser consultas com plugins/macros da
conta excluídos; não há rpm --verify, scripts, restart, reload ou leitura de ambientes.
--scope user seleciona um fragmento vendor de utilizador; exige --verify-shared.

Os [query formats RPM](https://rpm.org/docs/latest/man/rpm-queryformat.7) extraem
os campos do cabeçalho. SHA256 coincidente com a base RPM não prova assinatura,
repositório confiável ou instalador histórico. As leituras RPM/systemd/ficheiro
são separadas, sem snapshot atómico do sistema. FragmentPath não prova quais bytes
o systemd tem em memória. --output guarda um relatório privado 0600.

O bloco opcional shared_fragment fica na entrada ambiguous_units existente de
manifests/observed/ownership.json: método/data, path vendor público fixo, SHA256 e
instâncias package/EVR/arch/digest/flags. Só se publica quando os candidatos e a
origem da baseline ainda coincidem. A data global, enumeração e outros registos
permanecem; a revisão tem data própria. Campos privados/desconhecidos são recusados.
Não cria requisitos de instalação ou enablement nem escolhe um único owner.

inspect expõe origin_owners e installation_origin.status=published-rpm-shared-fragment,
mantendo provider=null, candidatos e âmbitos históricos/efetivos unverified. coverage
separa rpm_origin_shared das associações ainda ambíguas. A unidade sai apenas da
fila de origem RPM desconhecida, pelo mesmo critério dos providers únicos; a
revisão não resolve configuração completa, ativação, runtime ou o objetivo integral.
A consulta live --origins continua só por metadados e pode mostrar vários candidatos;
não lê hashes automaticamente nem trata uma revisão publicada como prova atual.

O leitor atualizado aceita baselines schema=1 anteriores. Leitores estritos antigos
podem recusar o novo bloco: usar o coordenador atualizado ou repor a baseline
compatível, sem apagar os dois candidatos ou alterar a máquina. A captura integral
owners --write não transporta revisões de bytes antigas; repetir a revisão explícita
se necessária. Para desfazer só esta anotação, retirar shared_fragment/repor a versão
revista da observação; locks, journals e recuperação HOME/system não mudam.

Em 22-10, systemd-networkd e systemd-udev 259.10-1.fc44/x86_64 registaram o mesmo
fragmento regular, flags=0, com SHA256 coincidente. A publicação acrescentou apenas
o bloco selecionado, conservando a baseline de 20-10. Isto documenta copropriedade
RPM datada e não atribui a esses pacotes a gestão de overrides locais.

A fonte 55786c667c1bcec341fcc75f7b3e4d42c62a904f passou 1314 testes nativos
e Fedora 44 (26 skips), além dos scanners. Doze testes novos cobrem schema,
publicação seletiva/recusa sem escrita, privacidade, digests, mudança de bytes e
substituição do inode. A suite completa detetou um acoplamento de LoadState ao
contrato de unidades geradas; a correção limitou esse campo ao opt-in e preservou
a seleção normal. [Resultados](../../docs/VALIDATION.md#copropriedade-rpm-de-fragmentos--22-10-2026).

Testes usam fixtures de propriedades/RPM, falhas, ambiguidades, paths privados,
orçamento/cache e JSON/texto. A VM consulta a unidade vendor journald já ativa e
confirma associação ao RPM systemd, preservando o serviço. Não inicia aplicações.

Não há apply/rollback novo: são consultas de leitura. Relatórios --output ficam
privados e não são estado desejado. Fontes e recuperação dos gestores continuam
pelos procedimentos existentes; esta extensão não muda locks ou journals.
Para resolver um desconhecido, rever o âmbito concreto e a autoridade competente;
não capturar o conteúdo privado nem adotar uma associação RPM como política.

## Autoridade de projetos externos

As relações unit-fragment-authority, unit-activation-authority e
unit-implementation-authority identificam responsabilidades diferentes. O alvo
deve ser um componente EXTERNAL/external com external_repository explícito.
Não se deduz um projeto pelo nome da unidade. Só confidence=confirmed,
scope=reviewed-project-contract e effective=false projetam autoridade;
hipóteses continuam apenas no grafo.

evidence.external_references guarda 1–8 referências com repository, revision de
40 hex, path público relativo e sha256 do ficheiro. Pelo menos uma identifica o
repositório da autoridade; os outros podem corroborar configuração e implementação.
A auditoria lê objetos Git commitados e calcula o hash, sem adotar alterações de
outras sessões. A CI valida formato e evidência local, sem importar clones externos
ou alegar que o SHA corresponde ao artefacto instalado. A referência é verificável
com `git -C CAMINHO show REVISAO:FICHEIRO | sha256sum`, sem executar o projeto.

Um fragmento/máscara local ou uma declaração local de ativação conflituam com
uma autoridade externa para o mesmo âmbito. Drop-ins independentes conservam os
seus gestores. A implementação pode ter outro owner, como na telemetria AI Local.
Estas relações não expandem catalog.members, não acrescentam deployment e não
declaram enable/disable: a intenção privada do projeto continua fora do sysworkspace.
Histórico, integridade e restantes overrides mantêm os desconhecidos/revisões.

## Inputs autostart globais revistos — 23-10-2026

A baseline generated-units referencia onze inputs system-autostart, associados a
RPMs. A atualização nativa leu apenas esses caminhos: dez regulares coincidem em
digest SHA256, modo e root:root com os cabeçalhos locais. Só depois da igualdade
foram extraídos Name, basename do programa Exec e campos fechados de condição/
booleanos presentes; argumentos, conteúdos integrais e perfis ficaram privados.

| Input em /etc/xdg/autostart/ | Papel identificado nos metadados / pacote |
| --- | --- |
| geoclue-demo-agent.desktop | Agente demo Geoclue; geoclue2. O input tem NotShowIn=GNOME. |
| gnome-keyring-pkcs11.desktop | Armazenamento de certificados/chaves; gnome-keyring. |
| gnome-keyring-secrets.desktop | Serviço de armazenamento de segredos; gnome-keyring. |
| gnome-keyring-ssh.desktop | Agente SSH; gnome-keyring. Os três inputs limitam OnlyShowIn a GNOME/Unity/MATE; não se consultaram cofres ou identidades. |
| liveinst-setup.desktop | Setup Liveinst; anaconda-live. A presença do input conserva a gestão RPM, sem intenção de o executar ou remover deduzida. |
| nvidia-settings-user.desktop | Cliente nvidia-settings; o input reporta Hidden=false e X-GNOME-Autostart-enabled=true. Não se abriu o cliente nem acordou a GPU. |
| org.freedesktop.problems.applet.desktop | Reporting de problemas; abrt-gui. O input é o link vendor descrito abaixo. |
| org.gnome.SettingsDaemon.DiskUtilityNotify.desktop | Notificações da ferramenta de discos; gnome-disk-utility, com OnlyShowIn=GNOME. |
| sealertauto.desktop | Interface SELinux Troubleshooter; setroubleshoot. Não se leram AVCs ou executaram sugestões. |
| vboxclient.desktop | Cliente da sessão VirtualBox; virtualbox-guest-additions. |
| vmware-user.desktop | Agente da sessão VMware; open-vm-tools-desktop. A presença dos dois inputs não determina as condições efetivas de execução. |

O input ABRT é um symlink root:root para o alvo exato
/usr/share/applications/org.freedesktop.problems.applet.desktop esperado pelo
cabeçalho RPM. A revisão comparou o readlink com essa definição e leu apenas o
alvo público regular, sem outros links/pais redirecionados. O alvo também coincide
em digest, modo e dono com o RPM. Os dois objetos e cabeçalhos permaneceram estáveis;
não se seguiram destinos privados ou arbitrários. Modo 0777 do symlink não atribui
esse modo de escrita ao alvo regular.

As [condições autostart XDG](https://specifications.freedesktop.org/autostart/latest/)
dependem da precedência e do ambiente. A chave
[NoDisplay](https://specifications.freedesktop.org/desktop-entry/latest/recognized-keys.html)
controla a apresentação em menus; não declara supressão do autostart. Hidden,
OnlyShowIn/NotShowIn, TryExec e extensões têm semânticas próprias. Nesta leitura
não se avaliaram overrides HOME, sessão efetiva, executáveis ou o generator;
uma unidade observada anteriormente pode conservar estado/cache de outro momento.

DNF/RPM conserva estes inputs vendor. Uma alteração pessoal futura precisa de
seleção explícita e um único owner para o override, plano/backup/validação e
recuperação no gestor certo. Não copiar outputs gerados para units persistentes,
aplicar o grupo desktop em massa, mascarar serviços ou remover pacotes pela mera
presença dos inputs. Rollback HOME só cobre os seus destinos; RPM/transações e
estado de execução exigem os procedimentos próprios. Não reiniciar a sessão ou
recarregar generators para validar estes metadados.

## Preservação dos inputs vendor — 24-10-2026

`manifests/capture-policy.json` contém agora uma decisão generated_inputs para
system-autostart: preservar os inputs públicos associados a RPMs sob gestão nativa.
É a fonte autoritativa dessa decisão administrativa; os nomes, paths, providers e
datas vêm da observação existente, sem uma segunda lista de aplicações a instalar.
`inspect 'service:user:app-geoclue\x2ddemo\x2dagent@autostart.service' --json` expõe
generated_input_preservation_review e encaminha para este procedimento.

A decisão só se projeta para metadados user completos, confirmadamente gerados,
sem NeedDaemonReload assinalado na captura, input nos diretórios públicos
suportados, associação RPM unívoca e um único generator XDG documentado/associado
a RPM. Falta de política/evidência, input privado, atribuição desconhecida ou target
declarativo lexical sobreposto mantém a revisão aberta. Os aliases/constants de
paths do adaptador anterior conservam a API; a allowlist pública é partilhada.

Os onze casos atuais conservam DYNAMIC/manager=none na unidade agregadora e a
relação com o input externo. A revisão administrativa não declara ativação,
instala pacotes observados, copia outputs ou muda a avaliação de condições.
As políticas literais dos inputs HOME permanecem separadas, assim como o seed
privado KeePassXC, fstab, zram e SSH. Os metadados são datados: presença/conteúdo
atuais, assinatura, links/aliases físicos, overrides, condições e execução continuam
explicitamente não certificados. O teste de sobreposição é lexical; não segue
symlinks para procurar writers ou dados privados.

Para alterar comportamento, identificar primeiro o pacote e o input carregado,
rever a precedência XDG e selecionar um override próprio ou a preferência da
aplicação. A especificação dá prioridade ao ficheiro da conta com o mesmo nome;
isso não autoriza capturar ou substituir o restante autostart. Preparar fonte,
manifesto, plano e recuperação desse alvo. Não editar simultaneamente o payload
vendor por outro gestor, ativar unidades geradas diretamente ou executar Exec/
TryExec/conditions como teste de inventário.

Validar o candidato no âmbito do gestor e, quando autorizado, verificar o efeito
na sessão adequada. Recuperar um override próprio pelo journal HOME; recuperar
uma alteração de pacote pelo plano/histórico DNF e artefactos disponíveis. Um
upgrade pode mudar legitimamente defaults; não restaurar automaticamente o hash
antigo da observação. Esta etapa não oferece rollback de transações RPM ou do
estado das aplicações. Reverter apenas a decisão Git reabre a triagem, sem mudar
os ficheiros do Fedora. Não houve aplicação, reload ou avaliação de condições.

Referências: [generator XDG systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd-xdg-autostart-generator.html)
e [precedência/condições XDG](https://specifications.freedesktop.org/autostart/latest/).

```sh
sysworkspace inspect 'service:user:app-org.freedesktop.problems.applet@autostart.service' --json
sysworkspace generated --json --output local/generated-unit-metadata.json
rpm -qf /etc/xdg/autostart/org.freedesktop.problems.applet.desktop
```

As consultas acima conservam os seus âmbitos anteriores e não repetem por si só
a verificação de bytes desta revisão. Os relatórios privados são
local/system-autostart-vendor-inputs-current.json e
local/abrt-system-autostart-link-current.json. Assinatura, instalador histórico,
overrides e ativação efetiva continuam separados; as 40 revisões de unidades
não foram fechadas por esta comparação.
