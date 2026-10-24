# Docker: fonte declarativa opt-in e ensaios sem daemon

A fonte revista é [files/etc/docker/daemon.json](files/etc/docker/daemon.json).
manifests/system.json mapeia-a para /etc/docker/daemon.json, root:root 0644,
grupo docker-daemon, default=false e capture=false. O gestor system é o único
escritor previsto; nvidia-ctk só compõe cópias, não o destino ativo. O catálogo
docker-host reúne esta fonte com os pacotes e unidades, mantendo os outros
caminhos como referências externas. Esta declaração prepara a adoção, sem a
executar nem afirmar que Docker carrega o ficheiro. [Decisão](../../docs/adr/0018-docker-daemon-source.md).

## Consultar, alterar e recuperar

O cenário VM docker-daemon passou no run 863e516a48d6462caca3e9c1625d17d0,
árvore 25fd7abbee88dc97eaa723f02f376a6f089885e7, em três boots/dois reboots,
com Enforcing. Conferiu parser, publicação/labels, idempotência, backup privado,
rollback de criação e de bytes/modo anteriores, edição posterior preservada e
recover após interrupção/reboot. O parser e docker-proxy vieram do mesmo RPM
público assinado, fixado apenas como ferramenta do teste; não se instalou Docker
ou iniciou daemon. As fixtures/executáveis foram removidos e o inventário RPM
do cenário foi reposto; imagem original intacta e credenciais de controlo removidas.
Flags efetivas, runtime NVIDIA e workloads continuam fora da prova.
[Contrato e comandos](../../automation/testing/VM.md#docker-json-com-parser-público-sem-daemon).
[Resultados e limites](../../docs/VALIDATION.md#docker-json-privilegiado-sem-daemon--23-10-2026).

```sh
sysworkspace paths docker-host --json
sysworkspace inspect system:/etc/docker/daemon.json --json
sysworkspace drift --component docker-host --grupo docker --system-group docker-daemon --json
sysworkspace plan --layer system --system-group docker-daemon --json
python3 scripts/system.py plan --group docker-daemon
```

A prévia JSON só mostra o comando/payload; não executa preflight. O último comando
compara bytes/modo/dono e valida a fonte com dockerd --validate em Bubblewrap,
sem sudo ou daemon/API. A validação falha se o parser, a sandbox ou o namespace
estiverem indisponíveis; não executa o parser fora da sandbox. O preflight
privilegiado volta a verificar os mesmos bytes antes de backups/destinos.
Não prova compatibilidade com flags reais de ExecStart ou runtime/GPU instalado.

Editar a fonte, rever diff e executar os ensaios abaixo. O ficheiro completo é
autoritativo: campos locais adicionais seriam substituídos. Rever todo o ficheiro,
flags do serviço, consumidores, atributos/SELinux e escritores externos antes de
pedir autorização de aplicação. Se houver proxy/credenciais ou intenção partilhada,
parar a adoção até existir contrato adequado. Não inserir esses valores no Git.
capture=false filtra o alvo antes da leitura, inclusive em capture --write;
plan/drift comparam o alvo declarado, sem publicar conteúdo.

Conservam-se logging local 50m × 3 e registo NVIDIA sem mudar o runtime default.
O campo buildkit é preservado por compatibilidade; parser aceitar não prova
efeito atual. Não se alteram redes, storage ou APIs por inferência da observação.
Os bytes escolhidos conservam a formatação do candidato composto já revisto,
que coincide com a cópia ativa na auditoria; não se cria drift só por reformatar JSON.
O plano atual mostra OK para bytes/modo/dono; não é necessário reescrever um alvo
que já coincide. Igualdade no disco continua separada da configuração carregada.
O drift exige --system-group docker-daemon para comparar este alvo opt-in;
sem essa seleção, apresenta-o como excluded.

A consulta dirigida do processo em 21-10-2026 confirmou dockerd ativo com caminho
default /etc/docker/daemon.json e sem flags sobrepostas aos quatro campos
selecionados. A identidade do processo e o MainPID mantiveram-se durante a leitura;
argv bruto e ambiente não foram publicados. Não se infere daí quando o JSON foi
carregado, a história de reloads ou os efeitos em containers já existentes.
[Docker documenta](https://docs.docker.com/engine/logging/drivers/local/#usage)
que os novos defaults de logging não são aplicados automaticamente a containers
existentes. A confirmação do caminho não autoriza reiniciar ou recriar workloads.

Após autorização específica, system.py apply --group docker-daemon usa backups,
journal, escrita atómica, modo/uid/gid e restorecon existentes. O grupo não tem
enable/reload/restart; a ação genérica daemon-reload fica sem efeito porque não
muda nenhum ficheiro systemd. Ativar novas preferências é outra operação a rever
com os projetos. O rollback DIR e recover do gestor repõem o ficheiro anterior,
sem ação sobre o daemon. Inspecionar o journal: status kept significa que uma
edição posterior foi conservada. As cópias são 0600; não se promete recuperar
ACLs/xattrs arbitrários, estado carregado, imagens, redes, volumes ou dados.

## Parser e composição NVIDIA

O ensaio reutiliza dockerd --validate, nvidia-ctk runtime configure e a sandbox
Bubblewrap já usada pelo projeto. Não implementa um parser de opções Docker nem
um segundo gestor de ficheiros. O programa está em
[automation/testing/docker_config.py](../../automation/testing/docker_config.py).
Requer os executáveis nativos root-owned /usr/bin/bwrap, /usr/bin/dockerd e
/usr/bin/nvidia-ctk. São capacidades opcionais deste ensaio: nenhuma instalação
ou alteração de pacotes é feita pelo comando. Se faltarem, falha sem fallback
para execução no anfitrião. Não os tornar requisitos pessoais por estarem observados.
A consulta RPM dirigida associa os caminhos usados a bubblewrap, docker-ce e
nvidia-container-toolkit-base, respetivamente. É associação de ficheiro, não prova
de instalador histórico ou assinatura. Docker tem o grupo opt-in docker; a origem
NVIDIA manual conserva a revisão em [OBSERVED](../packages/OBSERVED.md). O ensaio
não altera essas declarações ou instala os pré-requisitos opcionais.

```sh
# Só mostra o comando; não lê o candidato nem verifica ferramentas:
sysworkspace test --environment docker-config --json
# Fixtures e composição, em isolamento:
sysworkspace test --environment docker-config --execute
# Rever um candidato explícito, sem o alterar ou instalar:
sysworkspace test --environment docker-config --candidate /path/reviewed-daemon.json --json
sysworkspace test --environment docker-config --candidate /path/reviewed-daemon.json --execute
```

O candidato é opcional. Sem ele, usa apenas dados sintéticos; não abre
/etc/docker/daemon.json. Com ele, lê uma cópia limitada a 128 KiB, sem symlinks ou
ficheiros especiais, recusando JSON ambíguo (chaves duplicadas/valores não finitos).
Os valores ficam locais; não há captura para manifestos ou fontes desejadas.

## O que é provado

As fixtures verificam aceitação de logging/features e rejeição de opção desconhecida,
tipo inválido e conflito entre a mesma opção em JSON e flag. O candidato escolhido
é verificado pelo Docker antes e depois da composição NVIDIA. nvidia-ctk só recebe
--runtime=docker e --config=/work/candidate.json; não define um novo runtime default.

A comparação exige preservar campos fora de runtimes e runtimes alheios ao NVIDIA.
A segunda composição tem de produzir os mesmos bytes. O input original permanece
inalterado; mudança concorrente do candidato ou dos executáveis invalida a prova.
Os hashes dos executáveis identificam os bytes usados, sem provar a cadeia de
assinatura/origem histórica ou disponibilidade futura.

A sandbox partilha apenas /usr read-only e um diretório temporário privado.
HOME/XDG são temporários, o ambiente é limpo e os namespaces são separados.
Não há binds do /etc, /run, /var, HOME, sockets, dados ou dispositivos GPU do
anfitrião. Cada ferramenta tem timeout de 30 segundos. Bubblewrap partilha o
kernel; não é uma VM nem uma garantia geral contra falhas do kernel/ferramentas.
A única escrita de composição é no diretório de teste, além dos outputs locais.

## Resultados, falhas e recuperação

Os outputs locais 0600 são local/docker-config-report.json e
local/docker-config-composed.json. O relatório só passa a complete/passed após
guardar a cópia composta; um relatório running/failed nunca prova sucesso.
O início invalida o sucesso anterior. Interrupções mantêm passed=false.
Uma cópia composta anterior pode continuar presente após falha: não a usar sem
um relatório complete correspondente e verificação do composed_sha256.

O input não pode ser um dos outputs. O relatório não contém o JSON nem erros
nativos que possam repetir credenciais. Só publica diagnósticos controlados,
estados, checks e hashes. O artefacto composto pode conter preferências privadas
fornecidas explicitamente: mantém-se em local/, nunca entra no Git automaticamente.
Uma falha física ao publicar os dois outputs não é uma transação conjunta;
o hash e o último relatório completo têm de corresponder antes de qualquer uso.

O teste não inicia/reinicia o daemon, chama APIs ou executa containers. Não prova
flags reais do serviço, configuração carregada, efeitos de logging/features,
funcionamento OCI/NVIDIA/CDI/GPU, redes, storage ou recuperação de dados.
Não é autorização para aplicar a cópia gerada à estação.

Uma composição é apenas um candidato: não atualiza a fonte declarativa nem
autoriza instalação. A seleção explícita descrita acima é separada dos outputs
locais e da observação. Consultar [o contrato do anfitrião](HOST.md) e
[recuperação](../../docs/RECOVERY.md).

Contratos primários:
[Docker --validate](https://docs.docker.com/reference/cli/dockerd/#daemon-configuration-file),
[NVIDIA configure](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html#configuring-docker),
[Bubblewrap](https://github.com/containers/bubblewrap).

## Prova nativa de 21-10-2026

O candidato equivalente aos quatro campos revistos do daemon.json observado
passou no parser e na composição, sem mudar o ficheiro ativo. As fixtures com
runtime alheio também passaram, preservando-o; a segunda composição foi idempotente.
Uma entrada fornecida com tipo inválido falhou e publicou passed=false, invalidando
o sucesso anterior. As três opções/tipos/conflitos negativos da matriz foram
rejeitados pelo Docker nativo. Os dois ensaios positivos usaram os mesmos hashes
de ferramentas; não houve daemon/API ou GPU expostos à sandbox.

Os outputs são provas locais de parser/compositor. A intenção dos campos,
configuração efetiva e integração/reconstrução dos workloads continuam separadas.

## Comparação nativa de leitura — 23-10-2026

O ficheiro convencional /etc/docker/daemon.json coincidiu integralmente em bytes
com a fonte Git preparada, além de root:root 0644. A leitura guardou só hash e
metadados, sem publicar valores do JSON ou contactar a API/workloads. O contexto
observado foi unconfined_u:object_r:container_config_t:s0; matchpathcon indicou
system_u:object_r:container_config_t:s0. A diferença é no campo user, sem decisão
de equivalência da política ou alteração de labels. Restantes atributos e o
histórico do writer continuam separados.

A consulta live --origins --check passou para docker.service, docker.socket e
containerd.service, com metadados completos/frescos no âmbito suportado. Isso não
prova os bytes carregados, ExecStart/config-file, configuração em memória ou GPU.
A igualdade do ficheiro não o adota no motor transacional, autoriza um reload ou
transforma updates externos em reconciliação automática. Antes de qualquer escrita,
rever consumidores, intenção, atributos completos, plano e recuperação conforme
este contrato. A observação fica privada em local/docker-daemon-native-fingerprint-current.json.
