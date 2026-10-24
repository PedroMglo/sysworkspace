# Ollama global

Ollama fornece o runtime local de inferência. O executável e bibliotecas globais
pertencem ao anfitrião; modelos, dados e lifecycle dos workloads pertencem aos
projetos. A [integração AI Local](../containers/AI-LOCAL.md) tem autoridade externa
para o bridge e o drop-in 90-ai-local.conf. O gestor system do sysworkspace conserva
o override.conf de afinação já declarado no grupo ollama e prepara o fragmento
base no grupo opt-in ollama-service. A unidade base foi
[adotada seletivamente](../../docs/reviews/2026-10-24-native-adoption.md) por
autorização específica em 24-10, com daemon-reload e sem restart do servidor.

O [pedido histórico de reinício pela Stack](../containers/AI-LOCAL.md#pedido-de-reinício-do-ollama-global--24-10-2026)
está ligado ao serviço no catálogo, com fonte/revisão/hash públicos e condição
de execução. AI Local/Symbiont estão ignorados por decisão atual; esses projetos
não são consultados, adotados, apagados ou desativados. A referência não declara
enablement ou comprova reinício/autorizações na estação.

## Arranque automático escolhido para reconstrução

Em 24-10-2026, o utilizador escolheu que o servidor global fique disponível para
pedidos depois do boot. manifests/system.json declara essa intenção no grupo
opt-in ollama-startup. O gestor system é o único responsável pelo enablement;
o fragmento base continua em ollama-service e a afinação em ollama. Defaults,
os ficheiros e ações dos treze grupos anteriores mantêm-se.

O grupo exige ollama.service já disponível e só solicita enable persistente.
Não instala runtime, conta, modelos ou bibliotecas, não faz start/restart e não
pré-carrega modelos. Enable prepara o próximo boot; não inicia um serviço inativo
nesse momento. A instalação nova requer primeiro o procedimento revisto do runtime/
conta e o fragmento base apropriado. O simples requisito de unidade não valida
esses pré-requisitos nem os drop-ins externos. Não aplicar todos os grupos em lote.

```sh
sysworkspace inspect service:system:ollama.service --json
sysworkspace plan --layer system --system-group ollama-startup --json
python3 scripts/system.py plan --group ollama-startup
python3 scripts/system.py apply --group ollama-startup --dry-run
sysworkspace test --environment vm --scenario ollama-startup --json
```

JSON da CLI é preview de comandos; dry-run mostra o payload sem preflight root
ou efeitos futuros. A aplicação real usa o preflight, lock/journal, estado anterior
e rollback/recover existentes. Reverter enablement desativa o arranque persistente,
mas não para um consumidor já iniciado: é necessário rever clientes/modelos e
autorizar essa paragem separadamente. Não parar workloads como parte de diagnóstico.

Servidor ativo não equivale a modelo carregado. A [FAQ upstream](https://docs.ollama.com/faq#how-do-i-keep-a-model-loaded-in-memory-or-make-it-unload-immediately)
descreve carregamento por pedido e retenção keep_alive; a fonte de afinação tem
OLLAMA_KEEP_ALIVE=5m, que os pedidos podem sobrepor. Outros clientes podem enviar
pedidos, e o servidor sem modelos continua a ser um processo. A leitura nativa de
24-10 às 14:50 UTC encontrou enabled/active/running; não consultou API/modelos,
ambientes ou dados. Não se atribui esse estado a esta intervenção.

O cenário novo usa o payload real de enablement e um consumidor sleep próprio da
VM, sem instalar/executar Ollama. Verifica persistência entre boots, ausência de
start imediato, idempotência, rollback e recover de enable interrompido. Essa prova
é separada do cenário de bundle/API abaixo: não prova modelos, cliente real, GPU
ou a política efetiva da estação. Nenhum grupo foi aplicado ao anfitrião.

## Origem observada e candidato reproduzível

Em 22-10-2026, /usr/local/bin/ollama era regular, root:root/0755 e sem proprietário
RPM confirmado. A leitura ELF estática não revelou versão inequívoca. A execução
de --version em Bubblewrap, sem rede, HOME, sockets, modelos ou dispositivos GPU
da estação, declarou a versão cliente registada na receita. Não se contactou a
API do anfitrião nem se confirmou a versão do daemon ativo. A revisão posterior
comparou apenas os nomes públicos do bundle: os 19 regulares e nove symlinks
coincidiram em hash/destino, modos dos regulares e ownership root:root. Listagens
nofollow dos quatro diretórios de bibliotecas declarados/implícitos não encontraram
nomes adicionais. Não se enumerou /usr/local, HOME, modelos ou projetos.

A [receita](recipes/ollama-release.json) fixa URL, tamanho e SHA-256 do arquivo
upstream e do seu executável regular. O arquivo descarregado coincidiu com o
digest publicado na API GitHub; o membro selecionado coincidiu com os bytes do
binário nativo. Isto permite obter e conferir esse candidato, mas não identifica
o instalador histórico ou o declara desejado. O ensaio posterior reconstrói e
confere o bundle completo no Fedora descartável; não valida funcionalmente GPU,
daemon ou inferência.
Não se copia o binário para o Git. A cache DNF tinha um candidato Fedora de versão
diferente, o que não justifica substituir esta instalação durante a auditoria.

```sh
sysworkspace inspect ollama --json
sysworkspace paths ollama --json
sysworkspace dependencies ollama --json
sysworkspace binary ollama --json
sysworkspace prepare ollama --artifact /caminho/arquivo.tar.zst --json
sysworkspace prepare ollama --artifact /caminho/arquivo.tar.zst
python3 scripts/system.py plan --group ollama
python3 scripts/system.py plan --group ollama-service
python3 scripts/system.py apply --group ollama-service --dry-run
```

inspect/paths/dependencies são consultas do catálogo. binary lê proveniência nos
prefixos globais fixos e não executa o alvo. prepare --json só mostra o comando,
sem abrir o arquivo. Sem --json, prepare copia o ficheiro explicitamente indicado
para um temporário privado, valida tamanho/hash e usa GNU tar/zstd em Bubblewrap
sem rede, HOME/sockets/GPU da estação e sem /usr/share. Não descarrega nada.

O parser tem limites de tempo, CPU, memória e saída. Primeiro exige um único
membro regular com nome/tamanho exatos; depois lê apenas esse membro para stdout
e verifica o hash. Não extrai ficheiros no filesystem nem executa o membro.
Symlinks de entrada, pais symlink, tamanho/hash incorretos, membro ausente,
duplicado ou não regular falham. Requer Bubblewrap, tar, zstd, timeout e prlimit
já disponíveis e confiáveis; não contorna uma sandbox indisponível. --write e
outro target-home são recusados. --rpm continua como alias compatível de --artifact.

## Alterar, validar e recuperar

Afinação declarada: editar a fonte mostrada por paths e rever plan/drift e o
impacto nos clientes antes de autorizar a aplicação. O gestor system pode
reiniciar o serviço e conserva backups/rollback. Ver [recuperação](../../docs/RECOVERY.md).

Runtime manual: rever a receita e conferir o novo candidato. Antes de qualquer
instalação, faltam plano para o bundle completo, dependências/arquitetura/GPU,
ownership/modos/SELinux, conta, listeners, clientes e recuperação
das bibliotecas/versão anteriores. Preservar artefactos e backups privados revistos.
Esta receita não fornece instalador nem rollback automático do runtime no anfitrião.
O procedimento de gerações tem agora um ensaio UID1000 delimitado abaixo. O instalador upstream
pode criar utilizadores, instalar drivers e ativar/reiniciar serviços: não o usar
como diagnóstico ou simulação. A assinatura e a segurança da release não são
provadas por um checksum publicado pelo mesmo fornecedor.

Serviço base: editar a fonte mostrada por paths. O grupo ollama-service usa apenas
o gestor system, capture=false e PATH público fixo; não importar o PATH privado
herdado do instalador. A [decisão](../../docs/adr/0020-ollama-base-service.md) explica
a alteração e a escolha do gestor. Plan/preflight validam o mesmo candidato com
systemd-analyze verify em Bubblewrap; dependem do executável visível em /usr,
sem consultar o daemon. Falhas bloqueiam antes de destinos/backups. O parser não
prova conta, bibliotecas, GPU ou configuração efetiva dos drop-ins externos.

Na adoção autorizada, selecionar só ollama-service após rever conta/runtime e
necessidades fora do PATH público. Há daemon-reload se o ficheiro mudar, mas não
enable/start/restart. O grupo ollama de afinação continua separado e pode reiniciar
o serviço. O backup privado e rollback/recover do gestor repõem bytes/modo/dono
do fragmento, preservando edições posteriores; não recuperam bibliotecas, contas,
modelos ou estado já carregado. Na adoção final, só PATH diferia; os bytes passaram
a corresponder e MainPID=1411 permaneceu active/running. O processo atual conserva
o seu ambiente anterior até novo arranque; isso não prova inferência/GPU.

Os testes usam arquivos sintéticos e verificam limites, rejeições, delegação e
ausência de adoção. O ensaio nativo de cinco arquivos aceitou o membro regular e recusou duplicado,
symlink, hardlink e ausência. O comando completo conferiu o candidato oficial e
preservou o hash nativo. A conferência do artefacto oficial não prova funcionamento
da inferência, API, daemon, GPU, reconstrução integral ou recuperação de modelos.

Fontes primárias: [release selecionada](https://github.com/ollama/ollama/releases/tag/v0.24.0),
[instalação Linux](https://docs.ollama.com/linux),
[instalador upstream](https://github.com/ollama/ollama/blob/main/scripts/install.sh).
As referências exatas de bytes e versão são autoritativas na receita.

## Ensaio do bundle completo e recuperação manual

`sysworkspace test --environment container --scenario ollama-bundle --candidate FILE`
pré-visualiza o comando. --execute usa a imagem Fedora descartável existente e o
arquivo público fixado; não instala no anfitrião nem executa install.sh.
[Contrato completo do ensaio](../../automation/testing/README.md#bundle-ollama-num-fedora-descartável).

O teste reconstrói um prefixo temporário com o executável e bibliotecas do arquivo,
verifica os bytes/links, executa o cliente --version e ensaia duas fronteiras
de recuperação por cp/mv nativos. A geração anterior fica separada até à conclusão
e tem de regressar com os mesmos hashes/inode. A extensão de API inicia depois
o daemon dessa geração duas vezes, com HOME/modelos novos, cloud desativada e
apenas loopback no namespace sem rede do contentor. Exige a versão fixada, listas
de modelos instalados/carregados vazias e listener fechado após terminar cada filho.
Não usa systemd, modelos/dados reais ou integrações dos projetos; não consulta
a API da estação. Output do daemon e estado gerado ficam privados e são removidos
com o contentor. O relatório é local/fedora-ollama-bundle-report.json.

O contrato das três consultas GET e das variáveis do fixture foi revisto nas
fontes upstream da release: [rotas v0.24.0](https://github.com/ollama/ollama/blob/v0.24.0/server/routes.go)
e [ambiente v0.24.0](https://github.com/ollama/ollama/blob/v0.24.0/envconfig/config.go).
A prova vazia não valida inferência, GPU, serviço privilegiado, conta de produção,
SELinux dos destinos finais ou recuperação dos modelos.

Para uma futura instalação manual nativa, ainda é necessário rever e autorizar o
plano: parar clientes/serviço de forma controlada; guardar o executável e biblioteca
anteriores com atributos/permissões num backup privado; preparar e validar o bundle
completo num filesystem adequado; instalar os paths revistos; repor ownership e
SELinux; validar conta/GPU/serviço e só então ativar. Uma falha exige restaurar o
par binário/bibliotecas coerente antes de reativar. Não substituir apenas o binário
nem misturar bibliotecas de releases diferentes. O ensaio UID1000 não prova estes
efeitos privilegiados ou durabilidade entre cortes e não autoriza aplicar à estação.

A árvore d21b375fdf4c6edde0a49bfdef4d6c4843b7e887 passou o bundle oficial: 19
regulares, nove symlinks e 3766030056 bytes expandidos, cliente no Fedora e duas
fronteiras de recuperação com hashes/inode originais. Os 28 nomes correspondentes
nativos coincidiram, sem leitura de modelos ou API do host. A prova não inclui
instalação privilegiada, durabilidade, upgrade entre releases, conta/SELinux ou GPU.
[Resultados e correções do ensaio](../../docs/VALIDATION.md#bundle-completo-ollama--22-10-2026).

A extensão da árvore 0980bd589f25db6bfd19f9709daace0187d0a5e0 passou depois com
o mesmo bundle oficial: API v0.24.0, tags/ps vazios em dois arranques, recolha dos
filhos, listener fechado e inventário do bundle preservado. O contentor foi
removido pelo ID exato. O resultado não passa a ser prova de systemd, conta
ollama, instalação privilegiada, inferência/GPU ou workloads. [Prova delimitada](../../docs/VALIDATION.md#daemon-ollama-sem-modelos-no-contentor--23-10-2026).

## Reconstrução privilegiada em VM

O cenário opt-in ollama-service cobre a conta sintética,
paths finais e gestor system: [contrato e comandos](../../automation/testing/VM.md#serviço-ollama-com-bundle-público-e-conta-descartável).
Usa a mesma receita de bundle e a fonte de unidade existente. A conta/UID/HOME
são sintéticos; o daemon só é iniciado por um override runtime do teste, com rede
privada e dispositivos isolados. O run 62fab5264c3340a09cb7379c798e9cb8 passou
a árvore 6a5646d26296d5aa17c1ecea314fe1b3fdf92edd em três boots/dois reboots,
com Enforcing obrigatório nas fases de gestão. Conferiu bundle root:root/labels,
parser nativo, idempotência pelo coordenador e API v0.24.0/tags/ps vazios antes e
depois do reboot. Passaram rollback e recover após publicação interrompida, com
reposição das tabelas ativas de contas/inventário RPM e remoção do runtime sintético.
A imagem original ficou intacta e as credenciais locais de controlo foram removidas.

São destinos Linux reais dentro do guest, com preparação junto de cada destino
para respeitar filesystems/subvolumes distintos. A prova não cria um instalador
de produção, fixa o UID da estação ou adota a conta existente. Gestão do runtime
manual, upgrade entre releases, durabilidade do bundle após power loss, GPU,
modelos/dados, identidade e drop-ins reais continuam sujeitos a revisão própria.
Não aplica o grupo à estação nem altera a fronteira dos projetos/modelos.
[Resultados, falhas iniciais e limites](../../docs/VALIDATION.md#serviço-ollama-privilegiado-em-vm--23-10-2026).

A extensão passou também o grupo ollama no run 134bc74a967b49428ea927026f13f865,
árvore f498f98f82ad95e91aa2fce3d53998044267253e, em quatro boots/três reboots.
Manteve o consumidor privado ativo durante apply/rollback/recover, verificando
o try-restart real, outra InvocationID, as quatro preferências declaradas em
systemd e API vazia. Um controlo separado conservou a unidade inativa durante
apply/rollback. Duas publicações interrompidas foram recuperadas após reboot,
primeiro a unidade base e depois o drop-in, sem perder o bloqueio de novos apply.
Baseline de contas/RPM reposta, imagem intacta e credenciais de controlo removidas.
Não prova efeitos da afinação em inferência/GPU ou configurações dos projetos.
[Validação da extensão](../../docs/VALIDATION.md#afinação-ollama-e-restart-nativo--23-10-2026).
