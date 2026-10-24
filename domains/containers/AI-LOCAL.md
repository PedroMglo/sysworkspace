# AI Local: serviços externos e integração no anfitrião

## Decisão atual: ignorar e preservar — 24-10-2026

O utilizador pediu que AI Local e Symbiont sejam ignorados pelo sysworkspace
até decidir se serão descontinuados ou reaproveitados. A hipótese inicial de
remoção foi revogada antes de qualquer operação nativa: nenhum serviço foi
parado/desativado e nenhum ficheiro, pacote, projeto ou dado foi eliminado.

scope_exclusions em manifests/catalog.json é a decisão autoritativa por IDs
exatos: os três componentes externos, os lançadores @/symbiont e as duas unidades
user. inspect/paths/histórico conservam a referência e mostram a exclusão.
coverage separa exclusões de revisões pendentes; não as conta como origem provada,
gestão declarativa, backup ou reconstrução concluída. binary --catalog omite esses
dois nomes; a consulta nativa direta e inspect/dependencies --live recusam recursos
excluídos. drift --component devolve excluded sem sondas nativas desse componente.
As listagens gerais de nomes podem continuar a observar a presença; não leem os
conteúdos destes projetos nem transformam ausência de informação em ausência.

A exclusão não se propaga para recursos partilhados. Ollama global, o fragmento
opt-in e a afinação já declarada conservam as suas revisões e gestores; não são
removidos ou reconciliados por esta decisão. Python user em tooling.json é uma
observação antiga, sem instruções pip de reinstalação. Não apagar essa história.
As responsabilidades e referências abaixo documentam revisões anteriores;
não constituem uma intenção atual de reinstalar ou iniciar os projetos.

Reabrir a gestão exige decisão explícita e revisão da lista. Retirar a exclusão
reabre a triagem; não aplica, remove ou modifica qualquer configuração nativa.
Uma exclusão não pode ocultar um recurso com writer/estado desejado declarado.
Não se acrescentaram templates, instaladores ou rotinas de remoção.

Esta proteção exige o código atual: leitores anteriores não interpretam o campo
adicional. Código e política devem ser atualizados juntos. Não mudam os schemas
dos inventários, os planos dos gestores, os journals ou os locks legados.

`sysworkspace inspect ai-local` reúne referências ao bridge Ollama, à telemetria
e ao serviço Ollama. O componente é EXTERNAL; cada recurso conserva os seus
gestores e lacunas. A presença num componente não transfere a gestão do workload.

## Responsabilidades e fontes

| Recurso | Responsabilidade revista | Fonte e fronteira |
| --- | --- | --- |
| ai-local-ollama-unix-bridge.service, user | AI Local Stack documenta geração e instalação | Config Center e geração no projeto; socket AF_UNIX privado para acesso ao Ollama. O ficheiro instalado e o seu override local não foram comparados com a geração. |
| ai-local-telemetry-authority.service, user | Resource Governor produz a implementação; Stack verifica/extrai o artefacto e supervisiona a telemetria no host | Artefacto e manifestos imutáveis pertencem aos projetos; visibilidade direta de hardware justifica a exceção host-native. A revisão do artefacto instalado continua por confirmar. |
| /etc/systemd/system/ollama.service.d/90-ai-local.conf | Integração host atribuída à Stack na sua documentação | A Stack documenta a política OLLAMA_HOST para o bridge. O path carregado foi observado; conteúdo/efeito não foram atribuídos apenas pelo nome. |
| /etc/systemd/system/ollama.service.d/override.conf | Gestor system do sysworkspace, grupo ollama | [Fonte autoritativa](../services/files/etc/systemd/system/ollama.service.d/override.conf) e system.json. Afinação declarada de retenção, atenção/cache e paralelismo; este ficheiro não define OLLAMA_HOST. |
| /etc/systemd/system/ollama.service | Fonte preparada no gestor system, grupo opt-in ollama-service | [Contrato e limites](../services/OLLAMA.md): PATH público fixo, sem captura ou adoção nativa, sem enable/start/restart. A instalação do runtime e conta permanece separada. |
| gpu.conf, demais overrides e enablement | Revisão independente | A origem/gestão integral do serviço não é inferida de um drop-in ou de um listener local. |

Na primeira revisão, a referência documental lida foi o checkout Git de ai-local-stack, commit
ee1834ee48dd5c915016f3c5bdb055962a5cffa9: AGENTS.md, infra/systemd/README.md,
README.md e docs/architecture/HOST_NATIVE_EXCEPTIONS.md. São fontes do projeto,
não cópias mantidas aqui. Essa referência documenta responsabilidades; não prova
que os ficheiros carregados ou o artefacto em execução vieram desse commit.
O endereço remoto público não foi confirmado, pelo que não se inventa uma URL.

## Como funciona e de que depende

A Stack documenta configuração central gerada e instalação explícita do bridge;
o Ollama nativo atende localmente e o proxy do projeto usa um socket privado.
A autoridade de telemetria é fornecida pela imagem selecionada do Resource
Governor, com manifesto/revisão/SHA-256 verificados pela Stack. Os respetivos
protocolos, artefactos, credenciais, permissões e lifecycle são responsabilidade
dos projetos. Não replicar essa lógica em scripts, Ansible ou Quadlet deste repo.

systemd supervisiona as unidades no host. As relações carregadas são consultáveis
pela CLI existente; não se deduz Requires/Wants, saúde ou enablement da descrição
acima. Drop-ins globais e locais podem contribuir para a configuração efetiva.

## Consultar e comparar

```sh
sysworkspace inspect ai-local --json
sysworkspace inspect ai-local --live --check --json
sysworkspace paths ai-local --json
sysworkspace dependencies ai-local --json
sysworkspace drift --component ai-local --system-group ollama --json
python3 scripts/system.py plan --group ollama
```

paths mostra as fontes globais de afinação/base e a localização externa de 90-ai-local.conf.
Drift/plan só comparam o âmbito já declarado no sysworkspace. O serviço de bridge
e o artefacto de telemetria não passam a ser restaurados por estes comandos.
Metadados completos/fresh não validam conteúdo, workload, artefacto ou política.

Na leitura de 21-10-2026, as duas unidades user estavam loaded, com fragmentos
regulares e sem SourcePath; isso não identifica o instalador histórico. O bridge
tinha também um drop-in local runtime-directory.conf, ainda por atribuir. A
consulta de sockets observou um listener TCP 11434 classificado loopback no
namespace do host. É um instante de execução, não prova de política persistente,
firewall, namespace de containers ou exposição futura. Não houve tráfego de teste.

## Alterar, validar e recuperar

Afinação global: editar a fonte do override.conf, rever o plano do grupo ollama
e aplicar apenas com o âmbito autorizado. O gestor pode reiniciar o Ollama se
esse ficheiro mudar; usar os seus backups/rollback e rever o impacto nos clientes.

Bridge, telemetria e 90-ai-local.conf: consultar os protocolos e recibos da Stack
e dos owners antes de alterar. A documentação do projeto nomeia geração/aplicação
do bridge e converge para serviços host; nenhum make foi executado nesta auditoria.
Não executar reparações implícitas nem editar saídas geradas como fonte. O projeto
conserva os seus testes e recuperação; journals sysworkspace não contêm os recursos
externos, recibos, dados ou identidades e não os restauram.

Uma mudança na fronteira exige rever os dois proprietários antes de atribuir um
novo escritor. O fragmento base tem fonte opt-in no domínio services, ainda sem
adoção nativa. Os restantes drop-ins e o instalador histórico continuam por
investigar. Não remover configurações existentes nem iniciar/reiniciar serviços
para testar esta referência. Este mapa não prova reconstrução integral do AI Local.

## Autoridades por responsabilidade, revistas em 21-10-2026

O Stack gera e instala o fragmento user do bridge Ollama.
O Stack controla a ativação do bridge pela sua configuração e lifecycle.
O Stack gera e instala o fragmento user da autoridade de telemetria.
O Stack controla a ativação da telemetria conforme o contrato de host services.
O Resource Governor é responsável pela implementação da autoridade de telemetria.

Os identificadores de repositório, revisões e SHA-256 dos ficheiros públicos
commitados estão nos external_references das relações em catalog.json. A validação
local verifica o contrato desses campos; não importa ou executa o checkout externo.
O Stack tem alterações de outra sessão: estas referências usam apenas HEAD,
sem copiar alterações pendentes, configurações geradas, recibos ou credenciais.

A autoridade de ativação não declara enable/disable desejados no sysworkspace.
A configuração privada do projeto é que escolhe o lifecycle; o estado observado
não se torna requisito. O fragmento e a ativação têm uma autoridade documental
externa única; os restantes drop-ins e a integridade dos ficheiros continuam
desconhecidos. O bridge mantém runtime-directory.conf por atribuir.

O Infra Central observado está ainda sem commits e declara ser um agregador
de navegação/evidência, sem lifecycle dos projetos vizinhos. Não foi promovido
a autoridade destes serviços. Os diretórios locais de monitorização/upload
também não têm repositório Git identificado nesta revisão: a documentação local
datada não prova a autoria ou configuração atual das unidades when-docked/upload.
Esses recursos permanecem por rever; não foram copiados Compose, dados, chaves,
identidades ou estado autenticado, nem iniciados comandos dos projetos.

## Pedido de reinício do Ollama global — 24-10-2026

O script gerado pela Stack pode pedir o reinício do serviço system Ollama.
A função format_ollama_apply_script, na
[referência pública fixada](https://github.com/PedroMglo/ai-local-stack/blob/27451c27353c6e914d582805c46f06b138e2fcfb/config/services/ollama_host.py),
instala o seu drop-in e inclui `sudo systemctl restart ollama`. O hash da fonte
pública consultada coincidiu com a referência já registada no catálogo. Não se
executou ou importou o módulo, gerou o script ou consultou configuração privada.

A relação may-request-restart, com scope reviewed-project-command e effective=false,
liga component:ai-local-stack a service:system:ollama.service. inspect apresenta-a
em activation.request_routes, com a condição de execução explícita do script e
sucesso dos seus prechecks/comandos privilegiados. dependencies permite seguir
esse impacto possível a partir da Stack ou consultar a origem com --reverse no
serviço. A evidência guarda repository/revision/path/sha256; só se projeta um
pedido de projeto com componente EXTERNAL e uma referência fixada ao próprio dono.

Isto localiza uma rota de reinício numa revisão pública; não identifica o script
instalado, execução histórica, autorização atual, resultado ou todas as rotas.
Não atribui à Stack a decisão completa de arranque/enablement do Ollama global:
essa revisão continua aberta. O fragmento opt-in e a afinação sysworkspace
mantêm os seus writers; drop-ins, artefactos e lifecycle dos projetos conservam
as suas fronteiras. Não há novos membros de deployment, dependências de instalação
ou ações nativas. paths não copia nem abre o checkout do projeto.

Para mudar o script, seguir o repositório e os seus planos/testes/recuperação,
revendo o impacto no daemon e clientes antes de qualquer execução. Para mudar
apenas a referência consultiva, rever a relação e evidência em catalog.json e
executar os validadores. Retirar a relação remove esta projeção do pedido; não
reverte um reinício, ficheiros ou dados. Os journals sysworkspace continuam a
cobrir apenas as suas próprias transações, sem promessa de recuperação dos workloads.
