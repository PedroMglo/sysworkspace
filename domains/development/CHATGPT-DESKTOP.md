# ChatGPT desktop: distribuição RPM e estado privado

`component:chatgpt-desktop` localiza a integração global fornecida pelo RPM
chatgpt. O componente é EXTERNAL, sem pacote desejado, source HOME/system ou
instalador novo. DNF/RPM conserva transações, atualizações e ficheiros vendor;
o sysworkspace regista conhecimento e procedimentos. A decisão de reinstalação
e a origem histórica continuam por rever.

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

Alterar o componente em manifests/catalog.json e validar inspect/paths/check.py.
Retirar esta anotação apenas remove conhecimento do catálogo; não desinstala
o RPM, elimina o repositório/chaves ou altera a confiança do sistema.
