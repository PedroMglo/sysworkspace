# Consultar e alterar

| Pergunta | Comando / interpretação |
| --- | --- |
| Onde está o Tailscale? | `./sysworkspace inspect tailscale` |
| Que ficheiros controlam DNS? | `./sysworkspace inspect dns` |
| Porque existe o serviço de routing? | `./sysworkspace inspect routing` |
| Que relações estão comprovadas? | `./sysworkspace dependencies routing --json` |
| O que pode referenciar este recurso? | `./sysworkspace dependencies protonvpn --reverse` |
| Que recursos estão versionados? | `./sysworkspace list all --classification MANAGED` |
| O que foi apenas observado? | `./sysworkspace list all --classification OBSERVED` |
| O que está fora dos manifestos? | `./sysworkspace discover` |
| Que diferenças são determinísticas? | `./sysworkspace drift --grupo rede --json` |
| Como simular? | `./sysworkspace plan --layer system --system-group network` |
| Como recuperar? | `./sysworkspace rollback --layer system` mostra o comando; ver RECOVERY |

`inspect service:user:dms.service` localiza os drop-ins geridos sem inferir
ativação. `inspect command:ip` mostra o provider RPM declarado; confirmar o owner
real com `rpm -qf` quando necessário.

`list packages` inclui pacotes declarados e observações datadas; `list network`
filtra o domínio. IDs exatos (`home:.zshrc`, `system:/etc/...`, `package:tailscale`)
eliminam ambiguidades. `inspect` mostra os membros declarados; `dependencies`
segue relações dirigidas transitivamente, preservando tipos e confiança.
`before` é ordenação e `zone-for` é associação; nenhuma significa por si só uma
dependência de execução. Impacto é uma lista de referências conhecidas, não uma
promessa de completude. Ausência de relação significa desconhecido.

## Registar a CLI na conta

No checkout pretendido, preparar apenas os dois destinos da integração:

```sh
./sysworkspace plan --layer home --home-target .local/bin/sysworkspace --home-target .config/sysworkspace/repository
./sysworkspace apply --layer home --home-target .local/bin/sysworkspace --home-target .config/sysworkspace/repository
cd /tmp
sysworkspace paths --domain networking
sysworkspace inspect sysworkspace
```

O segundo comando instala só estes destinos, com os backups/journal/rollback HOME
existentes. Não aplica outras preferências. `--home-target` é repetível e exige
exclusivamente `--layer home`; alvos desconhecidos falham antes de ler destinos.
O gestor direto aceita `--target` para plan/apply/capture. Rollback usa o journal
completo, sem seleção parcial. Guardar o caminho de backup impresso para recuperar.

O apontador usa a origem `@REPOSITORY@`, renderizada com o caminho absoluto do
checkout instalador; não se captura esse caminho para o Git. Depois de mover o
checkout, rever e aplicar novamente só esses dois alvos. Se o checkout desaparecer,
o launcher falha com diagnóstico em vez de usar outra versão. Não remover um
worktree registado antes de apontar para uma versão suportada. `~/.local/bin`
tem de estar no PATH; não é necessário mudar shell, serviços ou rede.

## Contratos dos gestores

Cada destino tem um só gestor. `manage` gere fragmentos HOME e backups;
`system` resolve origens e delega a transação privilegiada a `system_root`;
`packages` gere DNF/Flatpak; `tooling` gere os tipos explicitamente selecionados.
`catalog`, `audit` e `drift` só consultam. `applications.json` liga apps a fontes já
existentes. `catalog.json` acrescenta domínio, finalidade, agrupamentos e evidência;
não se acrescentam aí conteúdos, pacotes desejados ou listas alternativas de destinos.

MANAGED tem declaração num gestor (pode exigir seleção explícita); OBSERVED é
metadado sem adoção; EXTERNAL pertence a outra autoridade; DYNAMIC é runtime;
UNMANAGED é candidato sem gestão demonstrada; MANUAL precisa de procedimento;
SENSITIVE assinala uma fronteira de privacidade. Não são provas de presença nem
rótulos de segurança. Uma app pode ter preferências MANAGED e credenciais SENSITIVE.
Os nomes em `/usr/local/bin` no audit são candidatos: cruzar com o catálogo antes
de concluir que não têm gestor. Recursos descobertos nunca são adotados sozinhos.

## Drift

O comando compara existência de pacotes nos grupos selecionados, IDs Flatpak por
instalação/branch, estado HOME através de `manage`, ficheiros/modo/owner através de
`system.diff` e enablement explicitamente declarado em `system.json`.
Por omissão usa o mesmo grupo de pacotes e grupos de sistema dos gestores; usar
`--todos` ou `--grupo` e `--system-group` para outro âmbito. `--todos` não seleciona
hardware. Um componente não ativa grupos automaticamente: os seus pacotes fora
dos grupos selecionados aparecem excluídos. `--component` filtra membros, sem
transferir propriedade por relações de dependência.

Atualizações de versão e execução de processos não são drift persistente.
Não se compara nftables/rotas transitórias com snapshots. ROOT?, erros e unidades
condicionantes desconhecidas dão `unknown`. HOME externo é `excluded`.
Ferramentas globais têm verificação independente de presença/origem; versões
atualizadas continuam informativas. Repos e chaves RPM declarados comparam
conteúdo/modo/owner, sem guardar URLs/configuração live. A política SELinux
efetiva precisa de leitura privilegiada e continua unknown, sem falso resultado limpo.
O êxito da leitura de um grupo não prova a leitura de todos os outros.
`--check`: código 0 sem diferenças conhecidas, 1 com drift, 2 com verificações
incompletas (tem precedência). Sem `--check`, o relatório não falha por diferenças.
Não há reconciliação automática, timer novo ou monitor residente.

## Alterar e validar

Editar a origem mostrada por `inspect`, rever `plan`, aplicar apenas a camada/grupo
pretendido com o gestor responsável e comparar novamente. Captura é o sentido
inverso e requer revisão do diff para não substituir trabalho ainda não aplicado.
`system.py capture` escreve na origem declarada, incluindo o novo domínio de rede.
`plan` não valida disponibilidade futura de pacotes nem todos os efeitos de
serviços. `system.py apply --dry-run` constrói uma transação sem conteúdos;
não substitui preflight privilegiado. Nenhuma simulação garante uma rede funcional.

Para adicionar um componente, declarar primeiro recursos no gestor respetivo e
associações de app onde aplicável; acrescentar só metadados no catálogo. Relações
curadas exigem um caminho de evidência no Git e texto presente nesse ficheiro.
`check.py` valida referências e evidências. Seguir o padrão de testes em
`tests/test_catalog.py` e a migração em `tests/test_domain_sources.py`.

## Fontes, caminhos e cobertura real

```sh
./sysworkspace paths --domain networking --json
./sysworkspace paths tailscale
./sysworkspace paths home:.config/hypr/conf/ecras.lua --profile portable
./sysworkspace coverage --live --json
./sysworkspace owners --output local/owners.json
./sysworkspace owners --write --output local/owners.json
```

`paths` resolve o checkout atual, o domínio, a variante e o destino. Não depende
de /tmp nem de um nome/local fixo para o clone. Os caminhos obrigatórios do Linux
são destinos; fontes de HOME, /etc, perfis e pacotes são resolvidas pelos manifestos.
O fallback antigo é compatibilidade de leitura, não uma segunda árvore de fontes.

`coverage` reporta separadamente fontes em domínios, variantes, leituras disponíveis,
origens pendentes e relações não resolvidas. Não chama inventário completo à simples
migração de pastas. `--live` só observa e pode ter verificações indisponíveis.
`coverage --pending --json` lista IDs, disposições e evidência das pendências.
Diretórios observados, como `observed-config:Code`, ligam apenas as preferências
declaradas; o resto continua fora da gestão. O [contrato integral](DELIVERY.md)
define a aceitação para toda a plataforma, que excede o âmbito desse indicador.

`owners` consulta propriedades selecionadas do systemd e a base RPM; não lê conteúdo
de unidades nem ambientes. Unidades inválidas/geradas são isoladas para não ocultar
as restantes. O relatório local conserva metadados; a observação partilhável em
`manifests/observed/ownership.json` contém apenas unidade/scope/pacote/summary e data,
sem caminhos HOME/projetos. A origem RPM não define intenção de ativação.
`--write` atualiza só esses metadados sanitizados; rever o diff antes do commit.
Uma falha na listagem de qualquer scope conserva a baseline publicada. Consultas
individuais indisponíveis ficam desconhecidas no relatório local.

Templates sem instância também são procurados nos caminhos enumerados por
`systemd-analyze unit-paths`, pela ordem indicada, sem ler conteúdos. Um ficheiro
local existente impede atribuir indevidamente a origem ao vendor. A origem abaixo
de uma máscara é apenas evidência de instalação, nunca configuração efetiva. RPMs
de várias arquiteturas/versões com o mesmo owner são deduplicados.
Ver [caminhos de unidades upstream](https://www.freedesktop.org/software/systemd/man/261/systemd.unit.html).

## Diagnósticos privilegiados selecionados

```sh
sysworkspace audit-privileged --output local/security-policy.json
# Só quando for necessária autenticação local, com o diálogo nativo:
SUDO_ASKPASS=/usr/libexec/seahorse/ssh-askpass sysworkspace audit-privileged --authenticate --write --output local/security-policy.json
sysworkspace inspect ssh
sysworkspace inspect selinux
```

Sem `--authenticate`, usa apenas sudo -n, sem diálogos. Com essa opção, uma única
chamada sudo executa cinco comandos fixos de leitura: nft list tables, sshd -T,
nomes de ficheiros Polkit a um nível, visudo -c e semodule -lfull. O batch usa
Python isolado/biblioteca padrão; não importa módulos do checkout como root nem
aceita comandos do utilizador. Nenhuma política/unidade/configuração é alterada.
Erros brutos não são publicados e o relatório local usa modo 0600.

`--write` publica só campos selecionados em manifests/observed/security.json;
módulos da distribuição são resumidos por contagem/prioridade. Uma sonda falhada
conserva a baseline publicada. Nomes de tabelas/módulos e sintaxe válida não provam
todas as regras efetivas ou fluxos de autenticação. Não há reconciliação automática.

Relações After/Before/Wants/Requires/PartOf e Install são extraídas de fontes revistas
com evidência literal. Têm scope declared-source e effective=false: drop-ins,
geradores e estado efetivo podem acrescentar ou substituir relações. Specifiers
não resolvidos ficam separados; nunca se inventa uma unidade concreta.
