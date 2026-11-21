# PIF — runtime de desenvolvimento independente, 2026-11-07

Estado: integração revista para aplicação no âmbito PIF autorizado pelo owner.
Commits/tags/push PIF continuam suspensos. Esta exceção é só o commit focado
sysworkspace da integração de arranque. Hooks/assinatura YubiKey mantidos.

## Âmbito e fronteiras

Projeto /home/pmglo/_projects/personal-ingestion-framework-v0.2.
Quatro symlinks novos em ~/.config/containers/systemd apontam para as fontes
privadas .pif/development/quadlet/ do projeto: pif-dev-postgres.container,
pif-dev-api.container, pif-dev-worker.container, pif-dev-scratch.volume.
As fontes/lockfiles/imagens/dados pertencem ao projeto, não são capturados aqui.
Não substituir quaisquer entradas alheias. daemon-reload e start apenas das
três units pif-dev-{postgres,api,worker}.service; WantedBy=default.target dá
persistência pelo Quadlet. Linger existente não é alterado.

PostgreSQL novo rootless 127.0.0.1:55433, ingestion_control_dev, storage próprio
persistente; bootstrap limitado a este container. Roles migrator/runtime novas,
sem superuser/createdb/createrole/bypassrls. Bootstrap superuser só deste servidor
dev isolado; o worker/API recebem apenas runtime. Sete migrações e preflight da
role mínima já passaram. TLS dev desativado explicitamente no loopback; isto não
substitui nem certifica mTLS de produção5432. API127.0.0.1:8766 com Bearer; sem
Serve/Tailscale novo nem publicação pública. Worker só quatro secret refs QA
explicitamente entregues, sem secrets/conexões reais ou TLS de produção.
Novo estado/registry/datasets e volume scratch separados. Sem cópia de datasets,
gerações, filas ou identidades de produção. Nenhum job real é submetido aqui.

Imagem app imutável sha256:7cf762c44959354e0cd5c75ad58f8ddc5f4eb4c89b9ed3a3cf3cb1b53f473062,
core0.6.1 04677c40b1d010894f5066ef733e1b577bf0c975f2a308e1ba82f771ebfcb6d6,
SDK0.3.4 56ce4af7894726dc3c7279b6488a857b84946944a2452e15826bdba8c6ee5f1f.
Imagem PostgreSQL importada só como artefacto, sem dados, da cache Docker:
manifest00ba258a66dac104fd5171074a0084462a64a1369d8513f3d0a634e2f24d15bc,
configIDbe2dedd215733ac25f6d3d2413f5f579f35c82bd659e09ef47fc0f2a4bada0eb.
User keep-id, readonly root, NNP/capsdrop e cgroups limitados. Stop gracioso sem
rm-f. GPU11435 é recurso Knowledge partilhado; a separação control/data não
promete uma segunda GPU nem permite alterar globalOllama.

## Aplicação e recuperação

Conferir hashes/preparation.json/instância própria e portas livres. O container
PG transitório criado apenas para bootstrap é parado/removido sem apagar bind
data, antes de a unit dev assumir o mesmo nome. Symlinks exclusivos; conferir
readiness, versão, role mínima e ausência de mounts produção; zero jobs/SQL.
Não parar/reiniciar API/worker/tailnet de produção. Não alterar VPN/firewall,
SELinux global, Serve/grants, workloads Knowledge, daemon Docker ou drivers.
Rollback: stop apenas três units dev, remover só quatro symlinks próprios,
daemon-reload; preservar pgdata, credenciais e journals do projeto. Não executar
down-v/rm recursivo. Reativar pelo mesmo preview após corrigir a causa.

Provas:6testes dirigidos de configuração/separação passaram; gerador Quadlet
--user --dryrun passou. Empacotamento nativo da imagem e contexto default deny
com quatro ficheiros passaram, sem rede/GPU/inferência. Scan da candidata é
registado no projeto separadamente; esta integração dev não declara aprovação
prod nem scan limpo. Produção0.6.0 continua inalterada.

## Fontes revistas SHA256

| Ficheiro | SHA-256 |
| --- | --- |
| scripts/development_environment.py | 16accb878338103ed753a2e0d27342511191927d80f4d23b14b22164cb54c33a |
| deploy/pif-dev-postgres.container.example | 541dc03424ece71bd968b593f022da5693b997d0d69afdd813cc227a7008738b |
| deploy/pif-dev-api.container.example | f0c00d66a07ab8215f128fcc004e4e459df604673ba0899bf872cbab93f12cae |
| deploy/pif-dev-worker.container.example | dcd457fe3488f9d22bf558d96f20b1e291c719330943b7e905f61f72a2354faa |
| deploy/pif-dev-scratch.volume.example | 080fc1f062d78f543a58ff5576378b21f2e84e46ca59ada413fc578202377e39 |

## Preview privado renderizado SHA256

| Ficheiro | SHA-256 |
| --- | --- |
| pif-dev-api.container | 53700e4d97a9e8db940b7635c6f564fde8527be963ed96c2d0dcf49cf8147dd1 |
| pif-dev-postgres.container | 58ddb8078add44b6e093767c515dcfd3f3deaeb72dafd7296bb7efdf1086cf72 |
| pif-dev-scratch.volume | 080fc1f062d78f543a58ff5576378b21f2e84e46ca59ada413fc578202377e39 |
| pif-dev-worker.container | 505d2ab7e00050145ee52d32f379c2d0fac58ae69396addebbbd065c3ebf7101 |

Scan novo com DB pública atualizada07-11: 14CVEsHIGH/CRITICAL distintos, 51ocorrênciasHIGH e 0CRITICAL; zero PythonHIGH/CRITICAL. Não coberto automaticamente pela aceitação anterior9HIGH. Ambiente dev isolado; promoção prod bloqueada até revisão/mitigação do delta.
