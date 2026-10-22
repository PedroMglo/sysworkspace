# ADR 0015 — Compatibilidade Dux e migração dos namespaces

Estado: fontes, mapeamentos e compatibilidade preparados e ensaiados em isolamento.
Data: 21-10-2026. Não aplicada à sessão ativa.

## Evidência e problema

O upstream identifica DMS 2.0 como Dux Shell na sua
[documentação de instalação](https://duxlabs.dev/docs/dms/installation).
Os RPMs locais dms/dms-cli são 2.0.0-1.fc44, com URL duxlabs-dev/dux-shell,
SourceRPM dms-2.0.0-1.fc44.src.rpm e origem DNF avengemedia:dms. O repositório
de instalação não mudou nos metadados selecionados. Isto não prova o commit
usado pelo builder, identidade do instalador ou integridade dos bytes.

O Common/Paths.qml público instalado usa o sufixo dms nos diretórios XDG de
configuração, estado, cache e dados. O seu SHA-256 é
a2acee3a31ccc38ddc771660946c318f89b029eeaf0f9ef81ba6866ddd4ca489.
Na estação, os nomes antigos de configuração, estado e cache são symlinks dms;
foram observados com lstat/readlink, sem seguir ou enumerar os diretórios.
Oito nomes selecionados foram inspecionados; não houve captura de conteúdos.
Os caminhos carregados de dms.service incluem drop-ins HOME e controlos runtime;
isso não prova que processo/cópia QML está a executar.

Na revisão inicial havia 23 destinos de configuração e um de estado declarados
sob DankMaterialShell, com versões capturadas 1.6.3. Após rever o migrador público,
consumidores e disponibilidade dos pacotes, escolhe-se o contrato Dux 2.0.0-1.fc44.
Só dms/dms-cli foram atualizados nas versões/origens declaradas; não se capturaram
as restantes atualizações da estação. A baseline observada datada mantém-se.
O gestor recusa os pais symlink, inclusive links internos à conta: a migração
da aplicação não transfere automaticamente a gestão dos seus novos diretórios.

## Decisão

1. Conservar o percurso legado do helper para os ficheiros antigos suportados.
   A estrutura nova é reconhecida por dois consumidores e marcadores literais
   revistos: SectionEntry.qml e Widgets/IslandHomeCard.qml. Ambos têm de corresponder,
   sem o host legado presente. Estruturas desconhecidas/mistas continuam recusadas.
2. No percurso novo, não aplicar patches nem criar cache; delegar no dms empacotado
   sem override --config. --check valida apenas as fontes públicas e não inicia DMS.
   Os marcadores demonstram compatibilidade lexical, não funcionamento completo da UI.
3. Usar .config/dms e .local/state/dms nos 24 mapeamentos e mover as fontes físicas
   correspondentes nos domínios desktop/development. O plugin Projetos mantém o
   domínio responsável. Não criar uma exceção para seguir o alias legado.
   Cache/dados/restante estado continuam geridos pela aplicação.
4. Preservar os targets literais dos journals antigos e os locks existentes.
   Não reescrever históricos para aparentarem operar nos novos destinos.

## Preferências e metadados de criação

O SettingsStore.migrateToVersion nativo converteu as preferências já revistas no
Git de schema 18 para 42, num Qt isolado sem sessão/rede/HOME reais. Dock, raio,
widgets de lock e barConfigs seguem essa transformação, sem tradução manual.
Campos obsoletos omitidos pelo serializador, incluindo as duas cores Qt antigas,
deixam a seleção. Os valores de origem lockPamPath/lockPamExternallyManaged mantêm-se;
a transformação não altera políticas nativas. API/renderização completa dos plugins
continuam fora da prova estática.

`json_keys` gere as preferências. `json_initial_keys` identifica valores da fonte
usados na criação de um ficheiro ausente: settings configVersion=42, session=7 e
monitors version=1. Esses campos ficam fora da seleção gerida. Uma versão existente
é preservada e a captura conserva a constante revista na fonte, sem importar o
valor observado. Listas sobrepostas/formato inválido e fonte sem o metadado bloqueiam.
Isto não comprova compatibilidade com schemas futuros após um upgrade.
Atualizar gestor e manifestos em conjunto: a captura antiga não preserva
json_initial_keys. Não usar escritores antigos nem fazer downgrade durante uma
operação pendente. Os formatos de backup e caminhos legados não foram reescritos.

clsettings gere só os seis campos de preferências declarados; não gere histórico
ou clipboard. monitors conserva configurations como preferência explícita vazia,
mantendo a autoridade Lua dos ecrãs. .firstlaunch passa para seeds/dms/, com
create-only/capture=false: o serviço público cria-o por touch, sem usar o conteúdo
como preferência. Fontes/destinos e alterações funcionais são fixados em
tests/fixtures/reviewed-home-target-migrations.json; a baseline original não mudou.

O probe existente de stores foi atualizado para imports nativos relativos intactos,
versions explícitas e toJson com seleção. Reutiliza o sandbox Bubblewrap extraído
para workstation_core/sandbox.py. Só executa bibliotecas públicas instaladas;
recusa root e checkouts arbitrários, sem fallback para execução desprotegida.
Inputs são sintéticos ou fontes revistas do Git; nenhum plugin/captured script é
executado. --live é um modo distinto e não foi usado nesta migração.

## Aplicação controlada e compatibilidade

1. A preparação move fontes, mapeamentos, IDs de recursos, consumidores, consultas,
   captura e harnesses em conjunto. Atalhos, cores Hyprland/Spatial e o tema Neovim
   usam os caminhos canónicos; a cache do helper legado permanece só nesse percurso.
2. A CLI conserva os comandos; queries/--home-target que usem o caminho antigo
   precisam do novo target. Não se redirecionam targets antigos silenciosamente.
   `inspect dms`/`inspect dux` reúne os novos IDs e `paths` localiza as fontes.
3. Os testes em HOME temporário verificam restauro canónico, idempotência, captura
   sem estado privado e rollback preservando aliases e ficheiros locais. Um journal
   com target antigo continua literal sob o manifesto novo; nem force atravessa
   um alias posterior. Não há segunda cópia desejada do namespace antigo.
4. Antes de instalar fontes na estação, rever plano/backup só dos destinos declarados,
   compatibilidade dos plugins e efeitos da sessão. A aplicação nativa e qualquer
   mudança à sessão exigem âmbito autorizado; não migrar diretórios privados,
   caches, identidades ou dados por cópia recursiva.

O contrato padrão está preparado no Git; não se aplicou à sessão. Os aliases
nativos permanecem, sem migração de diretórios privados. Não usar force, remover
links ou enfraquecer safe_path para operar por nomes legados. Journals/locks de
hyprland-setup e fedora-hyprland mantêm as localizações e formatos suportados.

## Reinstalação dos pacotes

A consulta DNF cacheonly ainda tinha apenas versões antigas; isso não provou
ausência da release. A leitura HTTPS separada do repositório declarado encontrou
os dois RPMs 2.0.0-1.fc44. Foram descarregados temporariamente, verificados pelos
SHA-256 do primary validado e por rpmkeys contra a base pública já instalada:
assinaturas/digests OK para ambos. Não se extraiu/instalou RPM, executou scriptlet,
importou chave ou atualizou o cache DNF. Os artefactos temporários foram removidos.
O manifesto conserva uma fonte de versão por pacote; packages --locked usa esses
EVRAs. A disponibilidade futura/arquivo de todos os pacotes continua uma limitação
separada; esta verificação não prova o commit do build ou reinstalação completa.

## Recuperação e limites

Os históricos existentes continuam a referir os caminhos originais. Um alias criado
posteriormente pela aplicação pode impedir uma operação antiga; os caminhos novos
não são substitutos automáticos desses backups. Rever a topologia e os ficheiros
selecionados antes de uma recuperação manual/offline, sem capturar o restante
estado e sem reativar escritores antigos durante uma operação pendente.

O helper --check passou com os ficheiros públicos instalados. O probe puro testa
453 settings/107 campos session sintéticos e as seleções de 35 settings/nove session,
sem falhas. As diretivas de import dos nove plugins têm diretórios públicos presentes;
isso não prova os seus métodos, providers externos, ações ou renderização.
Não houve launch, IPC ou reload da sessão ativa, nem apply. A prova Qt anterior do bug legado
conserva o seu âmbito; não demonstra uma sessão Dux 2 completa.

A comparação nativa posterior reutiliza drift e lê só os ficheiros declarados,
sem capturar conteúdos. Após rever a gramática de geometria Dux, há 29 conformes,
nove diferenças, zero desconhecidos e um excluído. O layout atual é reconhecido
como dados tipados e preservado. A consulta isola erros HOME por target; sintaxe
arbitrária continua recusada também em plan/apply. O plano dos 35 targets conclui,
com nove alterações propostas e sem as executar.
Nas diferenças JSON, só os nomes das chaves selecionadas foram registados;
lockPamPath/lockPamExternallyManaged não diferem. As outras diferenças exigem
revisão de intenção antes de instalar fontes ou capturar preferências locais.

Relatório privado 0600: local/dms-dux-migration-review.json, com metadados RPM,
hashes públicos, os 24 targets derivados do manifesto e os oito lstat selecionados.
Não contém preferências nativas, credenciais, backups ou conteúdos de projetos.
Resultados desta preparação: local/dux-canonical-source-review.json,
local/dux-canonical-preferences-probe.json e local/dux-rpm-verification.json.
