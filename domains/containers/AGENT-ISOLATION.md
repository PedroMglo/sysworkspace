# Separação de agentes do Docker rootful (#33)

## Política e ensaio piloto

O Docker global permanece ao operador e aos serviços donos dos workloads. O
agente de desenvolvimento deve executar com uma identidade Unix distinta,
sem grupos docker/wheel/sudo/root, sem regras sudo/polkit de elevação, sem
credenciais do operador, sem mounts/socket Docker rootful e sem endpoints
Docker administrativos via rede. Não remover a conta humana do grupo Docker
nem reiniciar o daemon automaticamente. Não conceder ao agente um proxy
genérico do Docker, sudo, ou acesso SSH equivalente.

O operador deve primeiro inventariar apenas dependências e owners (GPU, builds,
contextos usados, bind mounts necessários) sem imprimir credenciais ou contextos
autenticados. Preparar um piloto separado, acesso apenas a checkout descartável
selecionado com permissão mínima, HOME próprio e sem o HOME do operador, agentes
SSH/GPG ou sockets herdados. Não copiar chaves, keyrings ou tokens existentes.
Um serviço/launcher próprio deve iniciar o agente na identidade piloto, não só
alterar DOCKER_HOST; não partilhar user session bus ou caminhos administrativos.
Rever regras de grupo, ACL, sudoers/polkit e endpoints remotos independentemente.
O sandbox descartável existente para testes continua útil para tarefas sem rede,
mas não equivale a uma identidade piloto validada.

Para builds, preferir o runtime rootless do piloto (Podman ou Docker rootless
apenas se suportado pelo projeto). O owner define a imagem, dependências, GPU,
UID/subUID, storage, rede e mounts; não permitir privileged ou bind do socket
rootful. Testar com workload sintético, sem produção. Operações privilegiadas
deliberadas mantêm-se numa sessão separada do operador; não ampliar o perfil
piloto para solucionar incompatibilidades.

## Prova e recuperação

1. O operador cria um canário inofensivo sob um diretório de teste só acessível
   ao operador e confirma existência, owner, mode e ACL. Não selecionar
   credenciais reais. Confirma a existência/estado do socket rootful no host.
2. Na sessão real do agente piloto (sem elevar), executar
   `python3 scripts/check_agent_isolation.py --operator-canary /CAMINHO/ABSOLUTO/CANARIO`.
   Só verifica IDs/grupos e metadados/permissões efetivas; não lê canário nem
   contacta daemon. Pass sem canário real ou socket de baseline não é prova.
3. Confirmar que o canário não pode ser lido, que o agente não herdou sockets/FDs,
   que não tem regras de elevação nem outros endpoints rootful, e que o teste
   negativo de consulta ao socket rootful devolve acesso negado ou invisível.
   Se a sondagem indicar acesso, abster-se de contactar o daemon e corrigir o
   isolamento. Não acionar um socket de host que esteja por testar.
4. Executar build rootless autorizado e um smoke test GPU se necessário. Repetir
   depois de novo login; verificar que o operador e serviços partilhados não
   foram alterados. Guardar somente resultados sanitizados PASS/FAIL/NOT_RUN.
5. Rollback: desligar apenas o piloto, retirar exclusivamente credenciais e
   recursos piloto revistos, preservar Docker rootful, GPU, ambientes e dados do
   operador. Apagar artefactos só após inventário e autorização.

Estado: plano e preflight testável, **não aplicado** no Fedora. #33 só pode ser
fechado após a prova negativa e build positivo sob a identidade real, depois
de novo login. Não alterar grupos do utilizador atual nem daemon remotamente.
