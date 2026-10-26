# Security Center

Incremento implementado: consultas privadas, análise estática, registo de
metadados e planos sem execução de credenciais na CLI/TUI existente. Não há aplicação independente, novo cofre,
agente SSH, servidor de identidade, instalação global ou serviço residente.
HOME/system, PAM/authselect e assinatura Git conservam os seus gestores.
O [registo da entrega e validação](../../docs/reviews/2026-10-25-security-center.md)
resume os percursos demonstrados e as operações ainda dependentes de autorização.

## Usar a continuação

Os comandos abaixo usam o checkout onde são executados. O launcher global usa o
checkout registado; confirmar checkout, branch e revisão no resumo da interface.
A publicação/adoção de código é separada de aplicar configurações ou credenciais.

```sh
python3 scripts/workstation.py security
python3 scripts/workstation.py security audit --save
python3 scripts/workstation.py security keys --json
python3 scripts/workstation.py security helpers --json
python3 scripts/workstation.py security plan --kind ssh-fido2
python3 scripts/workstation.py security plan --kind tls --reason renewal
python3 scripts/workstation.py security registry
python3 scripts/workstation.py security rotations --json
python3 scripts/workstation.py security certificates
```

A página **Segurança** usa os mesmos leitores/planos. A recolha corre num worker,
permite cancelar e não se repete por tecla. Sem chave ligada, apresenta cobertura
desconhecida/indisponível. Não pede PIN/password em formulários próprios.
A CLI básica não requer Textual. Consultas não criam relatórios por omissão.

`--save` escreve apenas em `local/security/`, excluído do Git, diretório 0700 e
ficheiro novo 0600. JSON contém metadados privados; não publicar inventários.
Diretórios com symlinks são recusados; a criação usa descritores dos diretórios
validados, sem seguir uma substituição por symlink. No HOME alternativo, abrir
ou atualizar o registo não consulta nem permite editar o registo da conta real.
Não há writer público automático. Observação não é configuração desejada.

## Responsabilidades e autoridades

| Responsabilidade | Autoridade |
| --- | --- |
| Hardware identity | YubiKey/FIDO2/OpenPGP/PIV e ferramentas nativas; sem ler PINs, credenciais residentes ou segredos. |
| Personal vault | KeePassXC e backups KDBX privados; sem abrir cofres ou alterar fatores. |
| SSH and signing | OpenSSH, Git e agentes nativos; referências e chaves públicas separadas do material privado. |
| Machine credentials | Serviços/fornecedores/projetos; sem dependência desnecessária de presença humana. |
| Control plane | sysworkspace: evidência, metadados, análise, planos, consentimento e recuperação; sem guardar segredos. |

AI Local, Tesy, Coucou e secrets internos de containers pertencem aos projetos.
Descobrir um serviço não autoriza capturar as suas credenciais.

## O que a leitura comprova

Schema=1 distingue confirmed, unknown, unsupported e not-checked, com data e
limites. Lê .pub imediatos, referências SSH estáticas, três preferências KeePassXC,
Git signing, agente já selecionado e o owner D-Bus existente. Não avalia SSH
Match exec/Include, liga a servidores ou chama métodos de abertura do Secret
Service. GetNameOwner é dirigido ao daemon D-Bus e não ativa um fornecedor.

Os três helpers são dados limitados para AST, sem import/execução, sequer --help.
Retêm-se metadados/hashes e operações reconhecidas; literais, source, caminhos
de cofres e seleção da chave não são exportados. Análise estática não prova
origem, execução anterior ou fatores atuais. Os ficheiros são preservados sob
a política manual de [KEEPASSXC](KEEPASSXC.md).

Lê diretivas selecionadas de gpg-agent.conf, gpg.conf, scdaemon.conf e SSH, sem
includes, tokens, módulos ou agentes. Valores de keyserver/leitor são omitidos.
A seleção/check authselect usa apenas leitura nativa. Consistência do perfil
não comprova autenticação PAM/sudo/login. GnuPG/PKCS#11 efetivos e credenciais de
serviços ainda têm cobertura parcial. Presença de programas/processos não prova conflito ou recuperação.
Um socket inválido do auditor não prova que todos os agentes estejam ausentes.
HOME alternativo não consulta agentes/hardware da sessão real. Não se leem
chaves privadas, known_hosts, authorized_keys, cofres ou secrets de workloads.

O modelo admite só tipo, finalidade, proprietário, fingerprint opcional,
fornecedor, estado, revisão, rotação, dependências e destinos. A projeção pública
exige aprovação por campo **e hash do valor**, além do scanner. Alterar o valor
invalida a aprovação. Nomes/destinos privados não ganham autorização por audit.

## Registo privado e histórico

Há uma autoridade por repositório: `local/security-center/` do checkout principal,
resolvido pelo `git-common-dir`, também quando a consulta parte de uma worktree.
Suporta o checkout habitual com diretório `.git`; outros layouts são recusados
em vez de criar silenciosamente outro registo. Relatórios observados em
`local/security/` continuam separados deste registo de intenção revista.

Consultar ou preparar propostas não cria diretórios/locks. Para adicionar uma
identidade, preparar um JSON privado 0600 a partir do
[exemplo sintético](examples/credential-metadata.example.json), rever os valores
e usar:

```sh
python3 scripts/workstation.py security registry --metadata local/security/identity.json
# Depois de rever a proposta e o token exato:
python3 scripts/workstation.py security registry --metadata local/security/identity.json --confirm TOKEN
python3 scripts/workstation.py security rotations --credential ID
python3 scripts/workstation.py security rotations --credential ID --confirm TOKEN
```

Cada confirmação guarda apenas metadados, após o scanner existente. Alterar o
JSON ou o histórico invalida o token. Não há importação automática das chaves
descobertas. `ssh` conserva fornecedor desconhecido; um algoritmo sem SK não
prova chave privada exportável no disco. `ssh-fido2` deve ser uma classificação
revista. As dependências referem IDs já registados e recusam ciclos; os destinos
e relações são declarações humanas, sem falsa verificação independente.

As revisões numeradas 0600 são publicadas pelo IO atómico existente, num
diretório 0700, com lock separado de metadados partilhado pelas worktrees.
Conservam-se até 128 revisões, 64 identidades e 32 planos; atingir um limite
exige revisão, sem apagar histórico automaticamente. Uma falha após publicação
pode guardar a revisão mesmo que o terminal mostre erro: consultar o registo
antes de repetir. Uma cadeia incompleta/ilegível é erro, nunca registo vazio.
Hashes verificam consistência, não oferecem proteção contra adulteração por
quem controla a conta. Snapshots privados também precisam de backup privado.

Para recuperar metadados antigos, preparar `security registry --restore-revision N`
e confirmar o token exato. Isto acrescenta uma revisão; preserva **todas** as
provas/rotações e não recupera credenciais, cofres, fatores ou acesso revogado.
Não editar/apagar revisões ou locks para contornar erros. Se uma interrupção
deixar um temporário da publicação exclusiva, preservar os ficheiros e rever
inode/hash/links antes de recuperação manual; não há limpeza automática.

## Provas de rotação

Cada plano conserva o snapshot da identidade e a seleção original de destinos.
Mudanças posteriores são assinaladas. Há um
[exemplo de declaração](examples/rotation-evidence.example.json) sem prova real.
Uma prova contém etapa, destino, resultado, referência privada e SHA-256; o
registo não abre esse ficheiro nem aceita conteúdo, PINs ou passwords.

```sh
python3 scripts/workstation.py security rotations --operation ROTATION_ID --evidence local/security/evidence.json
python3 scripts/workstation.py security rotations --operation ROTATION_ID --evidence local/security/evidence.json --confirm TOKEN
```

Resultados são `pending`, `reported-success` ou `reported-failure`, sempre
`user-attestation`, sem verificação pelo sysworkspace ou autorização concedida.
Distribuição/validação exigem um destino selecionado. Uma falha posterior volta
a assinalar esse destino como pendente. A vista mostra recuperação independente
declarada, destinos pendentes e alterações de metadados. Mesmo sem pendências,
a revogação continua sem autorização e a execução nativa está bloqueada.
A TUI permite consultar e pesquisar o registo e concluir os mesmos percursos de
metadados: **Registar identidade**, selecionar → **Editar metadados**, selecionar
→ **Planear rotação**, escolher um plano → **Rever declaração**, ou **Histórico**
→ escolher revisão. As propostas passam pelo scanner, mostram diferenças/âmbito
e exigem checkbox e **Guardar metadados**. O resultado identifica a revisão
verificada e permite voltar diretamente ao registo atualizado.

O formulário aceita só os campos do modelo: não tem PIN, password, token ou
material de chaves. As dependências são escolhidas entre identidades já
registadas; os destinos são referências lógicas, sem ligações de rede. Nenhum
valor descoberto é importado automaticamente. O inventário continua separado.
Mudar outra revisão invalida a proposta. Sem diferenças, a confirmação fica
indisponível e não é criada outra revisão. Uma publicação iniciada corre num
worker de escrita da aplicação: voltar, cancelar leitura ou sair não a interrompem
como se fosse uma consulta. Após erro, reler o histórico antes de repetir.

## Serviços e certificados públicos

Em **Segurança → Serviços e certificados**, escolher uma unidade para consultar
fonte, destino, gestor, relações declaradas e metadados runtime. A seleção vem
dos ficheiros HOME/system e dos controlos enable/disable/restart/requires_unit
já existentes no manifesto, sem uma segunda lista de intenções. Uma declaração
de arranque não torna o fragmento de um pacote num ficheiro gerido pelo Git.
Ausência de diretivas nas fontes selecionadas não cobre credenciais usadas por
aplicações, outros serviços ou workloads. Os valores nunca são apresentados.

Escolher um candidato convencional Cockpit no seletor, ou indicar explicitamente
um ficheiro público, e usar **Consultar público**. A escolha efetiva do certificado
pelo serviço não é inferida da localização. Não há pesquisa recursiva de HOME,
diretórios de chaves ou projetos, nem abertura automática dos candidatos.

```sh
python3 scripts/workstation.py security certificates --public-certificate /CAMINHO/PUBLICO.cert --save
python3 scripts/workstation.py security certificates --public-certificate /CAMINHO/PUBLICO.cert --credential ID_TLS --json
```

O leitor aceita PEM .crt/.cert/.pem regular, com dono/permissões revistos, sem
links. Lê sem buffering e termina no marcador END CERTIFICATE do primeiro bloco;
não lê sequer a linha seguinte. Um bloco privado inicial é recusado antes do seu
corpo. DER e formatos desconhecidos ficam indisponíveis, sem conversão automática.
Só estes bytes públicos são fornecidos por stdin ao OpenSSL. O programa não recebe
o caminho original, não carrega configuração/providers do utilizador e não acede
a chaves, cofres ou rede para esta consulta.

O [OpenSSL x509](https://docs.openssl.org/3.5/man1/openssl-x509/) devolve fingerprint
SHA-256, subject/emissor e datas. **Dentro da validade** significa apenas que o
relógio atual está entre essas datas; não comprova confiança, SANs, revogação,
correspondência com uma chave privada ou utilização pelo servidor. Não há
renovação ou alarme crítico automático por um certificado candidato expirado.

O seletor opcional de identidade TLS compara o fingerprint com o registo privado
revisto e identifica o snapshot de metadados. É prova limitada ao ficheiro público,
não verificação de deployment ou autorização de revogação. O resultado pode ser
guardado privadamente por --save e referenciado num plano; o journal de declarações
continua a distinguir prova fornecida pelo utilizador de verificação do consumidor.

OpenSSL está declarado no grupo opcional seguranca e no mapa de comandos. A
referência de versão/origem corresponde ao RPM já observado; não impõe política
de versão exata por omissão. Nenhum pacote foi instalado nesta intervenção.
Sem a ferramenta ou leitura disponível, a consulta fica desconhecida/indisponível.

## SSH FIDO2 e recuperação preparada

O [procedimento de migração SSH](SSH-FIDO2.md) liga preparação, criação nativa,
distribuição, provas por destino, segunda chave e emergência. Está preparado,
sem criação/registo/revogação reais nesta intervenção.

1. Identificar proprietário/uso: pessoal/GitHub, trabalho, servidores ou
   assinatura. Preservar a assinatura funcional e evitar identidades redundantes.
2. Confirmar modelo, firmware e compatibilidade dos destinos. O
   [guia Yubico](https://developers.yubico.com/SSH/Securing_git_with_SSH_and_FIDO2.html)
   documenta Ed25519 SK residente na série 5 a partir de 5.2.3; FIPS/modelos
   diferentes exigem avaliação. ECDSA SK é alternativa de compatibilidade,
   sem troca silenciosa ou migração de servidores incompatíveis.
   O preview aceita `--algorithm ecdsa-sk` como escolha explícita. O perfil
   residente/UV exige capacidades conhecidas; firmware antigo não perde essas
   garantias silenciosamente. Ver o [guia SSH Yubico](https://developers.yubico.com/SSH/Securing_SSH_with_FIDO2.html).
3. Selecionar uma nova referência sem substituir a anterior. Com capacidades
   conhecidas, o plano pode mostrar argv `ssh-keygen -t ed25519-sk -O resident
   -O verify-required -f …`. A geração exige confirmação separada e frontend
   nativo. Nenhum comando desse tipo é executado pela descoberta.
4. Distribuir a chave pública apenas após aprovação; validar autenticação e
   acesso independente em cada destino antes de retirar a identidade antiga.
5. Revogação exige decisão humana. Não há rollback universal de uma revogação.

`verify-required` exige verificação, por exemplo PIN; toque/presença é uma
propriedade distinta, conforme [OpenSSH](https://www.openssh.org/releasenotes.html).
`ssh-keygen -K` recupera referências residentes escrevendo ficheiros e também
exige confirmação. Credenciais privadas FIDO2 não são clonáveis; uma segunda
YubiKey tem identidade própria e precisa de registo independente nos destinos.

O ciclo discover → assess → plan → enroll → distribute → validate → revoke →
verify → record tem estados planned/blocked, sem execução fictícia. Há planos
distintos para SSH, OpenPGP, PIV, certificados, tokens e passwords de serviços.
Não há expiração igual para todos; fornecedores sem API têm procedimento assistido.
Backups, compatibilidade remota e recuperação testada não são provados pelo plano.

## KeePassXC e emergência

SSH Agent no KeePassXC é cliente de um agente existente, não um novo servidor
ssh-agent. Secret Service é separado; não ativar FdoSecrets ou migrar GNOME
Keyring/KWallet por coincidirem processos. Slots OTP e fatores ficam preservados.

O [KeePassXC](https://keepassxc.org/docs/) usa challenge-response na derivação da
chave do cofre; TOTP/passkeys de entradas não substituem esse mecanismo. Uma
segunda chave para o mesmo cofre pode usar o segredo HMAC previamente preservado
em segurança. Isto é diferente de duas credenciais FIDO2 independentes.
Segundo a [Yubico](https://docs.yubico.com/yesdk/users-manual/application-otp/challenge-response.html),
o segredo configurado não é extraível. Sem recuperação confirmada, conservar
a chave funcional e preparar migração de fatores no KeePassXC nativo, com
backup KDBX privado e teste numa cópia. Não programar slots ou executar helpers
para descobrir o estado. Perder o fator sem recuperação pode impedir abrir o cofre.

Conservar recuperação privada GitHub/servidores e o percurso
[PAM/sudo/login](AUTHENTICATION.md). Para Git, preservar configuração, referências,
hooks e gpgsign até validar uma assinatura nativa. Não fazer reset FIDO2/PIV/
OpenPGP/OTP. Secrets/recovery codes nunca entram em manifestos ou journals.

## Cobertura seguinte

Para credenciais de serviços, começar por unidades declaradas, metadados de
runtime e proveniência do fragmento. Diretivas como LoadCredential/ImportCredential
podem resolver ficheiros ou outras origens; ausência numa unidade não comprova
ausência de credenciais na aplicação. Não consultar valores Environment ou
SetCredential, abrir `$CREDENTIALS_DIRECTORY` ou ler dados de workloads. O
[contrato systemd](https://github.com/systemd/systemd/blob/main/docs/CREDENTIALS.md)
distingue estas fontes e os seus âmbitos.

Certificados exigem seleção própria de conteúdo público. O
[Cockpit](https://docs.cockpit-project.org/cockpit-guide/main/guide/https.html)
documenta a escolha do certificado e da chave separada; o
[código do fornecedor](https://github.com/cockpit-project/cockpit/blob/main/src/tls/cockpit-certificate-ensure.c)
também contempla formatos antigos combinados. Não assumir que a extensão .cert
torna todo o ficheiro publicável. A descoberta não chama certificate-ensure,
renova certificados, abre chaves ou faz handshakes que possam ativar um serviço.
Metadados de diretório e fingerprints públicos convencionais não comprovam a
seleção efetiva de SSH/TLS. A leitura do bloco público está implementada e testada.
A seleção efetiva e as relações com cada consumidor continuam a exigir provas específicas.

Reutilizar ykman, OpenSSH, GnuPG, OpenSC/p11-kit e KeePassXC quando disponíveis.
Não se instalou outro gestor de secrets. step-ca só se justifica após inventário
concreto de uma PKI necessária. Serviços declarados, candidatos públicos e
comparação local de certificados já têm leitor/CLI/TUI. Falta verificar consumidores
reais e as restantes origens não declaradas, com seleção e adaptadores específicos.
A confirmação gráfica de metadados já utiliza o mesmo motor privado
e scanner que a CLI; não acrescenta execução de credenciais. A análise estática
não prova providers efetivos ou as identidades do smartcard. Enrolment/distribuição/revogação reais ficam
sem executor até revisão específica. [ADR 0038](../../docs/adr/0038-security-center-private-metadata.md).
