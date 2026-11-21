# Azure CLI e portais de administração

Instalação global pedida para preparar uma demonstração Microsoft Fabric e gerir
os respetivos grupos Microsoft Entra. O código, dependências, recursos e dados da
demo pertencem ao projeto `/home/pmglo/Projects/fabric-demo`; não são capturados por
sysworkspace.

## Fonte e instalação

Usar o pacote `azure-cli` dos repositórios assinados `fedora` e `updates`, declarado
no grupo opcional `dev` de `manifests/packages.json` e no catálogo de aplicações.
Não é necessário adicionar um repositório RPM de outra distribuição.

```sh
sudo dnf install --repo=fedora --repo=updates azure-cli
az version
az ad group --help
az ad user --help
```

Os comandos `az ad` incluídos no Azure CLI permitem gerir utilizadores e grupos
Entra quando a conta autenticada tem autorização. Instalar o CLI não atribui
permissões no Azure ou no diretório.

Fonte: [instalação do Azure CLI em Linux](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli-linux?pivots=dnf).

Instalação observada em 22/10/2026: `azure-cli-2.83.0-3.fc44.noarch`;
`az version` e a ajuda de `az ad group` executaram com sucesso.

## Portais

| Portal | Utilização |
|---|---|
| [Microsoft Entra](https://entra.microsoft.com) | Tenant, utilizadores, grupos e funções de diretório |
| [Azure](https://portal.azure.com) | Subscrições, recursos, rede e máquinas virtuais |
| [Microsoft 365 Admin Center](https://admin.microsoft.com) | Utilizadores e licenças Microsoft 365, quando disponíveis |
| [Microsoft Fabric](https://app.fabric.microsoft.com) | Capacidades, workspaces, dados e Power BI |

São aplicações web; usar o browser existente. Confirmar sempre o tenant
selecionado. Uma conta pessoal pode gerir um diretório quando tiver acesso e
funções adequadas; o Fabric requer uma identidade e licenciamento compatíveis.

## Autenticação e dados privados

Executar `az login --tenant TENANT_ID --allow-no-subscriptions` e concluir o login
no browser. A opção permite trabalhar no diretório quando não há uma subscrição
Azure associada à conta. A sessão não cria uma subscrição nem uma capacidade paga.

`az account list --query '[].{tenant:tenantId,user:user.name}' --output table`
mostra apenas os identificadores necessários para confirmar o contexto.

`~/.azure`, tokens, cache de autenticação, cookies do browser, passwords e fatores
MFA permanecem locais. Não os exportar, copiar para o projeto ou versionar.
Um login em Microsoft 365/Fabric não garante uma sessão Azure CLI autenticada.

Para remover apenas a ferramenta, rever a transação de
`sudo dnf remove azure-cli`; não apagar caches de contas como parte da remoção.
