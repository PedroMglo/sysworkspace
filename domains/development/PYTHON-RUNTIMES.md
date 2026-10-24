# Python da conta: relatório uv e responsabilidades

O uv gere instalações Python e ferramentas globais com contratos distintos.
Os intérpretes standalone não são pacotes Python user, ambientes uv tool ou
venvs de projetos. Os seletores Python desejados das ferramentas globais continuam
em manifests/tooling.json; observar um intérprete não acrescenta um requisito.
Projetos conservam os seus ambientes, lockfiles e dependências.

## Consultar e importar metadados explícitos

```sh
sysworkspace inspect binary:python3.13 --json
sysworkspace binary python3.13 --json
sysworkspace binary python3.13 --uv-python-report /caminho/absoluto/relatorio.json --json
```

A segunda consulta conserva o inventário normal, sem executar programas
encontrados. A terceira importa um JSON uv python list fornecido explicitamente
pelo operador. O coletor não executa uv, Python, comandos de versão, hooks ou
programas encontrados. JSON mostra o resultado da leitura, não uma simulação de
instalação. --output guarda o diagnóstico privado pelo escritor existente.

A [documentação uv](https://docs.astral.sh/uv/concepts/python-versions/#viewing-available-python-versions)
descreve a listagem de instalações e os filtros --only-installed/--managed-python.
O [código 0.12.24](https://github.com/astral-sh/uv/blob/0.12.24/crates/uv-python-commands/src/list.rs)
alarga a pesquisa antes do filtro final de instalações geridas. A
[descoberta](https://github.com/astral-sh/uv/blob/0.12.24/crates/uv-python-discovery/src/discovery.rs)
consulta intérpretes. Produzir um relatório pode executar programas e consultar
outros locais; flags offline/no-cache/no-config não constituem isolamento geral.
Por isso não há produção automática desse JSON no inventário. Rever o comando,
ambiente e isolamento apropriados antes de o produzir, sem usar projetos ou
configurações privadas como fontes de descoberta da estação.

## O que constitui uma correspondência

O adaptador aceita no máximo 128 linhas de um JSON limitado a 1 MiB, só CPython
default Linux GNU nas arquiteturas x86_64/aarch64. Exige key, versão, arquitetura
e path concordantes no prefixo convencional .local/share/uv/python/KEY/bin/python3.MINOR,
ou no alias de diretório uv da mesma versão minor.
Outras variantes/downloads ficam fora do contrato; um relatório sem entradas
suportadas é recusado. URLs, campos extra, paths e restantes dados não são
publicados no snapshot de executáveis.

Só associa um link .local/bin/python3.MINOR ao target exato reportado. Um alias
de diretório minor uv só é admitido se o seu único salto apontar precisamente
para a versão completa indicada no relatório. O coletor lê esse link como
metadados e inspeciona apenas o prefixo versionado, sem stat através do alias.
O [contrato uv](https://docs.astral.sh/uv/concepts/python-versions/#minor-version-directories)
documenta esses aliases para atualizações de runtimes.
Recusa outros pais redirecionados, links adicionais no target, nomes diferentes,
ownership inesperado, alvo não regular/executável, escrita de grupo/outros,
duplicados ou metadados que mudem durante a leitura. Não lê os bytes do programa,
recorre a venvs, segue links privados ou executa o intérprete para confirmar a versão.
Uma falha fica não confirmada ou recusa a importação; não prova ausência do Python.

## Publicação, estado desejado e drift

Depois de rever o diagnóstico, acrescentar --write publica apenas a observação
selecionada em manifests/observed/executables.json pelo mecanismo existente.
Uma importação inválida falha antes das sondas e da publicação. --catalog pode
reutilizar o mesmo relatório para nomes já catalogados, sem descoberta recursiva;
um HOME alternativo permite diagnóstico privado, sem publicação como conta nativa.

kind=uv-python e target_scope=uv-python-report identificam a associação explícita.
O catálogo deriva um recurso python-runtime:uv:KEY, OBSERVED/external, e uma
relação provided-by com method=explicit-uv-python-report e effective=false.
Autenticidade/data do relatório, origem histórica e integridade dos bytes não
estão verificadas. A data da captura é a do cruzamento local, não uma certificação
da data de produção do relatório. Não há autoridade de deployment ou ativação.

drift do runtime é excluded por não haver instalação desejada; atualizar uma
versão legitimamente não é drift permanente só por diferir da observação anterior.
Um novo diagnóstico sem o relatório continua sem esse provider, podendo reabrir
a revisão se for publicado; não reutiliza silenciosamente um relatório antigo.
O resultado não prova lançamento, bibliotecas, intérprete efetivo de um projeto,
compatibilidade dos seus ambientes ou escolha do shell/PATH.

## Alterar, reproduzir e recuperar

Para mudar um seletor global já suportado, editar tooling.json e usar plan/apply
do gestor tooling no âmbito autorizado. Instalar/remover/atualizar um standalone
é uma decisão uv separada, que exige rever consumidores e uma versão recuperável;
não é uma ação deste importador. Não alterar runtimes usados por projetos para
conciliar um snapshot. Não converter todos os Python observados em requisitos.

Reverter uma observação no Git não reinstala um intérprete nem repara os venvs.
Backups, pacotes e recuperação de cada projeto ficam no respetivo âmbito. O
snapshot não contém bibliotecas, artefactos de instalação ou dados desses projetos.
A enumeração uv-python e o target_scope novo exigem os leitores atualizados;
para voltar a código anterior, reverter também as observações que usam esse tipo.
Não mudou o schema exterior ou qualquer journal, lock, transação ou destino nativo.
