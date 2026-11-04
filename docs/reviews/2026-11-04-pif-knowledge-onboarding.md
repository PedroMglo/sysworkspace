# PIF — injeção mínima Knowledge no worker, 04-11-2026

Estado: procedimento autorizado COORD008, preparado/gerador validado; esta review
não afirma aplicação. Evidência operacional fica nos recibos privados da PIF.
Commits/tags/push dos projetos continuam suspensos; exceção só para este registo
host focado, hooks/assinatura YubiKey ativos, sem merge.

## Âmbito e fontes

API/worker centrais corrigidos0.6.0 estão operacionais pelo procedimento/review
2026-11-04-pif-production.md, commit0045f99. Imagem permanece
sha256:a0ebf320b5fd385b5b8842fe3280806a6c8b7442dc064314b9ed5114aee5d888.
Sem rebuild, pull, migrações/DDL, segundo engine ou mudança de endpoint.

A Knowledge forneceu explicitamente dois bundles0600 no inbox0700 da PIF:
knowledge-pilot-v1 e knowledge-production-v1. A PIF não procurou outros ficheiros
privados. Incluem só conexões/refs, quatro valores por ambiente e duas identidades
writer mTLS de produção; nunca owner/migrator, adminPaperless ou chave de backup.

Projeto gere fontes e valores: scripts/knowledge_onboarding.py prepara diretório
.pif/production/knowledge, EnvFile0600 com nomes allowlisted, cópia mínima TLS0700/
0600 e o drop-in quadlet/pif-worker.container.d/20-knowledge.conf.
SHA256 do drop-in:1ab92525b613d3dd9ef6c3363932a58e03a303e27db420fd22bd32ddca4c4597.
Sem valores secretos neste Git; código/env/artefactos ficam na PIF.

## Efeito delimitado e reversível

Criar só o symlink .config/containers/systemd/pif-worker.container.d apontando
para o diretório preparado da PIF, recusando destino existente. daemon-reload e
restart apenas de pif-worker.service, depois de confirmar zero leases/jobs/SQL
em execução. API e conector tailnet continuam ativos/intactos.

O drop-in acrescenta unicamente:

* EnvironmentFile privado de conexões ao worker, sem o fornecer à API.
* Mount read-only :z do TLS novo/copiado da PIF para /run/knowledge/production/tls.
  Só relabela a cópia PIF, não os diretórios originais Knowledge ou SELinux global.
* Alias postgres.localhost:127.0.0.1 apenas no /etc/hosts do container worker,
  mantendo sslmode=verify-full/SNI do DSN fornecido. Sem /etc/hosts global.

Conserva UID10001/rootless/rootfsRO/caps0/NNP/cgroups/scratch e imagem revistos.
Sem VPN/firewall/Serve/grants/DNS global/globalOllama/serviços Knowledge alterados.
Preservar restantes reviews e workstation.py/network.py concorrentes.

## Verificação e recuperação

Gerador Quadlet rootless com diretório de preview já validou o drop-in, sem
exportar EnvFile/inspect integral. Depois da aplicação: estado/image ID, presença
dos nomes das variáveis só no worker, mounts TLSRO, resolução do alias e
conectividade mínima por credenciais entregues; nunca imprimir valores/token/DSN.

Identidades runner/verifier por projeto/ref são emitidas para ficheiros0600
apenas depois do worker pronto; runner sem pipelines:write/audit:read. Não inicia
jobs pessoais nesta intervenção. Piloto Knowledge é QA explícito, serial, uma
fonte visível por projeto, sem promover dados QA; produção só após piloto.

Falha: parar worker novo se necessário, preservar evidência, remover só o symlink
criado por esta operação, daemon-reload e restaurar o worker corrigido sem este
drop-in. Não ativar worker0.4/0.5 vulnerável, apagar dados, alterar grants ou fazer
downgrade/replay de SQLunknown. Revogar identidades emitidas se o handoff falhar.
