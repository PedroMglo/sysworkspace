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
mas não equivale a uma identidade piloto validada. Um container ou user namespace
por si só não demonstra isolamento da identidade Fedora real.

Para builds, preferir o runtime rootless do piloto (Podman ou Docker rootless
apenas se suportado pelo projeto). O owner define a imagem, dependências, GPU,
UID/subUID, storage, rede e mounts; não permitir privileged ou bind do socket
rootful. Testar com workload sintético, sem produção. Operações privilegiadas
deliberadas mantêm-se numa sessão separada do operador; não ampliar o perfil
piloto para solucionar incompatibilidades.

## Preflight passivo (sem sudo, sem daemon)

Este script autónomo tem apenas dependências da biblioteca padrão Python.
Não é novo gestor, launcher do agente, política de autenticação ou certificador;
não cria contas, ficheiros, serviços, contextos Docker ou alterações de ACL.
Não contacta o daemon nem lê os bytes do canário. Não usar uma credencial real.

1. Na identidade do operador, criar um ficheiro-canário regular sintético, com
   conteúdo inofensivo, que pertença ao operador. Escolher caminho absoluto
   sem symlinks e confirmar owner, permissões, ACL e proteção contra escrita/
   substituição pelo piloto em todos os diretórios ancestrais. Registar uma
   referência ao canário e a presença/estado dos sockets rootful na namespace
   do operador; guardar o recibo privado, fora do Git. Não divulgar caminhos,
   IDs pessoais ou conteúdo do canário.
2. Na sessão real do agente piloto (sem elevar), executar a partir do checkout:

   ```sh
   python3 -B scripts/check_agent_isolation.py --operator-canary /CAMINHO/ABSOLUTO/CANARIO
   ```

3. Interpretar o JSON (schema 1), separando findings e desconhecidos:

| Saída | `preflight` | Significado |
| --- | --- | --- |
| 0 | `no-current-findings` | Sem sinais de acesso nas observações suportadas; **não certifica isolamento**. |
| 1 | `attention` | Root real/efetivo/saved, grupo administrativo, socket convencional gravável, canário legível ou fixture inválida. Conserva desconhecidos. |
| 2 | `incomplete` | Sem findings mas pelo menos uma sonda ou fixture não verificável; argumentos inválidos também saem 2, sem JSON. |

`canary_state=not-readable-observed` exige ficheiro regular visível, owner
fora dos IDs do agente, ausência de acesso de leitura e escrita no ficheiro
e de escrita no diretório pai imediato. O operador continua responsável pela validação dos
ancestrais, ACL e identidade do ficheiro. Canário ausente, inacessível ou
encoberto pela namespace não é PASS: preserva estado desconhecido. Symlink,
ficheiro não regular, canário próprio/gravável ou diretório pai gravável são fixtures
inválidas. Não imprime o caminho do canário nem IDs pessoais. As duas
localizações convencionais do socket são observações por caminho; ausência,
metadados inválidos ou erro de permissão não provam inexistência do daemon.
O campo `isolation` é sempre `not-assessed`; `complete_in_supported_scope`
refere-se apenas à cobertura das sondas e exige uma fixture válida. Não confundir metadados/access com
prova efetiva de abertura, identidade futura ou connect ao socket.

## Prova e recuperação

- Com #98/#99 e #105 revistos, escolher janela autorizada e primeiro provar a
  política num guest descartável. Sem modificar a conta humana, Docker real,
  sudo/polkit, PAM, serviços, boot, firewall ou credenciais por omissão.
- Confirmar a identidade real do piloto (incluindo grupos herdados e IDs saved),
  isolamento do HOME, sockets/FDs herdados, capabilities, sudo/polkit e
  endpoints alternativos (incluindo rede e SSH). Não ler credenciais reais,
  enumerar tokens ou executar comandos administrativos para provar isolamento.
- Para o canário sintético existente e independentemente verificado, testar
  acesso negativo sem imprimir conteúdo. Se invisível, confrontar com a prova
  do operador para distinguir isolamento de fixture ausente. Se a sonda
  indicar acesso, abster-se de contactar o daemon e corrigir o piloto.
- Provar separadamente que o socket rootful conhecido é invisível/inacessível
  no contexto real. Preferir teste negativo contra socket sintético no guest;
  não acionar um socket de host que esteja por testar nem conectar ao daemon
  real se houver acesso possível. A confirmação física usa apenas uma sonda
  negativa aprovada, sem iniciar serviços, containers ou alterar configuração.
- Executar build rootless autorizado e um smoke test GPU se necessário, com
  workload sintético. Repetir depois de novo login; verificar que o operador e
  serviços partilhados não foram alterados. Conservar recibos privados com
  ambiente, revisão, resultados PASS/FAIL/UNKNOWN/NOT_RUN e limites.
- Rollback: desligar apenas o piloto, retirar exclusivamente credenciais e
  recursos piloto revistos, preservar Docker rootful, GPU, ambientes e dados do
  operador. Apagar artefactos só após inventário e autorização.

Estado: plano e preflight testável, **não aplicado** no Fedora. #33 só pode ser
fechado após a prova negativa e build positivo sob a identidade real, depois
de novo login. Não alterar grupos do utilizador atual nem daemon remotamente.
