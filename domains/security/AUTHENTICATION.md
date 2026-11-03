# Autenticação: fontes, geração e recuperação

O grupo opt-in yubikey gere quatro inputs públicos, não inscrições ou fatores.
Consultar `sysworkspace inspect authentication`, `paths authentication` e
`plan --layer system --system-group yubikey`. Preparar fontes ou consultar planos
não autoriza mudar a autenticação da estação. Os comandos de escrita abaixo são
um procedimento de instalação autorizada, não diagnósticos para executar agora.

O greeter é a interface de entrada onde se escolhe a sessão e se faz login.
greetd gere essa interface e pede autenticação através de PAM; Hyprland arranca
depois do login. O ecrã de bloqueio de uma sessão já aberta é uma função separada.
Uma divergência nos inputs PAM do greetd exige rever a política de autenticação
pretendida; explicar ou reorganizar estes ficheiros não autoriza aplicar a mudança.

Em 24-10-2026, após a explicação dos dois percursos, o utilizador escolheu manter
para reconstrução a política password-auth já versionada em
[files/etc/pam.d/greetd](files/etc/pam.d/greetd). O template personalizado permite
chave ou palavra-passe como alternativas; o ramo U2F de system-auth foi revisto
como required. Os nomes não garantem esse comportamento noutros perfis, e outros
percursos, como biometria, precisam da sua validação. A escolha foi pedida apenas
para o Git. Na [adoção final posterior](../../docs/reviews/2026-10-24-native-adoption.md),
autorizou especificamente aplicar o ficheiro à estação, incluindo GNOME Keyring,
namespace e sepermit opcionais. A transação concluiu com backup; authselect check
passa e sudo, inscrições/chave e a sessão atual foram preservados. Aplicações
futuras continuam a exigir revisão e autorização pertinentes. A prova sintética
password-auth e a comparação dos bytes não são prova de login gráfico, fatores
físicos ou recuperação completa da conta.

## Um escritor por responsabilidade

| Recurso | Autoridade e âmbito |
| --- | --- |
| Custom template password-auth | Fonte em files/etc/authselect/custom/vfoc-yubikey/password-auth; system.py instala o input. authselect expande operadores/feature flags. |
| sudo-yubikey, sudo-password e 90-yubikey-auth | Fontes em files/etc/pam.d/ e files/etc/sudoers.d/; system.py instala, valida sudoers e mantém backup/journal. PAM/sudo consomem estes ficheiros diretamente. |
| Perfil ativo, outputs /etc/authselect e links PAM/nsswitch | authselect. Não copiar outputs gerados para o Git nem escrever diretamente nos links /etc/pam.d/password-auth e system-auth. |
| Templates base local e restantes ficheiros criados com o perfil | Pacote authselect-libs e criação nativa do perfil. Rever diferenças de versão; não capturar recursivamente perfis como estado desejado. |
| /etc/u2f_mappings, ~/.config/Yubico/u2f_keys, inscrições e chave | Gestão privada, fora do Git e dos inventários de conteúdo. Restauro seguro e confirmação física separados. |
| greetd | Input do grupo session, separado destes quatro ficheiros. O ensaio abaixo não ativa o greeter nem testa login gráfico. |

O template password-auth permite o ramo U2F sufficient e o ramo pam_unix
sufficient; o system-auth da base, com with-pam-u2f-2fa, tem o ramo U2F required.
Isto descreve os controlos emitidos, não prova todos os caminhos da stack nem
autenticação real. Os dois inputs sudo escolhem serviços PAM distintos. O sudoers
declara pam_service, pam_login_service, pam_askpass_service e timestamp_timeout=0.
**A sua instalação pode mudar sudo imediatamente**, mesmo antes de selecionar
outro perfil authselect. visudo -c só valida sintaxe, não acesso ou posse da chave.

## Instalação nova e alteração controlada

### Origem FIDO estável do sudo

O input sudo-yubikey fixa `origin=pam://fedora appid=pam://fedora`. Este valor é
a identidade da inscrição existente, não o hostname que o computador deve usar.
Em 03-11-2026, o hostname transitório vinha do DHCP e alternava entre fedora e
NOSdrive. O ensaio PAM isolado, expressamente autorizado, autenticou com
pam://fedora, enquanto o sudo normal falhava. Não se leu/exportou a inscrição.

A origem explícita evita que uma mudança de rede altere essa identidade.
Numa instalação nova, confirmar que a inscrição usa a mesma origem; não regenerar
ou substituir fatores por rotina. A configuração sudo-password e sudoers fica
intacta. Esta alteração desejada requer autorização própria antes da aplicação.
Aplicação seletiva usa o payload do gestor SYSTEM com apenas sudo-yubikey e
nenhuma ação, conservando os locks, preflight, backup/journal e rollback existentes.
Nunca aplicar o grupo inteiro para corrigir este único input. Não alterar
authselect/system-auth, Polkit ou o hostname como efeito indireto da correção.

Ver a [orientação Yubico sobre redes dinâmicas](https://github.com/Yubico/pam-u2f).

### Preparação e instalação

1. Confirmar versão Fedora/authselect, pacote pam-u2f/pamu2fcfg e requisitos da
   stack. Os dois pacotes estão declarados no grupo desktop-base; a imagem mínima
   não contém pam-u2f e o cenário VM prepara agora esse requisito separadamente.
   Manter acesso root/console de recuperação já
   validado, sem depender do sudo que se pretende alterar.
2. Consultar `authselect current --raw` e `authselect check`. Conservar em local
   privado a seleção e os backups necessários. Uma configuração inválida exige
   diagnóstico próprio; não acrescentar --force para a ultrapassar.
3. Preparar/restaurar as inscrições por procedimento privado, com participação
   física do utilizador e permissões revistas. Não executar pamu2fcfg com
   redirecionamento sobre uma inscrição existente nem copiar identidades para Git.
   Confirmar os caminhos esperados pelos dois serviços PAM antes de instalar sudoers.
4. Só numa instalação onde o perfil ainda não existe, criar a base:

   ```sh
   sudo authselect create-profile vfoc-yubikey --base-on=local --base-on-default --symlink-meta
   ```

   Não usar --symlink-pam nesta criação: o password-auth vai ser personalizado.
   A [documentação authselect](https://github.com/authselect/authselect/blob/1.7.1/src/man/authselect.8.adoc)
   define estas opções; a [orientação Red Hat](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/html/configuring_authentication_and_authorization_in_rhel/configuring-user-authentication-using-authselect)
   recomenda cópias dos templates PAM que serão alterados. As cópias restantes
   exigem revisão em atualizações de authselect-libs. Um perfil existente, incluindo
   links antigos, não é recriado nem convertido automaticamente por este procedimento.
5. Rever o plano e aplicar **apenas o grupo autorizado**, conservando o diretório
   de transação comunicado pelo gestor:

   ```sh
   sysworkspace plan --layer system --system-group yubikey
   python3 scripts/system.py apply --group yubikey
   ```

   Os inputs e sudoers são consumidos diretamente; esta etapa já exige todas as
   precauções de acesso. O gestor não seleciona o perfil nem gera os outputs.
6. Rever os outputs sem ativar:

   ```sh
   authselect test custom/vfoc-yubikey --password-auth with-silent-lastlog with-mdns4 with-fingerprint with-pam-u2f-2fa without-pam-u2f-nouserok
   authselect test custom/vfoc-yubikey --system-auth with-silent-lastlog with-mdns4 with-fingerprint with-pam-u2f-2fa without-pam-u2f-nouserok
   ```

   O teste expande templates; não verifica disponibilidade de cada módulo,
   passwords, presença da chave, sessão gráfica ou acesso sudo. Rever requisitos
   específicos de hardware antes de escolher flags como with-fingerprint.
7. Apenas depois da revisão/autorização de ativação, selecionar com backup nomeado:

   ```sh
   sudo authselect select custom/vfoc-yubikey with-silent-lastlog with-mdns4 with-fingerprint with-pam-u2f-2fa without-pam-u2f-nouserok --backup=sysworkspace-before-yubikey
   authselect check
   sudo visudo -c
   ```

   Escolher um nome novo e guardar a localização privada indicada pelo authselect.
   Não sobrescrever backups anteriores. A leitura check e a validação de sintaxe
   não substituem testes reais de acesso com a sessão de recuperação preservada.
   Esses testes exigem decisão explícita e presença física; não são automáticos.

## Recuperação: duas operações distintas

Há dois históricos: o backup nativo authselect para seleção/outputs e o journal
system.py para os quatro inputs. Não há transação atómica conjunta ou rollback
automático de inscrições. Não alterar os paths legados de backups/locks do gestor.

Se o perfil novo foi selecionado, repor primeiro o backup authselect revisto
através de acesso root/recuperação que continue disponível:

```sh
sudo authselect backup-list --raw
sudo authselect backup-restore NOME_REVISTO
authselect check
```

Este comando sobrescreve configuração atual: confirmar nome/conteúdo e eventuais
mudanças posteriores antes de o autorizar. Depois, desfazer os quatro inputs
pela transação exata do gestor. Se houve interrupção antes de ativar o perfil,
confirmar que a seleção anterior continua válida e usar recover para a transação
pendente, conforme [RECOVERY](../../docs/RECOVERY.md). Não usar --force para
descartar edições posteriores. Não eliminar um custom profile que continue ativo.

Reposição de ficheiros não garante recuperação de um sistema sem console/root,
de um greeter bloqueado, de uma palavra-passe desconhecida ou de uma chave perdida.
Esses casos exigem o procedimento de recuperação do Fedora e os meios privados
de acesso correspondentes; esta etapa não os declara ensaiados.

## Prova isolada e limites

```sh
sysworkspace test --environment vm --scenario authentication --json
sysworkspace test --environment vm --scenario authentication --execute
```

Usa o controlador existente, overlay Fedora 44 novo, guardas de identidade,
SELinux enforcing e três arranques. Nenhuma partilha, chave física ou configuração
privada do anfitrião é montada. A conta do fixture tem SSH por chave efémera e
sudo NOPASSWD somente dentro da VM; isso preserva o acesso do teste e **não prova**
que a nova política permita autenticação por palavra-passe/YubiKey.

Authselect real cria e expande o perfil, sem ativação no preview. O gestor real
instala os quatro inputs, verifica sudoers/labels e idempotência. Após reboot,
backup-restore repõe seleção e outputs; o rollback do gestor repõe os inputs.
Uma nova aplicação é interrompida depois do primeiro ficheiro e antes de qualquer
seleção authselect. Outro reboot prova bloqueio de trabalho novo e recover.
Templates vendor permanecem byte-idênticos; inscrições não são criadas.

O primeiro guest observado tinha authselect 1.7.1-1.fc44, mas não tinha pam_u2f.so. A ausência
fica explícita no relatório, em vez de instalar pacotes ou simular sucesso de
autenticação. A interrupção é de processo, não corte de energia. Não se provaram
login/greeter/Cockpit, PIN/password, biometria, chave, políticas Polkit/SSH/SELinux
completas ou recuperação offline da máquina. Relatório privado em
local/fedora-vm-report.json e no diretório UUID da execução; não o versionar.

Na estação, a consulta de leitura de 21-10-2026 confirmou authselect check válido,
as flags documentadas e os controlos renderizados esperados. Os três inputs PAM
legíveis coincidem em bytes com as fontes; o sudoers protegido não foi lido nesta
consulta. O RPM atribui /usr/lib64/security/pam_u2f.so a pam-u2f-1.4.0-3.fc44,
separadamente da ausência desse módulo no guest. Não se leram inscrições, chaves
ou passwords nem se alterou a política ativa. Estes resultados não provam acesso
real por todos os caminhos da stack.

## Dependência PAM no cenário descartável

authentication-packages.json, em automation/testing, fixa quatro RPMs públicos
Fedora 44 para esse cenário: libcbor, libfido2, pam-u2f e pamtester. É uma dependência do
ensaio, sem substituir os requisitos do anfitrião em packages.json ou introduzir
outro writer do módulo. [Fedora](https://packages.fedoraproject.org/pkgs/pam-u2f/pam-u2f/fedora-44.html)
identifica as dependências do pacote; [Yubico](https://developers.yubico.com/pam-u2f/)
distingue instalar o módulo de configurar PAM e inscrever um autenticador.

O controlador obtém/verifica os artefactos antes da VM. No guest, depois de
confirmar produto/UUID/Fedora/conta root, verifica snapshots dos quatro RPMs antes
do DNF offline com assinatura obrigatória. Protege os pacotes iniciais e recusa
outras versões instaladas; não faz upgrades. A segunda aplicação é idempotente.
O helper verifica o hash do módulo face ao RPM, carrega-o num processo Python
isolado, resolve os símbolos PAM e valida o contexto SELinux. Esse verificador
de loader não chama funções PAM. O ensaio de comportamento abaixo usa pamtester
separadamente, sem inscrever chaves ou comunicar com um autenticador físico.

Após reboot e recuperação dos ficheiros/seleção authselect, retira só os pacotes
novos e confirma a baseline RPM completa. O checkpoint privado de pacotes não
substitui o journal system nem é um gestor de produção; o fixture só tem um
controlador. Uma alteração independente ou baseline incompatível bloqueia a
remoção. A falha preserva o overlay e os relatórios; os mocks cobrem transação
parcial, mas não provam recuperação de power loss durante RPM/DNF.

A prova de pré-requisitos descrita nesta secção remove o módulo ausente como
pré-condição; por si não prova login/password/YubiKey, inscrições privadas, greeter/Cockpit ou
recuperação offline da estação. Esses testes conservam o seu procedimento e
limites; não se encaminha USB nem se copiam identidades para a VM.

Em 22-10-2026, a fonte c6f7cb83e4b11cc2f1aa40f720e2c3062d015961 passou a VM
b434a8a51a88494cab46c47932286d1d: três arranques, dois reboots, SELinux enforcing,
loader/digest/labels válidos e recuperação da lista RPM inicial após recuperar
os inputs/seleção authselect. Só pam-u2f foi acrescentado e removido; as duas
bibliotecas já existiam. A suite completa passou 1347 testes nativos e Fedora
isolado. [Evidência e limites](../../docs/VALIDATION.md#pré-requisitos-pam-na-vm--22-10-2026).

## Comportamento PAM com identidade sintética

O cenário utiliza [pamtester do Fedora 44](https://packages.fedoraproject.org/pkgs/pamtester/pamtester/fedora-44.html),
fixado no bundle de ensaio, e a sua [interface upstream](https://pamtester.sourceforge.net/).
Não cria um motor próprio de conversação PAM. Depois de selecionar o perfil
revisto, cria apenas na VM a conta sysworkspace-pam-fixture (UID 21001, grupo
nobody), sem HOME, mail, subids, shell de login ou privilégios. Uma colisão de
nome/UID ou caminho bloqueia o ensaio antes da escrita. A conta fedora e o acesso
SSH/NOPASSWD do controlador mantêm-se independentes desse fixture.

Uma password aleatória existe em memória e passa por stdin a chpasswd YESCRYPT
para preparar a conta. [Shadow](https://github.com/shadow-maint/shadow/blob/master/man/chpasswd.8.xml)
documenta stdin e a seleção explícita do método; isso prepara o fixture sem testar
a stack de mudança de password. O hash correspondente existe só nas tabelas e
backups locais da VM. Não se transporta uma identidade ou password da estação.
Subprocessos não expõem stdout/stderr ou buffers de timeout nos relatórios.

O pamtester chama authenticate nos quatro serviços existentes. sudo-password é
o controlo Unix positivo/negativo; password-auth deve aceitar a password correta
e recusar a incorreta. sudo-yubikey e system-auth devem recusar sem inscrição,
mesmo recebendo a password correta. Nos dois casos positivos também chama
acct_mgmt. Não executa open_session, chauthtok, sudo como o utilizador, greeter ou
login completo. O retorno de pamtester é sucesso/falha; não identifica sozinho
o código PAM específico ou cada decisão interna dos módulos.

A conta de teste é removida em finally, sem --remove/--force. As tabelas ativas
passwd/shadow/group/gshadow/subuid/subgid devem voltar aos hashes iniciais,
comparados apenas em memória, e os ficheiros PAM gerados devem permanecer iguais.
Uma identidade alterada independentemente é preservada para revisão. O cenário
repete o ensaio após reboot antes de restaurar authselect e os ficheiros. Não
prova recuperação de power loss durante criação da conta, um login interativo,
PIN, biometria, sucesso com chave física ou recuperação offline do anfitrião;
uma falha conserva o overlay privado para diagnóstico ou descarte.

A fonte 28c103e4704a7b8ab9840f6b6e5d3761ec42c57c passou o ensaio completo
cbcbb1f82735480581ff8aa6e8f06602 em 22-10-2026: seis chamadas authenticate e
duas acct_mgmt antes e depois de reboot, remoção da conta de teste e recuperação
das tabelas ativas/ficheiros/perfil/pacotes. Só pam-u2f/pamtester foram adicionados
e removidos, preservando as bibliotecas existentes. Suite: 1355 testes nativos
sem skips e 1355 Fedora 44 com 28 skips. [Evidência e limites](../../docs/VALIDATION.md#chamadas-pam-sintéticas-na-vm--22-10-2026).

## Sessão SSH com password e identidade sintética

A extensão de 23-10 do cenário authentication usa o servidor/cliente OpenSSH
nativos e o PAM sshd do guest, com auth/account/session a incluir password-auth.
[UsePAM](https://man7.org/linux/man-pages/man5/sshd_config.5.html) abrange esses
percursos; o teste exige a configuração efetiva e um comando executado com o UID
sintético, além da autenticação. Não altera stacks, perfis, inscrições ou política
do SSH da estação. system-auth conserva o requisito U2F e a recusa sem inscrição.

O servidor existe só numa network namespace com loopback, separado do SSH de
controlo. Tem uma chave efémera fixada no cliente, apenas password, utilizador e
comando id -u autorizados, sem TTY/forwarding/root. O fixture usa o backend público
DEFAULT crypto-policies e restorecon somente nos seus ficheiros temporários;
não relaxa SELinux ou instala módulos. Uma identidade UID21002/GID nobody, sem
HOME/mail/subids, recebe password aleatória privada. A sessão correta tem de
retornar esse UID; a errada tem de terminar com recusa de autenticação específica.
Falha de conexão, host key ou exit 255 genérico não conta como esse controlo.

O controlador não regista credenciais, stdout/stderr de autenticação ou passwords
em argv/ambiente. O askpass lê só o ficheiro privado temporário; chave/password
são removidas no finally. A remoção da identidade recusa alterações independentes,
não usa force/remove e exige tabelas ativas/PAM iguais. Só termina sessões da
identidade criada no guest. Namespace e ficheiros próprios são removidos no sucesso;
um log privado do servidor pode ficar para diagnóstico em falha.

O ensaio 1a4f686642e549e580e179b3696d82b1 passou com a árvore preparada
73c2aa0a4727529df0dc450418e129b501e27f7b: três boots/dois reboots,
password correta/UID esperado e errada recusada antes/depois do reboot, juntamente
com os controlos PAM anteriores e a recuperação de perfil/ficheiros/pacotes.
As identidades, namespace e credenciais próprias foram removidas; SELinux ficou
Enforcing e a imagem base/estação não foram alteradas. Os testes adicionais de
limpeza com mocks não modificam o helper dessa prova.

Isto comprova uma sessão SSH de comando na configuração sintética delimitada.
Não prova consola, greeter/Cockpit, sessão gráfica, sucesso com YubiKey, política
SSH efetiva da estação, todos os módulos/contextos ou recuperação offline.
Os campos anteriores password_login_proven/full_authentication_reconstruction_proven
continuam false no seu âmbito geral; os novos resultados SSH têm nomes próprios.
