# Migrar SSH humano para FIDO2, preservando acesso

Procedimento preparado, **não executado nesta entrega**. Cada criação na chave,
registo remoto, teste de autenticação e revogação exige autorização específica.
A descoberta não realiza estas etapas. Não migrar identidades automáticas de
serviços para um fator que dependa de presença humana.

Intenção deste perfil: manter as chaves privadas de SSH humano no hardware.
Chaves públicas, handles FIDO2 e referências de agentes/cartões podem continuar
locais. A presença de um ficheiro sem .pub não prova, por si só, uma chave privada
exportável; um algoritmo sem SK também pode vir de OpenPGP/PIV. Exigir evidência
do fornecedor e da finalidade, sem remover candidatos automaticamente. A ausência
de material exportável não é certificada por uma contagem de ficheiros.

## Escolher e preparar

1. Consultar `security keys`, a assinatura Git e os agentes, pela CLI ou página
   Segurança. Identificar proprietário e usos reais antes de criar outra chave.
   Preservar a assinatura YubiKey já funcional, hooks e configurações Git.
2. Rever destinos e compatibilidade do cliente/servidor. O perfil preferido é
   Ed25519 SK residente com UV. O [guia Yubico](https://developers.yubico.com/SSH/Securing_SSH_with_FIDO2.html)
   delimita firmware e a alternativa ECDSA; o preview não reduz requisitos
   silenciosamente. Capacidade do modelo não comprova PIN ou enrolment existentes.
3. Confirmar uma via independente de recuperação por destino, incluindo conta
   GitHub, servidores e o próprio Fedora. Manter a sessão/acesso antigo disponível.
   Não testar recuperação desligando a chave funcional ou terminando sessões.
4. Rever os metadados privados no [registo](CENTER.md#registo-privado-e-histórico):
   finalidade, responsável, destinos e dependências. Não guardar contas privadas,
   PINs, tokens ou códigos de recuperação no Git.
5. Escolher referência **nova**, sem ficheiro, `.pub` existente ou ancestral
   symlink. Na worktree desta continuação, o seguinte prepara apenas um preview:

   ```sh
   python3 scripts/workstation.py security plan --kind ssh-fido2 --reference "$HOME/.ssh/id_yubikey_new"
   ```

   Para compatibilidade revista, acrescentar `--algorithm ecdsa-sk`. A ausência
   de comandos no resultado significa pré-requisitos por resolver. Não ignorar
   blockers, baixar UV ou trocar o algoritmo por tentativa automática.

## Criar, distribuir e validar — depois de autorização

O plano pode propor `ssh-keygen -t ed25519-sk -O resident -O verify-required -f …`.
O operador deve rever novamente referência, chave física e perfil selecionados
imediatamente antes da operação nativa. PIN/password ficam no frontend nativo;
nunca em argv, variáveis, formulários próprios, chat ou journals.

A [documentação OpenSSH](https://man.openbsd.org/ssh-keygen) distingue o handle
local da chave privada do autenticador. O ficheiro de referência continua local,
com permissões privadas; a chave pública pode ser distribuída após revisão.
`verify-required` solicita verificação do utilizador; não é apenas presença/toque.
Não usar `no-touch-required` para tornar uma rotina automática conveniente.

Validar o fingerprint da nova `.pub`, associá-lo à identidade revista e guardar
referência privada à prova. O registo não lê o conteúdo da referência privada.
Um hash de prova ou uma declaração de sucesso não comprova uma autenticação.

Distribuir só a chave pública nos destinos exatos aprovados. Para GitHub, usar
o percurso nativo de [adicionar chave SSH](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/adding-a-new-ssh-key-to-your-github-account).
Autenticação e assinatura são registos distintos; não alterar a assinatura
existente para concluir uma migração de autenticação. Nos servidores, o gestor
do destino conserva autoridade sobre `authorized_keys`; não substituir o ficheiro
inteiro ou mexer em acessos de outras contas/projetos.

Testar destino a destino, selecionando a identidade nova e revendo também
IdentityAgent, IdentitiesOnly e eventuais ProxyCommand/Match exec. Estes últimos
não são avaliados pelo auditor. Confirmar a identidade usada e o acesso esperado;
um agente com outra chave ou uma sessão antiga pode mascarar uma falha da nova.
Manter verificações de host key e políticas criptográficas. Uma falha de rede ou
pedido de PIN não prova perda/revogação de uma identidade.

Registar provas por destino e um teste independente de recuperação. Só depois
rever separadamente a remoção da chave antiga em cada fornecedor. O Security
Center mantém execução/revogação bloqueadas, mesmo quando há declarações de
sucesso. Não há rollback que faça um fornecedor aceitar de novo uma chave revogada.

## Segunda chave e emergência

Uma segunda YubiKey recebe credencial FIDO2 **independente**: criar e registar a
sua chave pública separadamente e testar os destinos. Não clonar a chave privada
da primeira. Distinguir isto do fator HMAC do cofre, conforme [KeePassXC](CENTER.md#keepassxc-e-emergência).

Para recuperar handles residentes num computador confiável, preparar um
diretório privado vazio e selecionar a chave física correta. `ssh-keygen -K`
escreve referências/chaves públicas no diretório atual e requer autorização;
não é inventário. Rever fingerprints antes de instalar os handles ou adicioná-los
ao agente. Não usar `ssh-add -D` para testar: removeria outras identidades.

Em perda/compromisso, usar a via independente para rever destinos e revogar só
as identidades afetadas após decisão humana. Conservar o histórico das provas e
marcar os destinos ainda pendentes. Uma chave física perdida não pode recuperar
as suas credenciais privadas. Para login/sudo e assinatura Git, seguir também
[autenticação e recuperação](AUTHENTICATION.md); não converter esta emergência
em reset FIDO2, OpenPGP, PIV ou OTP. Sem via testada, registar a lacuna e preservar
os acessos funcionais, sem prometer recuperação garantida.

## Retirar um ficheiro local por decisão específica

A política normal conserva acesso e recuperação antes de retirar uma identidade.
Se o utilizador decidir explicitamente eliminar uma referência/chave local sem
backup, explicar primeiro que o acesso pode deixar de ser recuperável. Essa
autorização é para o ficheiro exato; não autoriza revogar chaves remotas, alterar
agentes, remover identidades da YubiKey ou editar vários destinos por associação.

O procedimento manual regista privadamente âmbito, autorização e metadados de
inode/dono/modo, sem abrir o conteúdo. Recusa links, entradas não regulares,
hardlinks e mudanças concorrentes. Uma publicação temporária no mesmo diretório
pode isolar atomicamente o inode selecionado antes da remoção; não é uma cópia ou
backup. Verificar a identidade antes de eliminar e sincronizar o diretório. Se a
identidade não coincidir, conservar o ficheiro e exigir revisão, sem o apagar.

Conservar chave pública e referências de configuração quando essa for a seleção
revista, para identificar os consumidores e permitir revogação posterior separada.
Registar ausência do caminho e preservação da assinatura Git. Não prometer que
apagar um ficheiro elimina cópias anteriores, snapshots, identidades carregadas
em agentes ou a autorização nos servidores. Não executar limpeza recursiva,
secure erase ou pesquisa de dados privados para certificar uma ausência global.
O journal só contém metadados privados; sem backup, não oferece rollback do conteúdo.

## Confirmar a ligação de referências SK ao hardware

Uma chave pública SK e um ficheiro associado são indícios, não prova de que esta
YubiKey detém a identidade. Com autorização expressa, preparar um desafio local
aleatório e um signer permitido construído apenas da chave pública selecionada.
OpenSSH pode assinar o desafio pela referência existente e verificar a assinatura
contra essa chave, num namespace exclusivo de verificação. Não é um commit Git,
enrolment, autenticação remota ou alteração de configuração.

O plano privado fixa referências/fingerprints e metadados antes da operação.
Usar o provider interno OpenSSH e não disponibilizar SSH_AUTH_SOCK ao processo
do ensaio, para não aceitar uma assinatura de um agente em cache como prova do
dispositivo presente. PINs e toque são tratados pelo frontend SSH nativo;
sysworkspace não recolhe esses valores. Parar na primeira falha, sem repetir PINs
ou trocar configurações automaticamente. Conservar só provas públicas privadas
por omissão, sem publicar relações de contas/destinos.

Limitar o tempo da operação nativa. Se expirar ou for interrompida, terminar
apenas o grupo de processos criado por esse ensaio, incluindo o seu frontend;
nunca procurar ou terminar agentes e diálogos partilhados. Validar esta limpeza
com processos sintéticos antes do ensaio físico, sem repetir a assinatura.

Uma assinatura válida prova a operação daquela identidade no ensaio delimitado.
Não prova residência, UV, ausência de cópias noutros locais, todos os agentes ou
recuperação. Uma falha também não prova ausência da chave. O
[manual OpenSSH](https://man.openbsd.org/ssh-keygen.1) descreve assinatura e
verificação de ficheiros; o
[código 10.2p1](https://github.com/openssh/openssh-portable/blob/V_10_2_P1/ssh-keygen.c)
separa esta operação de geração e trata o PIN no cliente nativo. O catálogo
continua a separar identidades humanas das identidades automáticas do anfitrião.
