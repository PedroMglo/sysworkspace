# Integração opcional do SSD: fontes, parâmetros privados e reconstrução

O componente optional-ssd localiza a integração persistente do anfitrião, sem
gerir os dados do dispositivo. A unidade e a regra udev continuam sob gestão
administrativa manual; /etc/fstab conserva autoridade sobre os sources/options
das montagens. As unidades .mount geradas são saídas dinâmicas, não novos inputs.

| Recurso | Responsável / finalidade | Fonte revista no Git |
| --- | --- | --- |
| 85-sdisk-ssd-ext-attach.rules | udev solicita a unidade quando aparece o filesystem selecionado | recipes/optional-ssd/templates/attach.rules.j2 |
| sdisk-ssd-ext-attach.service | systemd executa uma operação oneshot, condicionada ao dispositivo | recipes/optional-ssd/templates/attach.service.j2 |
| /usr/local/sbin/sdisk-ssd-ext-attach | Helper do anfitrião pede montagens por target fstab | recipes/optional-ssd/templates/attach.sh.j2 |
| /etc/fstab | Configuração local privada/manual: sources, opções e binds | Não capturado; [procedimento](RECOVERY.md) |
| Dados, outputs e diretórios de aplicações/projetos | Aplicação/projeto/utilizador | Fora de sysworkspace; não copiar ou migrar |
| 99-sandisk-extreme-libvirt.rules | Política USB distinta, sem dependência de montagem | [Fonte opt-in em containers](../containers/LIBVIRT-USB.md) |

O helper original faz findmnt/mountpoint e mount por target; não formata o disco.
Isto não o torna seguro para executar durante inventário: pode montar recursos.
A regra selecionada referencia SYSTEMD_WANTS e a unidade usa ExecStart desse
helper. As relações são confirmadas pelas fontes revistas, sem inferir histórico
de instalação ou ativação atual. /usr/local/sbin é o alias Fedora validado para
bin; o caminho lógico dos consumidores permanece e não se move a máquina.
mount-target-reference identifica o mountpoint pela convenção de nome systemd;
não declara uma dependência/ativação systemd. /etc/fstab continua uma localização
externa consultável mesmo sem snapshot de geração; não se inventa presença ou
SourcePath reportado quando a observação falta.

Os templates são referências MANUAL de reconstrução, não ficheiros MANAGED.
`paths optional-ssd --json` separa reconstruction_sources dos destinos geridos;
plan/apply HOME/system não os seleciona. O catálogo não acrescenta grupos, ações,
pacotes, regra de ativação ou reconciliação automática.

## Autoridade manual consultável — 24-10-2026

```sh
sysworkspace inspect service:system:sdisk-ssd-ext-attach.service --json
sysworkspace paths service:system:sdisk-ssd-ext-attach.service --json
```

A relação explícita unit-manual-preservation-authority em manifests/catalog.json
liga a unidade a component:optional-ssd. É a autoridade única da decisão de manter
administração manual; reconstruction_sources do componente continua a ser a única
lista de mapeamentos de templates. manual_service_preservation_review mostra
responsável, procedimento, fonte de evidência, decisão e limites. Os slots
configuration.base_fragment e activation.policy_authority distinguem esta política
administrativa de um writer de deployment ou do estado efetivo.

Preserve-local aceita instalador histórico desconhecido e mantém a política local
sem declarar enablement novo. activation.declared permanece vazio,
activation_intent=not-declared e deployment_origin=not-declared. O estado static
observado não origina essa decisão. Ter templates ou um pedido SYSTEMD_WANTS
também não basta para atribuir autoridade. A relação é administrativa, sem afirmar
uma dependência de execução, conteúdo carregado ou efeito de eventos udev.

paths da unidade mostra os três candidatos em reconstruction_sources, com
authority=component:optional-ssd, manager=manual-native e deployment=false.
São referências para consulta; resources e seleção HOME/system não são ampliados.
A consulta do componente conserva os três candidatos sem duplicação. Filtros
usam o domínio storage da fonte; nenhum UUID, parâmetro local ou ficheiro nativo
é aberto. Presença/bytes atuais, drop-ins, efeitos, dados e recuperação nativa
permanecem não provados. Mesmo sem snapshot, uma autoridade declarada não é prova
de que o serviço esteja instalado.

Retirar a relação reabre a revisão da unidade e conserva os templates; nunca
autoriza remover ou reconfigurar a integração. Um writer local de unidade/máscara
ou ativação, autoridade concorrente, provider RPM observado ou saída gerada são
recusados nesta política manual. Ansible continua limitado à preparação abaixo;
alteração/validação/recuperação do anfitrião conservam o procedimento separado.

## Renderizar candidatos com Ansible

```sh
sysworkspace inspect optional-ssd --json
sysworkspace paths optional-ssd --json
sysworkspace dependencies optional-ssd --mermaid
sysworkspace test --environment ansible-render --scenario optional-ssd --json
# Executar apenas a reconstrução sintética em checkout temporário:
sysworkspace test --environment ansible-render --scenario optional-ssd --execute

# Criar/rever localmente um JSON privado a partir do exemplo, sem o versionar:
install -m 600 domains/storage/recipes/optional-ssd/parameters.example.json local/optional-ssd-parameters.json
# Depois de editar só os parâmetros autorizados:
ANSIBLE_LOCAL_TEMP=/tmp/sysworkspace-ansible-tmp /tmp/sysworkspace-ansible/bin/ansible-playbook \
  -i localhost, automation/ansible/render-optional-ssd.yml -e @local/optional-ssd-parameters.json
# Repetir o plano sobre a pasta de candidatos existente:
ANSIBLE_LOCAL_TEMP=/tmp/sysworkspace-ansible-tmp /tmp/sysworkspace-ansible/bin/ansible-playbook \
  -i localhost, automation/ansible/render-optional-ssd.yml -e @local/optional-ssd-parameters.json --check --diff
```

Usar o [ambiente isolado e lock já existentes](../../automation/ansible/README.md).
O exemplo tem UUID/utilizador fictícios e account_mounts vazio. O playbook não lê
identificadores do dispositivo nem deduz montagens da conta: uuid, user_home e os
targets relativos explicitamente selecionados ficam num único JSON privado.
Não preencher automaticamente os binds observados. Coucou/vfoc e workloads dos
projetos permanecem excluídos de reconciliação nesta sessão.

O playbook só usa assert/stat/file/template em localhost, sem facts gerais,
become, handlers, serviços, mount ou comandos de aplicação. Escreve em
local/optional-ssd-rendered, pasta 0700 e três ficheiros não executáveis 0600.
Valida forma/tipos/limites dos parâmetros, recusa diretórios e candidatos
redirecionados antes de backups e faz
backup privado dos candidatos substituídos. O parser bash -n valida o helper
com ambiente limpo; não executa o script. Logs/diffs das tarefas com parâmetros
ficam ocultos. Não usar become, inventários remotos ou variáveis que alterem os
limites do playbook; rever configuração/plugins Ansible do ambiente usado.

A [documentação template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
descreve backups, validate e operações atómicas por ficheiro. Isto não é uma
transação do conjunto nem um rollback do anfitrião. Um erro pode deixar candidatos
parciais: não os instalar. Restaurar o backup local ou voltar a renderizar o
conjunto após corrigir o erro. [Check/diff](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
não garante ausência de efeitos de todos os playbooks/plugins; a primeira
simulação pode não ter diretórios previamente previstos. A renderização normal
é preparação local, não aplicação ao Fedora.

## Antes de instalar ou recuperar

Rever fstab e todos os consumidores, disponibilidade do dispositivo, UID/GID,
modos, SELinux, dependências e acesso de recuperação. O UUID tem de ser consistente
na regra, unidade, helper e entrada privada de fstab; não basta renderizar três
ficheiros. Copiar os candidatos como estão não é uma restauração completa.
Os modos nativos observados são root:root 0644 para unidade/regra e 0755 para o
helper; 0600 é o modo privado de preparação e não deve ser confundido com deployment.

Não existe apply automático desta receita. Uma adoção posterior exige um único
writer, plano/backup/rollback e ensaio isolado, preservando os caminhos e locks do
gestor system se for escolhido. Ansible só renderiza candidatos; não concorre com
system.py nos destinos nativos. Não substituir as transações existentes por
template/copy avulsos. O [procedimento storage](RECOVERY.md) distingue recuperar
configuração de desmontar/reconciliar runtime e de recuperar dados.

Na estação, o helper também referenciava binds de dados da conta. Esses dados não
foram lidos, copiados ou migrados, e nenhum target foi adotado por observação.
Repor a configuração não recupera os dados ou configura o ambiente dos projetos.
Não executar o helper, disparar udev, reiniciar a unidade ou desmontar volumes para
testar estes candidatos na máquina em utilização.

## Evidência de 22-10-2026

A fonte 3e3dbbc52907c5f35e8f0dcce8ac43b4f74fd0f2 passou 1331 testes nativos
e Fedora 44 com 27 skips. O skip adicional é o renderer opcional ausente nesse
contentor; o ensaio real Ansible passou no anfitrião, inclusive pela CLI central,
em checkout temporário e apenas com UUID/HOME/targets fictícios. O workflow CI
Python 3.14 foi atualizado para instalar o lock e executar esse ensaio; a alteração
continua local, sem execução remota de CI nesta etapa.

O ensaio confirmou modos privados, idempotência sem trocar os inodes, check/diff,
backups dos três candidatos, recusa de parâmetros inválidos e de symlinks em
directório/ficheiro, sem seguir o alvo privado. Bash -n e ShellCheck aceitaram o
helper renderizado. Os parsers nativos systemd/udev aceitaram os candidatos; a
verificação da unidade usa /usr do anfitrião, onde o helper já existe, pelo que
não prova dependências num Fedora limpo.

A leitura dirigida confirmou o mesmo seletor privado na regra/unidade/helper e
no SOURCE da entrada fstab selecionada; não reteve identificadores ou linhas do
ficheiro. O identificador não aparece nas novas fontes Git. Não foram montados
volumes, disparadas regras, executados helpers ou lidos/migrados dados de projetos.
A primeira suite completa expôs uma dependência indevida de snapshot no catálogo;
a correção usa uma referência convencional de mountpoint, mantendo estado desconhecido
quando falta observação. [Resultados completos](../../docs/VALIDATION.md#ssd-opcional-e-renderização-ansible--22-10-2026).

## Estado instalado nesta estação (04-12-2026)

Helper, unidade e regra coincidem com os templates renderizados com os
parâmetros privados `local/optional-ssd-parameters.json` (`account_mounts`:
`.local/share/vfoc`). O helper anterior ainda montava `~/MOSAIC-out`, retirado
do fstab, e falhava em cada arranque antes do bind seguinte; foi re-renderizado,
validado com `bash -n` e instalado root:root 0755 (cópia anterior em
`local/optional-ssd-rendered/`). O serviço termina com sucesso. A origem
`user-data/vfoc` já não existe no SSD: com `nofail`, esse bind é inócuo.

## Caches essenciais sem o SSD

`python3 scripts/optional_ssd_cache.py` verifica os caminhos conhecidos de npm,
pip e uv; `--apply` preserva ligações exatas conhecidas como
`NOME.external-ssd-link` e cria diretórios locais. Não segue nem altera o alvo,
não substitui backups existentes e sinaliza links desconhecidos para revisão.
Caminhos ausentes são deixados para a aplicação criar. Repetir é idempotente.
Para reverter, depois de parar a ferramenta e preservar a cache local, mover o
diretório local para outro nome e repor o link guardado. Rever espaço livre.

`~/.cache/huggingface` contém só token e metadados (<1 MiB) e é interno desde
04-12-2026: o conteúdo foi copiado (`diff -r` idêntico) antes de trocar o link,
porque `--apply` cria um diretório vazio. Noutra instalação, repetir
`hf auth login`. Modelos e datasets Hugging Face e dados de projetos podem
permanecer no SSD; a sua disponibilidade offline não é garantida. Não migrar caches volumosas
ou dados de projetos automaticamente. Fstab e o helper de montagem não criam
estas ligações; a origem histórica exata dos links observados não está provada.
Verificar configurações de ambiente e ligações após alterações de armazenamento.
