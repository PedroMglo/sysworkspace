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

## Contratos e propriedade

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
Um tipo gerido sem verificador implementado (por exemplo tooling) devolve
unknown quando consultado explicitamente; não aparece como limpo.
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
