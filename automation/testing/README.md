# Ensaio Fedora descartável

A CLI central pré-visualiza com `sysworkspace test --json`; `--execute` inicia
este ensaio em contentor. Para aplicação privilegiada real, reboots e recuperação
num guest isolado, ver [VM Fedora descartável](VM.md) e usar
`sysworkspace test --environment vm`. Os dois ambientes são complementares.

Este ensaio pertence ao projeto sysworkspace; não instala dependências globais nem
usa workloads existentes. O default só mostra um plano:

```sh
python3 automation/testing/fedora_rebuild.py --build
# Rever/stage as alterações e executar o scanner do índice antes do ensaio:
.venv/security/bin/python scripts/security_gate.py commit
python3 automation/testing/fedora_rebuild.py --run --build
```

`commit` acima é o nome do validador: não cria um commit nem pede assinatura.
A imagem base oficial é fixada por digest em environment.json. Python/PyYAML/TOML Kit/Lua/Zsh/Git
são instalados apenas na imagem de teste. OpenSSL gera certificados sintéticos
para os testes de observação e rsync exercita a recuperação de perfis sintéticos.
`--pull=never` requer a base já disponível;
não usa credenciais de registry nem exporta proxies do anfitrião para o build.
O runtime também desativa a passagem automática de variáveis de proxy pelo Podman.
Os pacotes de teste são resolvidos pelos repositórios Fedora na construção; isso
não congela todas as suas versões nem prova a disponibilidade futura dos RPM.

Só se exportam ficheiros regulares do índice Git, sem alterações não revistas,
submodules/symlinks ou estado local. HEAD e tree do índice ficam no relatório,
permitindo testar alterações preparadas enquanto a assinatura está pendente.

O contentor recebe uma cópia desses ficheiros: sem bind mounts, HOME real, sockets,
dispositivos, credenciais ou dados de workloads. Executa como UID 1000, filesystem
read-only, sem rede, capabilities ou novos privilégios, com limites de CPU/RAM/PIDs.
Apenas /tmp é gravável. O build pode usar a rede para pacotes da imagem.

Verifica Fedora/version, checkout em /workspace, restauro HOME portable,
idempotência, launcher global, rollback, construção de payloads privilegiados sem
aplicação, check estrutural e suite. Não inicia sessão gráfica nem serviços e não
valida boot, drivers, PAM efetivo ou reinstalação integral numa VM. Esses requisitos
continuam no [contrato integral](../../docs/DELIVERY.md).

O contentor criado pelo ensaio é removido pelo seu ID exato. O relatório/log fica
em local/fedora-rebuild-report.json, modo 0600, fora do Git. A imagem de teste é
cache do projeto; para a remover, usar apenas o tag localhost/sysworkspace-rebuild
de environment.json. Nunca executar prune global.

## Bundle Ollama num Fedora descartável

```sh
sysworkspace test --environment container --scenario ollama-bundle --candidate /caminho/ollama.tar.zst --json
sysworkspace test --environment container --scenario ollama-bundle --candidate /caminho/ollama.tar.zst --execute
```

O preview não abre o arquivo nem cria contentores. A execução exige o candidato
explicitamente indicado, com tamanho/hash da receita do domínio services. O host
faz snapshot privado verificado e copia-o separadamente do índice para o contentor;
o guest verifica os bytes outra vez antes de usar GNU tar. Não há download.

Este cenário conserva imagem Fedora, UID 1000, ausência de rede/capabilities/novos
privilégios, limites CPU/RAM/PIDs e nenhum mount da estação. Usa o overlay privado
gravável do contentor, em vez de root read-only e /tmp tmpfs: o bundle excede essa
RAM. As escritas do teste ficam num prefixo temporário em /tmp; os paths /usr/local
do anfitrião nunca são destinos. O ensaio exige espaço livre para três vezes o
payload expandido e remove o contentor pelo ID exato no fim. Não usar prune global.

A listagem tar deve caber em 256 KiB/512 membros e 5 GiB expandidos, com bin/ollama
e apenas bibliotecas lib/ollama. Recusa escapes, duplicações, pais symlink, links
externos/hardlinks, tipos ou bits de privilégio não revistos. Symlinks têm de formar
cadeias acíclicas de irmãos declarados, terminadas num regular. Só então extrai para um diretório vazio, sem
preservar ownership privilegiado. O inventário do fixture recusa extras e compara
hash/tamanho/modo de todos os regulares e destinos dos links, sem seguir symlinks.

O cliente público verificado executa --version no Fedora isolado, com HOME vazio
e endpoint loopback privado sem daemon. Não monta modelos, GPUs ou sockets do host.
cp/mv nativos preparam uma geração idêntica e exercitam recuperação manual em duas
fronteiras: depois de guardar a anterior e depois de publicar a candidata. Os hashes
e o inode da geração original devem regressar. Isto não é um novo instalador,
journal ou rollback automático para o anfitrião; não há prova de power loss,
upgrade entre releases distintas ou ownership root/SELinux.

Depois da recuperação da geração, o mesmo cenário exige agora o daemon nativo
desse prefixo. Antes de criar estado ou sockets, recusa o host e interfaces além
de lo. HOME e OLLAMA_MODELS são diretórios novos e privados do fixture; o ambiente
não herda proxies/credenciais e desativa cloud e prune. Duas inicializações devem
responder GET /api/version com a versão fixada e GET /api/tags e /api/ps com listas
vazias. Só consulta IPv4 loopback desse namespace: sem proxies, redirects,
endpoints de escrita/inferência ou respostas acima de 64 KiB. Termina/recolhe o
filho mesmo após falha e exige recusa da ligação depois de parar; o inventário do
bundle tem de permanecer igual. Não exporta output do daemon ou o HOME gerado.
O controlador rejeita relatórios antigos/parciais sem estes controlos.

Isso testa a API vazia em UID1000, sem systemd, conta ollama, instalação root,
SELinux dos destinos de produção, inferência, GPU ou modelos reais. O contentor
continua sem rede externa e é removido; não se contacta a API da estação.

O relatório separado local/fedora-ollama-bundle-report.json inclui árvore do índice,
imagem, artefacto, inventário e resultados, em modo 0600. Não confundir este cenário
com a suite Fedora default, que mantém filesystem read-only. [Fonte e limites](../../domains/services/OLLAMA.md).

## Outputs DMS com gerador nativo isolado

`sysworkspace test --environment dms-outputs` pré-visualiza o ensaio;
`--execute` usa Bubblewrap já instalado, com /usr read-only, rede/PIDs separados
e ambiente limpo. HOME, /etc e sockets da estação não são montados. O único bind
gravável é um diretório de teste temporário, removido no fim. O comando não aceita
as opções de build/VM nem instala programas em falta.

O ensaio cria nove seeds declarados de cores/cursor/temas Kitty-WezTerm-Neovim-GTK e o import GTK4, chama o generator público
DMS/Matugen com hexadecimal sintético e templates de utilizador desligados, verifica
geração de oito outputs em dark/light, reaplicação idempotente, proteção de rollback e force revisto
exclusivamente no fixture. Outros outputs do generator ficam no mesmo HOME temporário.
Canários privados depois da criação inicial confirmam a escrita de cada output,
incluindo o bridge lualine constante, que pode legitimamente coincidir com o seed.
Os providers GTK3/GTK4 reais carregam o seed e os resultados; GTK4 tem de recusar
um import cuja paleta foi retirada no fixture. Requer Python/PyGObject e typelibs
GTK já instalados; não inicia display ou monta a sessão do anfitrião. Erros e
warnings são distinguidos, sem prometer parsing diferido ou rendering completo.
O relatório local/dms-output-sandbox-report.json guarda hashes/log, 0600. A suite
comum simula o programa externo; a execução --execute fornece a prova com o programa
real. Kitty é apenas um stub exit-only no PATH privado, para tornar o template
descobrível; não há instalação/validação de cliente real. Não valida geração real
do cursor, execução de Neovim/base46/lualine, renderização/reload de terminais ou arranque gráfico.
[Contrato e inputs](../../domains/desktop/GENERATED.md).

`--scenario bindings` seleciona o percurso dos atalhos Lua persistentes: escreve
um override pela CLI DMS, verifica o include, captura apenas binds-user.lua numa
cópia temporária das fontes declaradas, reconstrói outro HOME e confirma
idempotência/rollback. A cópia contém só o gestor e fontes/variantes Hyprland
declaradas. Usa Python isolado e não interpreta/executa as ações dos atalhos.
O repositório temporário do gestor fica fora dos diretórios montados com escrita
na aplicação; o editor não recebe acesso aos programas que serão executados depois.
O relatório separado é local/dms-bindings-sandbox-report.json, 0600.
Este cenário não requer Matugen. O default colors mantém o ensaio anterior.

`--scenario rules` usa o editor/listagem nativos para regras de janelas. Captura
apenas blocos persistentes, reconstrói outro HOME, preserva o bloco automático na
reaplicação e ao reconciliar uma edição do utilizador. Verifica também a proteção
de rollback perante um output acrescentado depois e force apenas no fixture.
O relatório separado é local/dms-rules-sandbox-report.json, 0600. Nenhuma regra é
executada numa sessão gráfica; continuam sem prova os efeitos em janelas reais.

`--scenario layout` executa cinco funções centrais e auxiliares selecionados do HyprlandService.qml instalado num
processo Quickshell/Qt offscreen isolado. Os comandos de escrita/reload são
interceptados; só o output é escrito no fixture. Para as quatro combinações xray,
prova captura dos inputs, reconstrução e regeneração com outra geometria e
outros alvos de frame/island, idempotência e proteção de rollback. Não inicia o
serviço DMS nem uma sessão gráfica. O gestor/cópias do repositório ficam fora do
mount gravável pelo Qt. Relatório local/dms-layout-sandbox-report.json, 0600.
BlurStrength.js é a biblioteca nativa; Theme/capabilities são inputs sintéticos.
Onze conjuntos adicionais exercitam blur, tiling, efeitos e groupbar, sem consultar
opções da sessão. Um controlo negativo recusa geometria antiga como prova desses ramos.
Não se testam todas as
opções de compositor. Exceções Qt/JS são apresentadas com falha, sem simular sucesso.
## Preferências Dux sem sessão

`sysworkspace test --environment dms-preferences` pré-visualiza; --execute usa o
probe existente de stores com JavaScript público instalado, dados sintéticos e
preferências revistas no Git. O Bubblewrap partilhado isola HOME/rede/runtime;
o relatório é local/dms-preferences-report.json, 0600. Requer bwrap e Quickshell
já instalados, recusa root e não executa plugins, ações, scripts capturados ou --live.
Schemas e importações são verificados, sem provar uma sessão gráfica completa.

## Candidatos Docker e composição NVIDIA

O [ensaio por Bubblewrap](../../domains/containers/DOCKER-CONFIG.md) usa as
ferramentas nativas opcionais Docker/NVIDIA já instaladas, sem APIs ou workloads.
A CLI test --environment docker-config tem preview, --execute e --candidate
explícito opcional. Valida opções/tipos/conflitos, preservação de settings/runtimes
e idempotência de nvidia-ctk, mantendo o input e o host intactos. Não instala
ferramentas nem transforma o resultado em configuração desejada. Falta de tools
ou namespaces falha; não há execução alternativa fora da sandbox.

O [cenário VM package-repositories](VM.md#cenário-package-repositories) acrescenta
o bootstrap real dos repos/chaves declarados, contextos SELinux e recuperação
version=3 após reboot, com uma publicação independente idêntica. Continua separado
do contentor e não executa DNF nem altera repositórios da estação.

O [cenário VM firewall-zones](VM.md#cenário-firewall-zones) usa os dois XML
declarados, firewalld/nftables reais e tráfego sintético IPv4/IPv6, com rollback
e recuperação após reboot. Os pré-requisitos têm bundle fixado próprio; não
alarga os pacotes do runtime comum ou instala ferramentas no anfitrião.

vm_guest_packages.py reúne a verificação e recuperação de bundles das fixtures
authentication e firewall-zones. DNF continua a instalar/remover no guest, com
repositórios desativados, assinatura/identidade/hash verificados e proteção de
todos os pacotes preexistentes. Os adaptadores têm nomes, arquitetura, origem,
cache e staging fixos. Não há instalador genérico de anfitrião ou CLI desse helper.
vm_auth_packages.py conserva as suas interfaces Python/CLI, schema de checkpoint,
cache/staging e /var/lib/sysworkspace-rebuild/authentication-packages.json;
o ensaio firewall tem checkpoint separado. Journals/locks dos gestores HOME/system
e RPM permanecem inalterados. Remover pacotes da fixture exige baseline intacta
e retira apenas os acrescentados; uma mudança independente bloqueia a recuperação.
