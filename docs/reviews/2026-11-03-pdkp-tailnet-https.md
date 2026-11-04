# Knowledge Platform — três listeners HTTPS privados

Autorização explícita do proprietário em2026-11-03:8444→Paperless18080,
8445→API18081 e8446→MCP18082, com Tailscale Serve no nó atual. Nunca Funnel.
Login/Bearer mantidos, PostgreSQL/broker/workers não publicados. Não alterar
Proton VPN, firewall, ACL globais ou outros listeners.

Antes: guardar Serve/Funnel e configuração de projeto em ficheiros privados,
recusar colisões e alterações concorrentes. Aplicar apenas:

```sh
tailscale serve --bg --https=8444 http://127.0.0.1:18080
tailscale serve --bg --https=8445 http://127.0.0.1:18081
tailscale serve --bg --https=8446 http://127.0.0.1:18082
```

URLs/CSRF/origens exatas e endpoints privados ficam no projeto Knowledge, não
neste documento. Validar TLS normal, autenticação, MCP e negações. Teste local
não substitui prova entre dispositivos. Rollback remove apenas cada listener
desta tarefa com tailscale serve --https=PORTA off, após conferir o target,
e repõe apenas os ficheiros anteriores do projeto. Nunca reset global.

Fonte de execução: scripts/apply_private_access.py no projeto Knowledge;
journal privado em local/production/private-access-candidate-20261103/application.
Commits suspensos por ordem do proprietário; hooks/assinatura preservados.

Estado inicial: preparado; resultados abaixo.

Resultado: falha, rollback limitado aos listeners/ficheiros desta tarefa. Diagnóstico privado no projeto.

Retoma autorizada pelo proprietário: autenticação gráfica nativa para executar apenas os três comandos Serve, sem conceder operator global.

Resultado: falha, rollback limitado aos listeners/ficheiros desta tarefa. Diagnóstico privado no projeto.

Retoma autorizada pelo proprietário: autenticação gráfica nativa para executar apenas os três comandos Serve, sem conceder operator global.

Resultado: falha, rollback limitado aos listeners/ficheiros desta tarefa. Diagnóstico privado no projeto.

Retoma autorizada pelo proprietário: autenticação gráfica nativa para executar apenas os três comandos Serve, sem conceder operator global.

Resultado: PASS no teste HTTPS do próprio anfitrião, REST/MCP autenticados e negações; teste entre dispositivos NOT_RUN. Configuração alheia preservada. Sem Funnel/commits.

## Confirmação final de aplicação — 2026-11-03

O proprietário aplicou os três comandos no terminal com o mecanismo askpass
já existente. O daemon confirmou HTTPS e os três targets exatos. A plataforma
adotou apenas esses listeners, aplicou URLs/CSRF/hosts/origens e recriou os
containers para atualizar os mounts. TLS normal, login, Bearer REST/MCP, nove
ferramentas e recusa entre domínios passaram. O proprietário confirmou também
login Paperless noutro dispositivo autorizado da tailnet. API/MCP nesse
segundo dispositivo e negação por ACL tailnet não foram ensaiados.

Não houve Funnel, operator global, alteração Proton/firewall/PAM ou listeners
alheios. Sudo normal usa sudo-yubikey; o fallback askpass sudo-password já
existia. Nenhuma configuração de autenticação foi alterada nesta tarefa.
Commits continuam suspensos por ordem expressa, sem desativar hooks/assinatura.


## Fecho autorizado em2026-11-04

A autorização atual «autorizo tudo ate à produção!» permite concluir o registo
focado desta integração. Os três listeners já aplicados não foram alterados
novamente; login remoto Paperless permanece a prova humana recebida. Não foram
aplicadas alterações adicionais de rede, VPN, firewall ou autenticação.
Os commits de código dos projetos e push continuam suspensos; esta exceção
cobre apenas o registo sysworkspace necessário, com assinatura/hook normais.
