# ADR 0016 — Preferências TOML parciais com TOML Kit

Estado: aceite; 21-10-2026. Fontes e gestores preparados, sem aplicação nativa.

A consulta seletiva nativa posterior encontrou zero alterações nas preferências
Atuin/OpenLogi e conservou os hashes dos dois ficheiros. Não é necessário aplicar
para igualar essas folhas; os efeitos GUI, dispositivos, login e sincronização
continuam separados da conformidade dos ficheiros.

## Problema e alternativas

OpenLogi 0.8.3 partilha config.toml entre GUI e agente: o ficheiro contém
preferências, identidades, capacidades e estado de seleção. Atuin admite também
cabeçalhos de autenticação. Substituir ou capturar estes ficheiros completos
contraria a responsabilidade limitada às preferências revistas.

Manter cópias completas perpetuaria o conflito. Invocar os clientes para editar
preferências introduziria efeitos e recuperação distintos. Um parser TOML próprio
duplicaria uma ferramenta madura. Chezmoi/Ansible seriam escritores adicionais
sem melhorar o protocolo HOME existente. Escolhe-se TOML Kit para edição parcial
no mesmo gestor HOME, mantendo stdlib tomllib como validação semântica independente.
[API da biblioteca](https://tomlkit.readthedocs.io/en/latest/quickstart/),
[configuração OpenLogi 0.8.3](https://github.com/AprilNEA/OpenLogi/blob/v0.8.3/docs/CONFIGURATION.md),
[campos Atuin](https://docs.atuin.sh/main/configuration/config/).

## Autoridade e contrato

files.json continua a mapear uma fonte para um destino Linux. O novo
install_policy=toml-fragment é exclusivo dos outros formatos; as folhas da fonte
são as preferências selecionadas. Cada segmento de chave é literal, incluindo
nomes de dispositivos com pontos; não há seletores por glob ou avaliação TOML.
toml_initial_keys contém caminhos segmentados para metadados usados só na criação.
Num ficheiro existente esses campos ficam intactos, mesmo ausentes; capture
conserva os valores iniciais do Git, sem importar os da aplicação.

O merge preserva os valores não selecionados e verifica a semântica final contra
uma cópia do original com apenas as alterações escolhidas. Sem diferenças de
valores, devolve exatamente os bytes originais. TOML Kit conserva comentários e
estilo onde suportado; não há promessa de identidade textual quando há alterações.
Conflitos entre tabela/escalar, sintaxe inválida, tamanho superior a 2 MiB ou
biblioteca indisponível falham explicitamente, sem substituição integral.

capture parte da fonte revista, copia somente folhas selecionadas com o mesmo
tipo e não copia comentários, campos extra ou metadados iniciais nativos. A lista
de preferências continua a precisar de revisão de privacidade: tipos por si só
não provam que um valor seja público. Backups completos são privados em .local/state/hyprland-setup/,
conforme o protocolo existente; não são fragmentos publicáveis.

partial_snapshot liga a preimagem aos mesmos bytes e modo usados no merge para
TOML/INI/JSON/DMS. Recusa folhas não regulares e symlinks sem os seguir. Uma edição
posterior da aplicação provoca o conflito já validado pelo motor de transações,
em vez de ser confundida com a preimagem do plano. Isto não bloqueia a aplicação
externa nem elimina todas as corridas possíveis durante uma publicação.

## Fontes reorganizadas e responsabilidade

- Atuin: domains/desktop/fragments/atuin/config.toml gere enter_accept; sync.records
  serve só para criação inicial. Histórico, autenticação, chaves e campos restantes
  ficam locais. O valor de enter_accept já estava declarado; não é ativação nova.
- OpenLogi: domains/hardware/fragments/openlogi/config.toml e o fragmento portable
  contêm preferências selecionadas; schema_version é inicial. Identidades,
  capacidades, seleção e update_prompt_seen deixam de ser requisitos Git.
  As preferências por dispositivo do perfil original conservam as chaves antes
  revistas; o perfil portable não declara dispositivos físicos.

As fontes completas anteriores são removidas e os hashes/contratos antes/depois
ficam em tests/fixtures/reviewed-home-policy-changes.json. Destinos .config,
modo 0600, perfis e gestor HOME não mudam. applications.json declara apenas a
preservação do restante namespace; não duplica seletores ou valores das fontes.
O catálogo deriva comparison_scope=toml-keys e separa metadados iniciais.

A unidade HOME openlogi-agent.service continua por rever: o upstream 0.8.3 pode
reescrevê-la para launch-at-login. Este ADR não a converte em seed nem resolve a
intenção da ativação. Não iniciar/recarregar OpenLogi para testar preferências.
O [ADR 0017](0017-application-service-ownership.md) resolve depois a duplicação
da unidade/link e conserva a revisão de origem, outros drop-ins e runtime.

## Runtime e ensaios

python3-tomlkit pertence ao grupo default gestao; já existia na máquina observada,
sem instalação nativa nesta etapa. requirements/runtime.in/.txt fixam TOML Kit
0.13.2 com hashes para ambientes de projeto/CI. security.in inclui esse runtime:
o audit do lock de segurança cobre também esta dependência. O launcher isolado
usa o RPM da distribuição, não o user site ou uma biblioteca privada de projeto.

O contentor declara a dependência na imagem de teste. A VM continua a usar a base
imutável e rede restrita. runtime-packages.json fixa o pequeno RPM oficial Fedora
44 por URL/tamanho/hash; no anfitrião só se verificam bytes e assinatura com a
confiança RPM existente. No guest identificado, um snapshot privado é verificado
com o certificado Fedora fixado e instalado por DNF com todos os repos desativados
e localpkg_gpgcheck=1. Não se alteram pacotes, chaves ou políticas do anfitrião.

Os testes usam preferências reais e estado privado sintético, comentários,
chaves literais, captura tipada, idempotência, conflitos e rollback com os journals
HOME existentes. A suite TOML integra também o cenário journald da VM. As provas
atuais e os limites ficam em VALIDATION; não provam os efeitos GUI/dispositivos.

## Compatibilidade, adoção e recuperação

Usar código, biblioteca e manifesto do mesmo checkout. Clientes que validam apenas
replace/create-only recusam o novo valor; clientes muito antigos podem ignorar a
política, pelo que não devem aplicar o manifesto novo. Não usar gestores antigos
com estas fontes nem fazer downgrade durante uma transação pendente.

Journals, locks, schema=3 e backups completos mantêm os caminhos e formatos.
O gestor atual recupera journals legados pelos destinos gravados, sem depender da
nova localização da fonte. Rollback repõe o ficheiro inteiro e recusa edições
posteriores; force pode eliminar estado legítimo/privado criado pela aplicação.
Rever o plano e parar o escritor da aplicação apenas se uma futura aplicação
seletiva o exigir e estiver autorizada. Mover fontes no Git não migra ficheiros
ativos, não executa clientes e não autoriza aplicar a configuração à estação.

## Consumo nativo Atuin em isolamento — 23-10-2026

O teste opcional em test_toml_fragment.py aplica o fragmento real num HOME
sintético com headers e sync.records não selecionados. Atuin nativo init zsh
corre em Bubblewrap sem HOME, sockets, rede ou histórico da estação: aceita o
resultado e não o reescreve/exporta o sentinel. Um tipo inválido em enter_accept
no mesmo path tem de falhar; evita confundir defaults/configuração ignorada com
consumo válido. O gestor confirma segunda aplicação sem transação e rollback
para o conteúdo/modo anteriores. O código gerado não é executado.

A prova local usou o executável regular root-owned /usr/bin/atuin, com RPM
18.12.1-4.fc44. Não autentica o artefacto RPM, testa teclas/TUI, executa comandos,
sincroniza dados ou valida OpenLogi. Ambientes sem os executáveis públicos
Atuin/Bubblewrap assinalam skip explícito; esse skip não é evidência nativa.

A [documentação main atual](https://docs.atuin.sh/main/configuration/config/)
descreve layout/configuração mais recentes e compatibilidade de localizações
antigas. A configuração XDG foi consumida pela versão instalada no ensaio;
não se adotam novos defaults, migram dados ou mudam âmbitos de permissões por
esse texto. Qualquer upgrade/migração exige rever a versão e os consumidores.
