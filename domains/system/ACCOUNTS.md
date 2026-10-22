# Conta de destino, grupos e restauro

O instalador Fedora e as ferramentas nativas de contas conservam a escrita de
identidades. Sysworkspace observa pré-condições e gere os ficheiros HOME/sistema
declarados. Não há um manifesto de contas desejadas ou uma role Ansible a alterar
passwd/group. A observação da máquina atual não é autorização para reproduzir
todos os seus privilégios numa instalação nova.

## Consultar

```sh
sysworkspace inspect accounts --json
sysworkspace paths accounts --json
sysworkspace audit --probe accounts --json
```

inspect/paths são offline e localizam seis inputs externos. A sonda existente
accounts mantém users/groups e acrescenta membros locais dos grupos, seleção do
UID do processo, grupos persistentes dessa conta, grupos do processo e entradas
locais subuid/subgid correspondentes. Lê só quatro ficheiros fixos em /etc, com
limite de 1 MiB por tabela, ficheiros regulares e recusa de symlinks finais/pais.
Não abre shadow/gshadow, HOME ou workloads. A saída omite campos de password,
GECOS e caminhos HOME/shell das tabelas lidas.

Uma tabela principal ilegível/malformada deixa a sonda indisponível. UID local
ausente ou ambíguo não escolhe um nome por NSS. Nas fontes subid, ausência, ficheiro
vazio e leitura indisponível são distintos. complete_in_supported_scope refere-se
à leitura local suportada; não certifica NSS, backend subid, conflitos globais de
intervalos, capacidade de login ou permissões de aplicações. Metadados de grupos
do processo não representam todas as sessões. Uma alteração persistente pode
precisar de nova sessão; isso não é automaticamente drift permanente.

## Preparar uma instalação limpa

1. Criar a conta de destino pelo instalador e validar acesso administrativo e
   recuperação antes das configurações críticas. O [módulo de contas Anaconda](https://raw.githubusercontent.com/rhinstaller/anaconda/master/pyanaconda/modules/users/users.py)
   é um responsável nativo por essa criação; não copiar tabelas da máquina anterior.
2. Rever UID/GID e ownership dos dados que se vão restaurar. A restauração de
   dados/ACLs com IDs numéricos exige um plano próprio se os IDs mudarem. O perfil
   portable não remapeia proprietários de dados externos ou árvores privadas.
3. Executar o gestor HOME como a conta de destino e rever o plano por alvo/perfil.
   Os gestores resolvem as fontes domains/* para os destinos Linux; o HOME e as
   tabelas de identidade não se mudam para dentro do Git. @HOME@ e @USER@ seguem
   os contratos dos gestores; não exigem o nome pessoal da máquina anterior.
4. Instalar os pacotes globais selecionados e rever as permissões necessárias a
   cada consumidor. Contas de serviço criadas por RPM conservam esse ciclo de vida.
5. Restaurar fatores/identidades pelo [procedimento privado de autenticação](../security/AUTHENTICATION.md)
   e dados pelos seus backups. A VM usa uma conta efémera e acesso próprios;
   isso não prova a inscrição ou o login da pessoa numa nova instalação.

As pertenças wheel, kvm, libvirt, docker, ollama e greeter foram observadas na
conta desta estação em 22-10-2026; não são uma lista desejada. wheel identifica
o grupo administrativo convencional, mas a política sudo/PAM efetiva é separada.
kvm/libvirt precisam de revisão dos dispositivos, ACLs, sockets e modo de ligação.
Os papéis e limites de ollama/greeter estão revistos abaixo; não se atribui por
isso a origem histórica da pertença ou uma necessidade universal.
[Docker](https://docs.docker.com/engine/install/linux-postinstall/) documenta que
o grupo docker concede privilégios equivalentes a root; a sua escolha deve ser
deliberada e não resulta da instalação ou observação do pacote.

### Integrações greeter e Ollama

O README instalado do dms-greeter 2.0.0 e o
[upstream](https://raw.githubusercontent.com/duxlabs-dev/dux-greeter/master/README.md)
associam o grupo greeter a perfis por utilizador no ecrã de login. O pacote cria
a identidade de serviço por sysusers/scriptlet; a escolha de membros humanos é
separada. A cache nativa selecionada tinha greeter:greeter 0750, sem ACL adicional:
o grupo permite leitura/travessia, não escrita nessa pasta. Não se inspecionaram
perfis, imagens ou ficheiros da cache. O README também descreve sync completo e
--profile com responsabilidades distintas; não se executou nenhum deles.
Não ajustar permissões ao exemplo genérico da documentação sem rever o destino.

Os scriptlets RPM podem inicializar config greetd, PAM e labels/default target;
ler o plano de pacotes não ensaia esses efeitos. O gestor system conserva os
inputs declarados do sysworkspace; full sync/enable/install exigem rever a
interação com esses inputs antes de execução. A revisão não altera o greeter ativo.

O serviço Ollama carregado declara User=ollama e Group=ollama. O
[instalador upstream](https://raw.githubusercontent.com/ollama/ollama/main/scripts/install.sh)
cria essa conta e adiciona o invocador ao grupo. É uma origem possível compatível
com a observação, não prova de execução histórica ou igualdade de versão.
rpm -q ollama não encontrou esse RPM; /usr/share/ollama tinha modo 0700 e nenhuma
ACL adicional, pelo que a pertença não concede acesso por grupo a esse diretório.
Não se leram modelos, chaves ou dados; outros usos da pertença continuam desconhecidos.
O script não foi executado e os [workloads AI Local](../containers/AI-LOCAL.md)
conservam os seus donos. Nenhuma destas pertenças passa a requisito de instalação.

## Identidades subordinadas e containers rootless

[subuid](https://raw.githubusercontent.com/shadow-maint/shadow/master/man/subuid.5.xml)
e [subgid](https://raw.githubusercontent.com/shadow-maint/shadow/master/man/subgid.5.xml)
aceitam nome ou UID e vários intervalos. A delegação pode vir de files ou de um
plugin escolhido por subid em nsswitch.conf; a sonda não importa esse plugin nem
afirma que os ficheiros observados são o backend efetivo. Defaults de criação
em login.defs também permanecem externos.

[Podman](https://docs.podman.io/en/latest/markdown/podman.1.html) documenta o âmbito
rootless e as configurações da conta. Na estação foram observados intervalos
locais de 65536 IDs a partir de 524288 para UID e GID subordinados. São metadados,
não valores de instalação. Antes de escolher intervalos num destino novo, validar
o backend, os restantes utilizadores e os dados existentes. Alterar intervalos
pode exigir migração específica do storage do runtime; ficheiros Git ou rollback
de /etc não remapeiam imagens, volumes ou dados. [Responsabilidades containers](../containers/HOST.md).

## Alteração e recuperação

Antes de gerir uma pertença, UID ou intervalo, definir intenção, consumidor,
responsável exclusivo e plano de recuperação. As ferramentas Fedora/shadow-utils
são os escritores nativos; nenhuma execução destas consultas lhes passa comandos
de escrita. Uma futura role Ansible só se justifica com recurso concreto, plano,
backup privado, idempotência e recuperação ensaiada, sem escritor concorrente.

Recuperar identidades requer os backups privados apropriados e acesso offline ou
administrativo validado. Não substituir em bloco passwd/group de uma instalação
limpa, que tem contas de serviço próprias. Recuperar pertenças não muda os grupos
já atribuídos aos processos; recuperar tabelas não recupera fatores, ownership de
dados ou mappings de containers. Os journals HOME/system conservam apenas os seus
alvos declarados. A reconstrução integral de contas/permissões ainda exige esses
ensaios para identidades/fatores reais e migração; a prova sintética abaixo tem
um âmbito próprio e os fixtures do parser não a substituem.

## Ensaio isolado de recuperação de identidade

```sh
sysworkspace test --environment vm --scenario accounts --json
sysworkspace test --environment vm --scenario accounts --execute
```

O cenário reutiliza imagem/guarda/overlay/SSH efémero do
[ambiente VM](../../automation/testing/VM.md). O programa
[vm_accounts.py](../../automation/testing/vm_accounts.py) usa apenas nomes e IDs
sintéticos fixos; recusa a estação antes de ler contas, dados ou executar ferramentas.
Não é um gestor de contas do anfitrião. useradd/usermod/groupadd/userdel/groupdel
nativos fazem a escrita, com conta bloqueada/nologin e sem privilégios wheel.

São três arranques e dois reboots normais. O plano não escreve; a criação e
reaplicação verificam identidade, grupos e intervalos locais. Dois ficheiros
sintéticos em /srv conservam bytes, UID/GID, ACL, user xattr e contexto SELinux.
setpriv elimina capabilities e verifica leitura real do ficheiro com ACL antes/
depois da pertença ao grupo; isto não é autenticação PAM ou login.

A remoção da identidade usa userdel sem remove/force e preserva dados. Uma
colisão GID é recusada antes das escritas. A recuperação é interrompida depois
de recriar grupos/UID, antes de membership/subids, e completa-se após reboot por
ferramentas nativas, com idempotência e acesso recuperado. Só as fixtures próprias
são eliminadas; a conta de controlo fedora e restantes identidades conservam-se.

A receita e os metadados de teste ficam no estado privado da VM, sem exportar
shadow ou credenciais. Não se copia uma tabela de identidades para restaurar a
outra. O ensaio não prova passwords/chave/login, recuperação offline real,
remapeamento de dados para IDs diferentes ou storage de containers, NSS remoto,
outros backends subid ou resistência a corte de energia durante useradd/usermod.

O ensaio passou em 22-10-2026 com SELinux enforcing: três arranques/dois reboots,
colisão recusada antes das escritas, acesso ACL recuperado e metadados/bytes
preservados. A imagem base manteve o hash e as chaves locais efémeras foram
removidas após QEMU terminar. A limpeza remove as identidades ativas e os dados
sintéticos; backups/logs nativos ficam no overlay privado, não na estação.
[Resultado reproduzível e fonte ensaiada](../../docs/VALIDATION.md#recuperação-de-identidade-sintética--22-10-2026).
