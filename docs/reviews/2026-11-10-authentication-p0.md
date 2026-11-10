# P0 #29 — login PAM e identidade U2F instável

## Causa confirmada e alcance

O login usava o origin/appid U2F implícito `pam://$HOSTNAME`, mas a inscrição
funciona com `pam://fedora`. O hostname observado durante a falha era `NOSdrive`;
`/etc/hostname` contém só uma newline, sem nome estático. O sudo ativo tinha,
desde uma alteração local de 03-11, origin/appid `pam://fedora` explícitos. Essa
proteção não estava nas fontes Git nem nos serviços comuns de login.

A reprodução isolada confirmou a discrepância, sem alterar a inscrição:

| Teste na mesma sessão/conta/chave | Resultado |
| --- | --- |
| greetd e login: chave removida, password atual | Ambos aceites à primeira; um prompt de password por serviço |
| greetd: chave ligada, sem fornecer password, hostname NOSdrive | Recusa antes de pedir toque, PAM_AUTH_ERR |
| Serviço U2F isolado com origin implícito | Encontra inscrição/dispositivo, `Key not found in authenticator`; sem toque |
| Mesmo serviço com origin/appid pam://fedora explícitos | Aceite por toque, zero prompts de password, hostname continua NOSdrive |

O debug bruto foi mantido apenas em diretório temporário privado; não foi copiado
para Git e foi eliminado após a análise sanitizada. As duas inscrições foram comparadas em memória e eram iguais. Ambas
tinham modo 0600 e dono esperado; labels SELinux verificadas. O dispositivo FIDO
estava legível/escrevível pelo utilizador via ACL uaccess. SELinux estava Enforcing.

Há uma segunda falha confirmada: o procedimento Git selecionava
`with-pam-u2f-2fa`. O template password-auth tornava U2F suficiente, mas system-auth
apontava para o template vendor e mantinha U2F obrigatório, antes de pam_unix.
O greetd ativo delegava em system-auth. A VM e os testes anteriores até exigiam
recusa de password correta sem inscrição em system-auth. A mudança de delegação
do greeter expunha assim uma política diferente daquela pretendida pelo dono.

A [documentação Yubico](https://developers.yubico.com/pam-u2f/) recomenda
origin/appid explícitos quando o hostname é dinâmico. O
[NetworkManager](https://www.networkmanager.dev/docs/api/latest/NetworkManager.conf.html)
pode obter o nome por DHCP ou DNS inverso quando não existe hostname estático.
O utilizador refere mudança recente de operador/router e ligação por cabo.
A origem do nome foi confirmada por consulta local: a ligação ativa entrega `host_name = NOSdrive`
via DHCP e o DNS inverso do IPv4 dessa ligação devolve `NOSdrive`. Não se
publicaram endereços ou perfis de ligação. Este nome veio da rede; por si só
não é evidência de intrusão.

## Informação adicional do utilizador

Antes de Hyprland: sem chave bastava password; com chave bastava toque. Nos últimos
dias, a recusa intermitente acontecia só no login após ligar o computador. No
incidente, ambos falharam e foi necessária recuperação offline. Descarga total
de bateria parece agravar o problema; o utilizador não a tinha provocado nas
ocorrências intermitentes anteriores.

A dependência de hostname no U2F foi reproduzida e eliminada da configuração
aplicada. A descarga total e o relógio são pistas, não causas confirmadas:
o journal apresenta arranques com datas não monotónicas (inclusive outubro
antes de eventos de novembro). O RTC observado após recuperação estava correto.
Não se provocou descarga total nem se alterou firmware/RTC para testar hipóteses.

## O que continua sem prova histórica

A origem errada explica a recusa U2F reproduzida. U2F obrigatório explica por que
system-auth não oferecia password independente. Não prova que a password antiga
estivesse errada, que um hash tenha mudado, ou que SELinux fosse a causa da recusa.
Na recuperação, mudar feature não bastou; redefinição e relabel precederam o
sucesso. Não há conteúdo shadow ou inscrição versionado nem recolhido para RCA.

Os sete arranques anteriores consultados tinham apenas centenas de entradas,
sem os eventos PAM procurados. Ausência nesses registos não prova ausência de
falhas. O faillock observado após recuperação não tinha entradas e não reconstrói
o estado do boot problemático. Não atribuir estas lacunas ao utilizador.

## Correção e validação

- `/etc/security/pam_u2f.conf` fixa origin/appid `pam://fedora`, a identidade já
  validada fisicamente. Não altera hostname, rede ou inscrições.
- A fonte sudo-yubikey incorpora os mesmos parâmetros já ativos, preservando o
  acesso administrativo existente.
- system-auth passa a ter fonte própria, como password-auth. O gestor substitui o
  symlink em si, sem escrever no template vendor, e permite repô-lo no rollback.
- Ambos os templates usam `with-pam-u2f` suficiente e password suficiente antes
  de negar; o ramo 2FA divergente foi removido. Os inputs não são capturáveis.
- Guardas em `system.wanted`, CI e no helper privilegiado verificam o contrato
  independentemente do campo opcional validation. O ficheiro global só aceita
  origin/appid estáveis e iguais, sem opções de bypass.
- `scripts/authentication.py` recusa seleção 2FA, valida render nativo e os inputs,
  e segue includes dos serviços públicos greetd/login/sudo/Polkit. Não autentica
  nem lê inscrições. Overrides sudoers continuam uma verificação separada.
- Testes com libpam real e pam_start_confdir, num diretório temporário, verificam
  a matriz dos quatro resultados dos fatores e a recusa por conta bloqueada.
  Os módulos permit/deny só representam resultados; isso não prova hardware.
- O cenário VM foi atualizado para seis inputs e password positiva/negativa em
  ambas as stacks, mantendo recusa sudo-yubikey sem inscrição. Relatórios antigos
  continuam históricos; não se declara nova execução de VM sem a efetuar.

O candidato passou no authselect real em Bubblewrap antes da ativação. O teste
transacional temporário confirmou substituição/rollback do symlink e preservação
do vendor. O runbook e a recuperação offline estão em
[AUTHENTICATION](../../domains/security/AUTHENTICATION.md).

## Aplicação e validação na estação

A primeira aplicação preparou três alterações: os dois templates e o ficheiro
origin/appid. Os três inputs sudo já coincidiam com as fontes e foram preservados.
O authselect recusou a feature `without-pam-u2f-nouserok`, que deixa de ser
suportada quando se remove o ramo 2FA que a utilizava. O wrapper repôs os três
inputs pelo journal e restaurou o backup nativo. O rollback foi observado;
nenhuma sessão foi terminada. A seleção corrigida remove também essa feature,
e o preview agora valida list-features antes de renderizar.

A aplicação seguinte concluiu às 22:46, com três ficheiros alterados e os três
inputs sudo preservados. Journal:
`/var/backups/fedora-hyprland/20261110-224638-8nzt4prz`.
Backup nativo: `sysworkspace-p0-before-20261110-224638`.

A seleção ativa ficou `custom/vfoc-yubikey with-silent-lastlog with-mdns4
with-fingerprint with-pam-u2f`; o guardião e `authselect check` passam. Os três
inputs alterados passam `matchpathcon -V`. A verificação RPM de authselect-libs,
excluindo modo/dono/grupo do namespace de teste, não apresentou alterações vendor.

O commit da implementação é `0f96105`, com assinatura ED25519-SK verificada e
hook de commit aprovado. A suite foi executada numa cópia com apenas o delta
P0 sobre HEAD: **2079 testes, zero falhas, 32 skips** de capacidades opcionais.
Ruff/check.py e o scanner fixado Gitleaks passaram. A cópia isolada evita os
mismatches de fixtures de outras alterações em curso; essas fontes não foram
alteradas para fazer passar os testes do P0. Os dez ficheiros e entradas de índice
alheios à tarefa mantiveram os hashes/estados anteriores após o commit.

A validação física posterior confirmou os quatro casos, com hostname ainda
`NOSdrive` e sem alterar inscrições:

| Serviço real PAM | Password sem chave | Chave sem password |
| --- | --- | --- |
| greetd | Aceite; um prompt de password | Aceite por toque; zero prompts de password |
| login (TTY) | Aceite; um prompt de password | Aceite por toque; zero prompts de password |

Uma primeira tentativa de password foi recusada; o utilizador referiu possível
engano na introdução e pediu repetição. Sem qualquer alteração de configuração
entre tentativas, a repetição passou nos dois serviços, seguida do sucesso U2F.
Não se publicou nem guardou a palavra-passe. Resultado sanitizado privado em
`local/authentication-after-fix-20261110.json`.

Os testes chamaram pam_authenticate e pam_acct_mgmt, mantendo a sessão gráfica
aberta. Não abriram uma nova sessão PAM. Login real no greeter/TTY e persistência
após novo arranque continuam uma etapa de aceitação separada; não houve logout,
reboot automático nem nova descarga total de bateria. O issue permanece aberto
até essa validação, sem confundir chamadas PAM bem-sucedidas com boot já testado.

## Confirmação após novo arranque

O utilizador reiniciou normalmente depois dos commits assinados e confirmou
login real por palavra-passe à primeira tentativa, com a chave desligada. O
arranque seguinte teve dificuldades Ethernet/Proton, explicitamente distintas
da sessão: a autenticação não voltou a bloquear. Isso confirma a persistência
da via de password após reboot. A via física U2F já tinha passado nos dois
serviços PAM; não se declara um novo login completo por chave nesse boot.
