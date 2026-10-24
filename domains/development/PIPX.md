# Ferramentas globais da conta instaladas com pipx

pipx gere aplicações Python em ambientes isolados e expõe os seus comandos por
links. É o responsável por esses ambientes; sysworkspace consulta metadados e
documenta a fronteira. Não importar pacotes ou executar intérpretes/aplicações
para identificar uma instalação. Os venvs de projetos conservam a gestão própria.

## Consultar e localizar

```sh
sysworkspace binary catt --json
sysworkspace inspect binary:catt --json
sysworkspace paths binary:catt --json
sysworkspace dependencies binary:catt --json
```

binary consulta o estado selecionado; inspect/paths/dependencies usam a observação
publicada e a sua data. Acrescentar --write publica apenas os campos sanitizados
daquela consulta no manifesto observado, sem declarar instalação.

O adaptador existente reconhece o link direto HOME/.local/bin/NOME para
HOME/.local/share/pipx/venvs/AMBIENTE/bin/NOME. Confere tipo regular/permissão
executável do destino, sem ler o seu código, e o recibo pipx_metadata.json desse
ambiente. A associação exige pacote principal sem suffix ou pacotes injetados,
include_dependencies=false, apps/app_paths únicos coincidentes, ambiente
correspondente e schema 0.5 ou 0.6. Não executa pipx, pip,
uv, Python do ambiente ou o comando identificado. Recusa ancestrais symlink,
recibos redirecionados/especiais e metadados acima do limite de 1 MiB.

Só publica pacote, versão, nome do ambiente e registry=unknown. package_or_url,
pip_args, source_interpreter, caminhos privados e restantes campos não são
exportados. Um recibo pode conter credenciais: não guardar o JSON completo,
incluindo o output de pipx list --json, no Git.

PIPX_HOME/PIPX_BIN_DIR personalizados, layout legado, instalações system-wide,
suffix, aplicações injetadas/de dependências e outros schemas ficam não
confirmados. Não se procura recursivamente por ambientes nem se lê o ambiente
da sessão. Ausência de associação não prova ausência do programa ou do pipx.

## Responsabilidade, alteração e recuperação

O recurso observed-tool:pipx:AMBIENTE e a relação provided-by são OBSERVED,
effective=false. Provam correspondência de metadados selecionados, sem certificar
bytes, autenticidade do recibo, origem histórica, registry, dependências efetivas
ou intenção de reconstrução. Não acrescentam pacotes/targets ou um writer novo.

Para alterar uma ferramenta global, rever primeiro a origem e o âmbito na gestão
pipx; comandos de upgrade/reinstall/uninstall alteram o ambiente. Uma adoção
declarativa futura precisa de fonte revista, gestor único, plano e recuperação
testada. Não copiar o venv ou convertê-lo automaticamente em requisito uv/pip.
Autenticação e configuração da aplicação têm armazenamento e backup separados.

Recuperar a instalação exige o procedimento pipx e uma fonte/versão verificadas,
ou backup privado revisto com os seus atributos. Um recibo por si não garante
reinstalação offline, rollback do programa/dados ou disponibilidade upstream.
Os journals HOME/system não recuperam estes ambientes. Reverter só a consulta
não altera a instalação nativa.

Código e observações com o novo provider pipx devem atualizar/reverter juntos:
leitores antigos recusam esse tipo, sem o reinterpretar como npm ou desejado.
Datas dos restantes nomes, manifestos desejados, journals e locks mantêm-se.

Fontes primárias: [funcionamento e links](https://pipx.pypa.io/stable/explanation/how-pipx-works.html),
[metadados e campos privados](https://pipx.pypa.io/stable/reference/metadata.html),
[schema 0.5](https://github.com/pypa/pipx/blob/1.10.0/src/pipx/pipx_metadata_file.py)
e [evolução do schema, incluindo 0.6/backend](https://github.com/pypa/pipx/blob/main/src/pipx/pipx_metadata_file.py).
Estes contratos não identificam a versão do pipx que escreveu o recibo local.
