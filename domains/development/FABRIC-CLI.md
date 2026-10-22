# Microsoft Fabric CLI global

`inspect fabric-cli` reúne a ferramenta uv e uma preferência JSON selecionada.
O pacote é ms-fabric-cli; o executável documentado pela Microsoft é fab. A versão
e o pedido Python têm autoridade em manifests/tooling.json, sem nova instalação
DNF ou cópia do ambiente uv. Workspaces, aplicações, pipelines, identidades e
dados Fabric dos projetos continuam nos respetivos projetos/serviço remoto.

| Recurso | Fonte e gestor | Limite |
| --- | --- | --- |
| Ferramenta global | tooling.json, tooling/uv | Só PyPI revisto; versão com --locked e Python numérico explícito |
| encryption_fallback_enabled | fragments/fab/config.json, manage por json_keys | Um campo e modo 0600; campos locais restantes são preservados |
| Estado restante de .config/fab | Aplicação, política local em applications.json | Sem captura de auth.json, cache.bin, contextos ou restantes preferências |
| Recursos e dados remotos | Fabric/projeto | Nenhuma consulta, gestão ou restauro por sysworkspace |

## Consultar, alterar e validar

```sh
./sysworkspace inspect fabric-cli --json
./sysworkspace paths fabric-cli
./sysworkspace dependencies fabric-cli --mermaid
./sysworkspace binary fab --json
./sysworkspace plan --layer tooling --tool-kind uv --tool ms-fabric-cli --locked
./sysworkspace plan --layer home --component fabric-cli
./sysworkspace drift --component fabric-cli --json
```

O JSON dos comandos plan/apply do coordenador é apenas preview de comandos, sem
executar gestores. O plano tooling normal constrói os argumentos; não resolve
dependências ou garante downloads/efeitos. --tool exige uma única camada tooling
e um kind explícito; nomes desconhecidos ou origens manuais bloqueiam antes da
instalação. Sem essa opção, permanece a seleção anterior por kind.

Para alterar a preferência, editar o fragmento e rever o plano HOME exato. Para
instalar/reinstalar a ferramenta, rever primeiro o plano tooling selecionado e
aplicar a mesma seleção explicitamente. uv pode obter um intérprete gerido quando
o pedido não está disponível; não substitui o Python RPM da distribuição.
O [contrato uv](https://docs.astral.sh/uv/guides/tools/#requesting-python-versions)
define essa seleção. Captura preserva pedidos Python declarados, sem converter
versões/paths dos ambientes observados em requisitos.

O drift compara presença e o pedido Python com version/version_info de pyvenv.cfg,
lido de forma limitada, sem seguir links ou executar o intérprete/aplicação.
Metadados ausentes deixam a verificação Python unknown, não pacote ausente;
mudanças de versão do pacote continuam informativas. Não prova bytes do intérprete,
dependências, compatibilidade MSAL, PATH efetivo ou funcionamento de autenticação.

## Fallback de autenticação e recuperação

A fonte conserva a escolha true preparada na outra sessão: permite fallback para
cache sem cifra se o backend cifrado falhar. Não força esse backend a falhar nem
prova o formato atual da cache. A [documentação de troubleshooting](https://microsoft.github.io/fabric-cli/troubleshooting/)
descreve a opção; [settings](https://microsoft.github.io/fabric-cli/essentials/settings/)
indica false como default. Rever esta preferência no destino, sobretudo se o
backend cifrado estiver disponível. Não se alterou a autenticação desta máquina.

HOME faz merge parcial e guarda a preimagem completa apenas no backup privado
schema=3. Rollback repõe essa transação com proteção de edições posteriores;
nunca recupera sessões ou tokens Fabric. Consultar [RECOVERY](../../docs/RECOVERY.md).
Instalar uma versão uv anterior é uma operação separada, sujeita à disponibilidade
e compatibilidade; não restaura dados remotos ou caches. Não há transação conjunta
entre tooling, HOME e autenticação. A eventual autenticação faz-se localmente pela
aplicação, sem segredos em argumentos de scripts, Git ou relatórios.

A Microsoft documenta [configuração, cache, autenticação e contextos separados](https://microsoft.github.io/fabric-cli/essentials/file_storage/).
Preservar o estado local e permissões privadas; sysworkspace não o enumera, copia
ou redefine para validar esta integração. Não executar comandos cloud ou auth como
diagnóstico do anfitrião.

## Evidência e limites desta conciliação

O campo público foi transportado sem alterar bytes do índice do checkout
principal para o fragmento deste domínio. O alvo Linux não mudou; o outro checkout
e os seus seis ficheiros staged permanecem intactos. Não houve instalação, login,
logout, leitura de auth/cache ou mudança do valor nativo nesta etapa.

Os metadados selecionados da instalação global confirmaram ms-fabric-cli 1.8.0
e Python 3.13.14. [PyPI 1.8.0](https://pypi.org/project/ms-fabric-cli/1.8.0/)
declara Python >=3.10 e <3.15: 3.13 é a escolha registada desta estação, não uma
restrição geral do Fabric nem prova de indisponibilidade de PyGObject. O código
público instalado foi lido sem importar/executar FAB; confirma strings true/false
e fallback apenas após falha da cifra. Não valida o backend real, login, memória
de sessão ou cache. Os exemplos de recurso remoto pertencem aos projetos.

Em 22-10, o plano HOME seletivo encontrou zero alterações; o drift dos dois
recursos deu ok, sem unknown/diferenças. A consulta de proveniência fab concluiu
por metadados, sem executar o programa. Os testes em HOME temporário verificam
merge/idempotência, captura só do campo revisto e rollback dos bytes/modo
anteriores; sentinelas de auth.json/cache.bin não são abertas. Testes uv cobrem
seleção exata, pedidos inválidos, captura sem promoção de observações, metadados
ausentes/links/FIFO/tamanho limitado e drift Python. Não reinstalam a ferramenta
nem provam funcionamento Fabric/autenticação ou recuperação de dados remotos.
