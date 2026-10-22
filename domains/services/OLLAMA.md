# Ollama global

Ollama fornece o runtime local de inferência. O executável e bibliotecas globais
pertencem ao anfitrião; modelos, dados e lifecycle dos workloads pertencem aos
projetos. A [integração AI Local](../containers/AI-LOCAL.md) tem autoridade externa
para o bridge e o drop-in 90-ai-local.conf. O gestor system do sysworkspace conserva
o override.conf de afinação já declarado no grupo ollama e prepara o fragmento
base no grupo opt-in ollama-service. Este último ainda não foi aplicado à estação.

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
modelos ou estado já carregado. O plano nativo atual mostra UPDATE e não foi aplicado.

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
verifica os bytes/links, executa apenas o cliente --version e ensaia duas fronteiras
de recuperação por cp/mv nativos. A geração anterior fica separada até à conclusão
e tem de regressar com os mesmos hashes/inode. Não há serviço, modelos, dados ou
integrações dos projetos no fixture. O relatório é local/fedora-ollama-bundle-report.json.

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
