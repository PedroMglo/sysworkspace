# Pacotes e ferramentas

`manifests/packages.json` define grupos DNF, origens e versões capturadas;
Este diretório contém repos/chaves; packages.json declara os seus caminhos. `flatpak.json` distingue instalações e
branches. `tooling.json` declara extensões, uv/npm; Python user é só observação.
Gestores: `packages.py` e `tooling.py`, orquestrados por `workstation.py`.
O [bootstrap de repositórios e chaves](REPOSITORIES.md) usa agora o motor
transacional system, com verificação dos ficheiros presentes e recuperação das
criações próprias. RPM/DNF conserva as atualizações dos seus ficheiros vendor.
As [exclusões Proton/Terra e NVIDIA/CUDA](POLICY.md) estão fisicamente neste domínio;
repositories consulta opções configuradas por libdnf5 em sandbox. Drift verifica
os padrões próprios e bypass de exclusões sem duplicar a lista desejada ou
interpretar a secção CUDA como requisito de instalação do repositório.

`manual_packages` declara pré-requisitos instalados por receita manual. O catálogo
mostra MANUAL/gestor external e liga à proveniência da aplicação; o plano explica
o limite e exclui esses nomes do DNF. Apply exige presença antes de qualquer
download/escrita e, com `--locked`, a versão capturada. O primeiro caso é
[Coucou](../../docs/COUCOU.md): o asset oficial não substitui automaticamente o fork.

Consultar `list packages`, `inventory`, `discover` e os comandos `apps`, `plan` e
`packages.py verificar`. A consulta [da origem de executáveis](#origem-de-executáveis)
centraliza metadados RPM/uv/npm/Python user e mantém declarações separadas de observações.
Não atribuir origem só pelo nome do binário.
Os [pacotes observados fora dos grupos](OBSERVED.md) têm responsabilidades,
evidências e limites de reconstrução próprios; não são instalações desejadas.
inspect e coverage separam o ciclo de vida nativo revisto de base/installer e
[bibliotecas externas condicionadas à evidência](OBSERVED.md#ciclo-de-vida-externo-condicionado-à-evidência--23-10-2026)
da origem histórica, configuração e recuperação ainda por confirmar.
`inspect --json` inclui também `published_rpm`, com todas as versões/arquiteturas
da captura existente, hash da fonte e limites explícitos de presença/data/origem;
não consulta a máquina nem escolhe uma versão para reinstalar.
O [procedimento RPM manual](MANUAL-RPM.md) permite verificar candidatos oficiais
fixados para DBeaver e Docker Sandbox sem os instalar ou adotar como requisitos.

Alterar o grupo/fonte do manifesto, rever repos/assets e plano, aplicar só a
seleção pretendida. Dependências resolvidas por DNF não são automaticamente
requisitos pessoais. Hardware fica fora de `--todos`. Drift compara presença;
atualizações legítimas de versão são informação. Validação em `check.py`, testes
de pacotes e scanners; limites de disponibilidade/recuperação em
[RESTORE](../../docs/RESTORE.md) e [RECOVERY](../../docs/RECOVERY.md).

## Origem de executáveis

`inspect binary:NOME --json` inclui configuration_responsibilities derivado dos
manifestos existentes: recurso, gestor, domínio, localização, destino, fonte e
âmbito file/link-only/bootstrap-file. Não é uma nova declaração de instalação.
Por exemplo, o gestor HOME é responsável pelo ficheiro rede declarado, mesmo
quando o instalador histórico continua desconhecido. Uma declaração de provider
RPM sem ficheiro não recebe essa responsabilidade. Outros locais com o mesmo
nome, conteúdo atual, destino de links e histórico conservam validação separada.
`coverage --pending --json` mostra os gestores conhecidos junto da pendência de
origem, sem a fechar artificialmente. Usar drift --component binary:NOME para
comparar só os recursos declarados; o comando de inventário binary continua a
ler apenas metadados, sem abrir ou executar o programa.

```sh
sysworkspace list binaries --json
sysworkspace inspect binary:projeto --json
sysworkspace binary ip --json
sysworkspace binary bandit
sysworkspace binary codex --json
sysworkspace binary --catalog --json --output local/binary-provenance.json
# Publicação explícita de metadados sanitizados, sem declarar instalações:
sysworkspace binary --catalog --write --json --output local/binary-provenance.json
sysworkspace drift --component binary:projeto --json
```

`list binaries` e `inspect binary:NOME` são offline. Derivam nomes das fontes
HOME/sistema, comandos RPM declarados e nomes publicados do inventário. Um nome
publicado pode ser um diretório ou estar desatualizado; o recurso executable-name
permanece OBSERVED e não declara instalação. configured-by liga apenas as fontes
geridas; declared-provider é uma expectativa de pacote, sem transferir a sua gestão.

`binary NOME` lê metadados desse nome em seis raízes explícitas: ~/.local/bin,
~/bin, /usr/local/bin, /usr/local/sbin, /usr/bin e /usr/sbin. Não percorre PATH,
aliases/funções da shell ou ambientes dos projetos. Diretórios bin/sbin unidos
por symlink são aceites só se o destino exato for outra destas raízes e ficam
identificados como directory_alias_of, evitando interpretar aliases como instalações.
Pais externos/ilegíveis são unavailable, nunca uma pesquisa vazia bem-sucedida.

A única ferramenta executada é /usr/bin/rpm, com argumentos fixos de consulta da
base de ficheiros. Nunca invoca o programa analisado para obter versão ou testar
arranque. RPM prova associação do nome ao pacote, sem verificar bytes, intérprete,
ACLs ou SELinux; execute_bits também não prova que a aplicação consegue arrancar.

O [leitor de recibos pipx](../development/PIPX.md) relaciona aplicações do pacote
principal no layout global da conta, sem executar o ambiente ou exportar os seus
campos privados; a relação não cria uma declaração de instalação.

Links de ferramentas uv em ~/.local/share/uv/tools são relacionados apenas quando
o receipt confirma nome, install-path e ambiente global. URLs/índices privados
não são exportados; origens manuais continuam manuais. Para npm, lê apenas os
campos selecionados do package.json em ~/.local/lib/node_modules,
/usr/local/lib/node_modules ou /usr/lib/node_modules; nome e bin devem corresponder
ao link. Não executa npm, scripts de pacote ou hooks. Metadados têm limite de
1 MiB, exigem ficheiro regular e recusam symlinks/pais externos. Não segue links
para venvs, instalações autónomas privadas ou workloads fora desses namespaces.

Para entradas regulares da conta ainda sem fornecedor confirmado, Python user
cruza apenas METADATA/RECORD/INSTALLER em ~/.local/lib e ~/.local/lib64,
python3.X/site-packages/*.dist-info. RECORD tem de nomear a entrada bin selecionada;
os outros caminhos registados nunca são abertos. Não importa pacotes nem lê .pth,
direct_url.json, egg-links ou programas. A origem do registry continua desconhecida;
INSTALLER é informação, sem política de instalação/upgrade. Versões concorrentes
ficam ambíguas. Limites de versões, distribuições, diretório e bytes produzem
âmbito parcial explícito; metadados em symlinks não são seguidos.

declared_packages/declarations, provider e provider_resource têm âmbitos distintos.
Uma declaração npm não prova a origem de outra entrada do mesmo nome. Podem coexistir
várias instalações; a consulta não escolhe a que a shell usará nem remove alternativas.
Ausência de provider significa não confirmado, não ausência de gestor.
Instaladores autónomos e layouts sem evidência suportada exigem revisão própria.

### Ficheiros próprios e fornecedor observado — 24-10-2026

`inspect binary:rede --json` distingue configuration_responsibilities,
declared_entry_ownership_review e provenance_review_complete. O primeiro deriva
os writers de files.json/system.json; o segundo associa os ficheiros literais
declarados às localizações da observação datada; o terceiro refere-se apenas aos
providers RPM/uv/npm/Python publicados. Um script próprio não precisa de pertencer
a um RPM para ter um writer conhecido. Isso não prova que os bytes instalados
vieram do Git: usar drift para os alvos geridos, e plan/RECOVERY para alterar/recuperar.

A associação só fecha a triagem de responsabilidade quando **todas** as entradas
sem provider daquela observação são regulares executáveis e têm um único ficheiro
literal declarado nessa localização. Outros locais, symlinks, seeds create-only,
falta de fonte, providers ambíguos e metadados Python incompletos continuam na fila.
Só os pares Linux bin/sbin previstos podem usar directory_alias_of, com os mesmos
metadados e sem cadeia/ciclo; isso não verifica a topologia atual da máquina.
Sem snapshot não se afirma ausência nem cobertura completa dos locais.

Na baseline atual há 28 associações completas de writers declarados. `coverage`
conta-as separadamente dos 156 nomes com providers revistos; não muda a
classificação OBSERVED, manager=none do agregador, instalação desejada ou relações
provided-by. A autoria/instalação histórica e a integridade atual permanecem
desconhecidas. As fontes/destinos continuam a vir exclusivamente dos manifestos;
não existe uma segunda lista de cópias ou instaladores. Não se aplicaram ficheiros
nem se conciliou estado ativo ou preferências DMS/Coucou.

`manual_entry_preservation_review` é uma terceira decisão, explícita em
capture-policy.json: quatro entradas globais de [scanners](../development/NATIVE-TOOLS.md)
ficam preservadas manualmente. Os nomes/locais são exatos; só entradas regulares
executáveis, sem provider ou writer declarado concorrente, podem ser revistas.
Sem decisão, metadados, ou para outros locais/tipos/ambiguidades, a revisão não
fecha. Não se declara provider, versão global desejada, integridade atual ou
instalador histórico. Retirar a decisão reabre a triagem sem alterar a máquina.

`--catalog` consulta apenas os nomes já no catálogo, com limite explícito e quatro
consultas concorrentes; não é descoberta recursiva de binários. O resumo conta
nomes com algum fornecedor, não cobertura de todas as entradas. `--output` grava
JSON privado 0600. O relatório não inclui alvos
privados dos links, conteúdo dos programas ou credenciais. Como são leituras, não
há deployment/rollback novo; mudanças continuam nos gestores originais.

Só `--write` atualiza manifests/observed/executables.json, numa publicação explícita
da conta atual. Publica nomes, categorias de localização, campos selecionados do
fornecedor e data por nome; não publica caminhos nem mensagens livres. Uma captura
selecionada preserva os outros nomes/datas. Erros de leitura das localizações,
entrada vazia ou esquema inválido preservam a baseline. Ambiguidades, origens não
confirmadas e metadados parciais continuam pendentes no coverage. O catálogo offline
mostra a evidência datada e liga aos fornecedores; distribuições observadas não
ganham estado desejado nem entram em apply. Rever o diff e versionar a captura;
para desfazer, restaurar a versão revista deste ficheiro, sem mudar instalações.
