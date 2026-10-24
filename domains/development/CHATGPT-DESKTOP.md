# ChatGPT desktop: distribuição RPM e estado privado

`component:chatgpt-desktop` localiza a integração global fornecida pelo RPM
chatgpt. O grupo manual chatgpt permite instalação opcional por DNF, com repo/chave
revistos junto deste domínio. Não entra nos defaults ou --todos; não há alvos HOME
ou novo instalador. RPM/DNF conserva updates e ficheiros vendor. A origem histórica,
a autoridade oficial independente da chave e os dados privados continuam separados.
A declaração opcional não solicita instalação na máquina ativa.

```sh
sysworkspace inspect chatgpt-desktop --json
sysworkspace paths chatgpt-desktop --json
sysworkspace binary chatgpt --json
sysworkspace inspect observed-package:chatgpt --json
```

As duas primeiras consultas são offline. Binary observa metadados limitados das
entradas globais/RPM, sem executar a aplicação ou seguir o destino externo do
launcher. A observação publicada não prova presença atual ou identidade dos bytes.
Um nome ausente da baseline também não prova ausência da aplicação na máquina.

## Canal e ficheiros globais

A [documentação oficial](https://learn.chatgpt.com/docs/linux/linux-app) fornece
RPM para Fedora 43/44, x64/ARM64, e descreve atualizações pelo gestor de pacotes
com um repositório do fornecedor. O link publicado usa latest: não fixa a versão
ou o hash do RPM instalado nesta estação.

Na leitura de 23-10-2026, o cabeçalho RPM reportou chatgpt 26.1013.40934-1.x86_64
e https://developers.openai.com/codex/app, atualmente redirecionado para a
documentação ChatGPT. A lista de ficheiros associou os quatro caminhos públicos
projetados por paths. Isto é metadado RPM, não prova de assinatura, conteúdo dos
ficheiros de chave/AppArmor, instalação histórica ou política efetiva.

A leitura limitada do repo confirmou openai-chatgpt, enabled/gpgcheck/repo_gpgcheck
iguais a 1 e baseurl público por arquitetura. Não se importou qualquer chave,
consultou DNF online, instalou ou atualizou a aplicação. A disponibilidade do
download publicado e de repomd.xml para x86_64 ficou não verificada: ambas as
consultas HTTP devolveram 403. Isto não prova inexistência ou falta de suporte.
Não foi criada uma receita de artefacto fixado sem obter/verificar os bytes.
A revisão de 24-10 voltou a confirmar o mesmo EVRA instalado e HTTP 403 nas
duas consultas locais exatas. O leitor web reconheceu o download como RPM, mas
não disponibilizou os bytes: isso também não é prova suficiente para uma receita
fixada. A política de confiança e os dados da conta permanecem intactos.

O ficheiro AppArmor associado ao RPM não comprova que esse mecanismo esteja
ativo no Fedora. Não o carregar, alterar SELinux ou mudar permissões da aplicação
para tentar validar o catálogo. Também não abrir/migrar perfis ou atribuir um
writer às pastas Codex/contas apenas pelo seu nome.

## Fonte e bootstrap opcionais

[Repo](files/etc/yum.repos.d/chatgpt.repo) e
[chave pública](files/etc/pki/rpm-gpg/RPM-GPG-KEY-chatgpt-3BFA0E4AE8B8CC16A2D9BA684A3B4A566C4660E4.asc)
têm a única cópia de bootstrap nestes sources. packages.json liga-os ao grupo
manual chatgpt através de repository_sources. O ficheiro .repo preserva os sete
campos públicos revistos, incluindo gpgcheck=1 e repo_gpgcheck=1; os bytes coincidem
com os ficheiros nativos selecionados. Não se capturaram perfis ou credenciais.

```sh
sysworkspace inspect repository:chatgpt.repo --json
sysworkspace paths chatgpt-desktop --json
sysworkspace plan --layer packages --grupo chatgpt
sysworkspace test --environment vm --scenario chatgpt-repository --json
```

--grupo acrescenta os defaults; rever o plano inteiro, incluindo pré-requisitos
manuais de outros grupos. O plano não abre destinos nem garante disponibilidade
HTTP, efeitos de scriptlets ou ausência de escrita em caches numa operação DNF.
O bootstrap transacional cria ausências, verifica ficheiros idênticos e recusa
sobrepor diferenças, sem importação de chaves ou ações de serviço. Não implica
que a confiança esteja importada numa instalação nova. O DNF conserva o seu
processo nativo de validação/aceitação da chave quando a instalação for escolhida.
Confirmar a autoridade/fingerprint antes de aceitar confiança numa máquina nova.

O source representa a chave já configurada na estação. O seu fingerprint é o
indicado no filename; a verificação local ocorreu em keyring/RPM DB temporários,
sem agente pessoal/YubiKey ou alteração da confiança nativa. Isso verifica apenas
a assinatura sob a chave observada; não autentica independentemente a identidade
da organização. [Decisão e compatibilidade](../../docs/adr/0028-component-repository-bootstrap.md).

O cenário VM exercita só estes dois seeds, owner/mode/SELinux, idempotência,
rollback e recuperação genérica interrompida, sem instalar ChatGPT ou importar
chaves. [Âmbito do ensaio](../../automation/testing/VM.md).

## Artefactos observados — 24-10-2026

A consulta corrente confirmou 26.1013.40934-1 instalada. Um único RPM global no
cache DNF tem 26.1016.51333-1 e 585758949 bytes. O primary em cache lista
26.1021.22027-1: não se associa o checksum dessa outra versão ao RPM preservado.
Assinaturas de repomd e do RPM, incluindo digests internos, passaram sob a chave
nativa observada. O RPM selecionado foi preservado privadamente em local/artifacts,
0600, com hash próprio verificado; nenhum binário entra no Git. A autoridade
independente da chave e a disponibilidade remota das versões não foram provadas.

O artefacto excede 512 MiB e continua sem suporte no revisor de candidatos atual.
Não se aumentou esse limite ou inventou URL/checksum publicado para o conteúdo
local. DNF/RPM continua a via nativa para uma transação futura separada; o arquivo
é um recurso local de recuperação e precisa de backup externo antes de depender
dele num Fedora novo. Não inferir atualização pendente, intenção de upgrade ou
origem histórica só por existir no cache. O cache e a fila offline não foram
modificados e nenhuma versão foi instalada. A observação antiga e o comando
observed-package:chatgpt permanecem consultáveis, com classificação histórica
separada da nova declaração condicional.

## Alterar, validar e recuperar

Antes de reinstalar, confirmar versão/arquitetura e obter o artefacto do canal
oficial. Verificar hash, identidade, assinatura e autoridade da chave sem
enfraquecer gpgcheck/repo_gpgcheck. Rever scriptlets, repositório, dependências,
compatibilidade dos dados e o plano DNF. A [verificação RPM existente](../packages/MANUAL-RPM.md)
pode receber uma receita revista quando existir um candidato público fixado;
não prova, por si, assinatura ou compatibilidade dos dados.

Conservar artefacto anterior e backups privados apropriados antes de um upgrade.
Rollback DNF depende dos artefactos e não recupera contas/conversas nem garante
compatibilidade de um perfil com a versão anterior. Não apagar o perfil, copiar
tokens, fazer logout ou reinstalar a aplicação ativa como ensaio. Os ensaios
futuros devem usar ambiente descartável sem autenticação ou dados pessoais.

Alterar as declarações em manifests/packages.json e os sources deste domínio;
manifests/catalog.json guarda apenas a finalidade e referências do componente.
Validar inspect/paths/check.py e rever o plano do grupo antes de aplicar.
Retirar uma declaração do Git não desinstala o RPM, elimina o repositório/chaves
ou altera a confiança do sistema.
