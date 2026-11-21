# Autenticação: palavra-passe OU YubiKey

Política atual, revista no P0 [#29](https://github.com/PedroMglo/sysworkspace/issues/29):
sem chave, a palavra-passe basta; com chave, o toque basta, sem pedir também a
palavra-passe. Aplica-se a `system-auth` e `password-auth`: greetd, TTY/login,
Polkit e serviços que deleguem nessas stacks. O bloqueio DMS é separado do greeter;
a preferência revista usa `/etc/pam.d/password-auth`, gerido externamente.

O perfil antigo combinava `with-pam-u2f-2fa` com um password-auth modificado para
alternativas. O system-auth continuava a exigir chave **e** palavra-passe. O
procedimento e a VM anteriores fixavam essa divergência. Isso é uma falha de
política confirmada; não prova a causa da intermitência nem da palavra-passe
anterior. A [investigação do incidente](../../docs/reviews/2026-11-10-authentication-p0.md)
distingue factos, testes e limitações.

## Fontes e autoridade

O grupo manual `yubikey` tem seis inputs. `system.py` instala-os com o journal,
backup, lock e rollback existentes. Não seleciona authselect automaticamente.

| Recurso | Autoridade |
| --- | --- |
| custom/vfoc-yubikey/{system-auth,password-auth} | Cópias próprias em `files/etc/authselect/custom/vfoc-yubikey/`; nunca editar o destino de um symlink vendor. O gestor substitui o próprio link atomicamente e conserva-o no journal. |
| /etc/security/pam_u2f.conf | Origem/RP estável da inscrição desta estação; independente do hostname DHCP. Não contém inscrições nem segredos. Rever a origem da inscrição antes de adotar noutro computador. |
| sudo-yubikey, sudo-password, 90-yubikey-auth | Inputs explícitos: sudo normal só chave; sudo com askpass usa palavra-passe. Esta escolha administrativa é distinta da política de login. A instalação pode afetar sudo imediatamente. |
| Seleção authselect, outputs em /etc/authselect e links /etc/pam.d | Authselect e o respetivo backup nativo. Não copiar outputs gerados para Git. |
| /etc/u2f_mappings e ~/.config/Yubico/u2f_keys | Inscrições privadas. Não capturar, regenerar ou substituir nesta correção. |
| greetd | Grupo `session` separado. Corrigir ambas as stacks evita depender apenas do nome escolhido pelo greeter. Não reiniciar greetd com uma sessão em uso. |

U2F e pam_unix usam `sufficient`, antes de `pam_deny`; um erro obrigatório anterior
continua a impedir sucesso. As verificações de conta/expiração permanecem ativas.
`nouserok` não é permitido no ramo alternativo. O helper privilegiado recusa inputs
com U2F obrigatório, bypass, reordenação ou remoção dos controlos conhecidos,
mesmo quando o payload omite `validation`. `capture: false` protege estes inputs
revistos. `scripts/check.py` verifica o mesmo contrato em CI.

A seleção exige `with-pam-u2f` e proíbe `with-pam-u2f-2fa`. `authselect check`
sozinho só verifica consistência estrutural; executar também:

```sh
python3 scripts/authentication.py --preview  # candidato nativo, sem ativar
python3 scripts/authentication.py            # seleção, inputs e serviços públicos
```

A auditoria de includes não é um interpretador PAM completo. Não comprova posse
da chave, credenciais, sessão gráfica nem overrides privados sudoers.

## Aplicação com acesso preservado

1. Manter uma sessão administrativa já autenticada aberta. Confirmar previamente
   palavra-passe sem chave e toque sem palavra-passe. Não usar logout, bloquear o
   único acesso ou reboot como primeiro teste. Rever inscrições e origem por via
   privada. A origem desta estação só é adotada após autenticação física válida;
   novas inscrições devem usar os mesmos `-o`/`-i`, sem sobrescrever as existentes.
2. Consultar `authselect current --raw` e `authselect check`. Criar um backup
   nativo com nome novo, conservando a seleção original e o caminho comunicado.
   Não acrescentar `--force` a uma configuração inválida.
3. Em instalação nova, criar o perfil **sem --symlink-pam**:

   ```sh
   sudo authselect create-profile vfoc-yubikey --base-on=local --base-on-default --symlink-meta
   ```

   Num perfil existente, o gestor conserva os links antigos no backup; não
   recriar a pasta nem escrever em `/usr/share/authselect/default`.
4. Rever `sysworkspace plan --layer system --system-group yubikey`; aplicar só
   esse grupo com `python3 scripts/system.py apply --group yubikey`. Guardar o
   diretório exato do journal. Os três inputs sudo existentes devem ser revistos;
   não confundir a instalação do perfil com autorização para mudar fatores sudo.
5. Executar o preview acima. Preservar as features locais revistas, substituindo
   explicitamente a feature 2FA por alternativa. Remover também
   `without-pam-u2f-nouserok`: a opção era exclusiva do ramo 2FA eliminado;
   `nouserok` já não existe nestes inputs. Seleção da estação:

   ```sh
   sudo authselect select custom/vfoc-yubikey with-silent-lastlog with-mdns4 with-fingerprint with-pam-u2f --backup=NOME_NOVO_REVISTO
   authselect check
   python3 scripts/authentication.py
   sudo visudo -c
   ```

6. Se o preview/seleção/check falhar, recuperar os inputs pelo journal e o backup
   authselect conforme a fase. Não terminar a sessão administrativa. Validar os
   dois métodos no serviço greetd e login, depois no greeter real e TTY. Um
   reboot/arranque a frio só ocorre depois da validação, com recuperação disponível.

Os dois históricos não formam uma única transação atómica. Uma interrupção exige
rever ambos: seleção/outputs pelo backup nativo e inputs pelo journal system.
Após os inputs estarem repostos, restaurar o backup authselect revisto e verificar
os dois métodos. Não usar automaticamente um backup histórico que reintroduza 2FA.
`rollback` protege edições posteriores; `recover` trata transações interrompidas.
Não alterar os paths/locks legados, apagar marcadores nem usar `--force` como atalho.

## Diagnóstico e recuperação offline

Recolher metadados, features, controlos PAM, estados de conta e eventos relevantes
por boot ID. Após descarga total o relógio pode saltar: filtrar apenas por data
pode ocultar o arranque com falhas. Distinguir falha U2F antes do toque, recusa de
password, falha de conta, SELinux e faillock. Nunca publicar shadow, hashes,
inscrições, conteúdo de debug U2F ou dumps integrais de autenticação.

Se nenhum acesso funcionar, o procedimento observado no incidente foi:

1. Ligar alimentação. Revelar o GRUB com Esc/Shift conforme firmware; selecionar
   a entrada normal e premir `e`. O editor pode usar layout US.
2. Em sistema sem proteção que o impeça, substituir o argumento isolado `ro` por
   `rw`, acrescentar `init=/bin/bash plymouth.enable=0` e arrancar com Ctrl+X.
   A edição é temporária. LUKS exige a chave de desbloqueio; GRUB protegido,
   Secure Boot/lockdown e políticas locais podem exigir media de recuperação.
   Não desativar essas proteções nem desbloquear root preventivamente.
3. Confirmar que se está no sistema instalado. Em `rd.break` pode ser necessário
   montar e fazer chroot em /sysroot; a conta root bloqueada impediu o emergency
   shell neste incidente. O /home Btrfs separado pode ainda não estar montado.
4. Rever authselect e restaurar a política alternativa com backup. Só se for
   necessário redefinir a palavra-passe: `passwd pmglo`, localmente. Não editar
   shadow à mão nem partilhar credenciais. Após alteração offline, criar
   `/.autorelabel`, executar `sync` e, neste shell sem systemd, `reboot -f`;
   deixar o relabel terminar.
5. Entrar por palavra-passe e revalidar a chave separadamente. Alteração PAM,
   redefinição e relabel juntos não permitem atribuir causalidade a um só passo.

Este runbook descreve a recuperação efetivamente executada pelo utilizador;
a correção não força nova descarga de bateria, recuperação offline ou reboot.

## Evidência histórica (anterior ao P0)

Os ensaios abaixo documentam a política antiga e os respetivos limites. A VM foi
agora atualizada para seis inputs e password positiva/negativa também em
system-auth. Um novo resultado só é declarado após execução; não reinterpretar
relatórios antigos como prova da política corrigida.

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
instala os seis inputs, verifica sudoers/labels e idempotência. Após reboot,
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
o controlo Unix positivo/negativo; password-auth e system-auth devem aceitar a
password correta sem inscrição e recusar a incorreta. sudo-yubikey deve recusar sem inscrição, mesmo recebendo
a password correta. Nos três casos positivos também chama acct_mgmt. Não executa
open_session, chauthtok, sudo como o utilizador, greeter ou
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
do SSH da estação. Na política corrigida do P0, system-auth também aceita
a palavra-passe sem inscrição; só sudo-yubikey exige a chave.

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
