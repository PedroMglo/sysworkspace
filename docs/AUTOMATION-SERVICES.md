# n8n e Windmill pessoais

Instalação de 18/10/2026, preparada para possível integração futura com o fork
Coucou. As fontes, Compose, dependências, imagens e dados pertencem ao ambiente
`/home/pmglo/_projects/automation-stack`, gerido no seu próprio repositório Git.
Não são capturados como configuração HOME ou dependências globais em sysworkspace.

Foi reutilizado o servidor PostgreSQL pessoal existente `pmglo-postgresql`
(PostgreSQL 18/pgvector), também selecionado como external por `ai-local-stack`.
O container estava parado e foi iniciado. A sua fonte continua em
`~/.config/containers/Postgres/compose.yml`; dados e password administrativa
continuam privados nesse ambiente. Não foi criado outro servidor PostgreSQL.

O ambiente de automação declara as databases/roles `n8n` e `windmill`, credenciais
independentes e certificados cliente próprios emitidos pela CA já aceite pelo
servidor. Mantém HBA, TLS, secret administrativo e recursos `ai_local_*` existentes.
Os roles de login são não-superuser, sem CREATEDB/CREATEROLE. O Windmill requer os
roles NOLOGIN `windmill_user` e `windmill_admin` (este com BYPASSRLS), confinados
por ACL às suas databases e objetos.

| Interface local | Endereço |
| --- | --- |
| n8n | http://localhost:5678 |
| Windmill | http://localhost:8000 |

As portas estão publicadas apenas em 127.0.0.1. Os containers usam a política de
restart Docker `unless-stopped`; o daemon e as unidades systemd não foram alterados.
Não foram instalados RPM, pacotes npm globais ou ferramentas Python globais.

## Operação e recuperação

```sh
cd /home/pmglo/_projects/automation-stack
python3 manage.py status
python3 manage.py up
python3 verify.py
```

O README desse ambiente contém preparação TLS, provisionamento de databases,
imagens fixadas por digest, backup e renovação de certificados. O PostgreSQL deve
estar ativo antes dos serviços. `stop` para apenas a automação; não apaga volumes
nem para o PostgreSQL partilhado.

As credenciais de acesso n8n e Windmill pertencem às entradas já existentes no
KeePassXC. O n8n já estava configurado pelo utilizador. O login Windmill e uma
tarefa Python foram validados com a entrada KeePass existente, usada apenas em
memória, sem alterar o cofre. A conta de bootstrap da instalação foi desativada
e o ficheiro local com as suas credenciais foi eliminado.

O verificador nunca gera passwords, cria contas ou muda autenticação. O teste
Windmill autenticado é opcional (`python3 verify.py --windmill-job`), com entrada
interativa das credenciais existentes, sem as guardar. Os secrets técnicos dos
containers e as chaves de encriptação/TLS permanecem no respetivo ambiente;
não são as credenciais das contas web. Não versionar passwords, certificados
privados ou tokens das aplicações.

O worker Windmill usa UID 1000 sem Docker socket ou modo privilegiado. Neste
perfil pessoal, executar apenas código de confiança: o sandbox NSJAIL e o
isolamento PID interno não estão ativos. Funcionalidades que criam databases
adicionais exigem configuração própria. O Coucou permanece por integrar através
das APIs/tokens das aplicações, quando for definido o caso de uso.

Verificação realizada: prontidão dos serviços, workflow manual n8n e tarefa
Python Windmill com resultado 42, persistência em PostgreSQL, sessões TLSv1.3 com
identidades separadas e isolamento de CONNECT entre databases.

Referências oficiais: [n8n com Docker](https://docs.n8n.io/hosting/installation/docker/)
e [Windmill self-host](https://www.windmill.dev/docs/advanced/self_host).

## Recursos e preparação para utilização

O perfil revisto está nas fontes do ambiente e em `automation-stack/OPERATIONS.md`.
Teto somado dos sete containers: 3,85 CPUs e 4032 MiB de RAM, sem swap adicional,
com processos limitados e prioridade de CPU baixa. A medição inicial após o ajuste
foi cerca de 600 MiB em repouso estabilizado. O PostgreSQL partilhado mantém os seus limites
prévios de 2,5 CPUs/3 GiB e não foi reiniciado.

n8n: duas execuções de produção e uma tarefa por runner JS/Python; Windmill:
um worker geral e um ligeiro SQL/TypeScript, cada um com uma tarefa simultânea.
Pools de ligações reduzidos, limites apenas nos roles n8n/Windmill e timeouts
de locks/transações ociosas. Não foram alterados recursos dos outros projetos.

Logs Docker com rotação 3 × 5 MiB por container; event logs n8n limitados e
histórico até 14 dias/2000 execuções. Windmill com defaults de 14 dias para jobs
e auditoria e 3 dias para logs de serviço. Caches são mantidos para reutilização;
o diagnóstico avisa sobre crescimento, sem apagar dados nem instalar um daemon.

`manage.py up` recusa ultrapassar o orçamento de 4 CPUs/4 GiB.
`manage.py doctor` verifica os limites aplicados, saúde, workers, sessões e disco.
Os testes de rotina usam CLI e métricas, sem login web. Os testes autenticados
dos executores ficam para execução manual pelo utilizador. Os assistentes não
devem abrir, consultar ou copiar entradas do KeePass.
