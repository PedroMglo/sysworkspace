# PIF — adoção da política global e dev0.6.2, 08-11-2026

Âmbito aprovado pelo proprietário: PIF como framework de extração/ingestão,
pipelines genéricas reutilizadas e evolução da plataforma para necessidades
novas; desenvolvimento isolado e três horas para análise integral. Commits dos
projetos continuam suspensos. Este commit é só integração host/preferências.
Não alterar workstation.py/network.py, reviews alheias, VPN/firewall/Serve/grants,
GPU/globalOllama, serviços Knowledge ou configuração de produção PIF.

## Preferência global Codex

Acrescentar bloco PIF à fonte domains/automation/home/.codex/AGENTS.md, preservando
todas as instruções existentes. Nova fonte context/pif.md, declarada no manifesto
HOME, para ~/.codex/context/pif.md. Aplicar APENAS esses dois targets pelo gestor
manage.py plan/apply --target, com backup/journal nativos. Sem config.toml,
override, credenciais ou captura recursiva. Manter os aliases já declarados no
manifesto; não aplicar outros targets/assistentes nesta operação.
A descoberta global ~/.codex/AGENTS.md foi confirmada na documentação oficial
https://learn.chatgpt.com/docs/agent-configuration/agents-md . Não existe override
global no preflight. Novas sessões carregam a regra; as abertas precisam de a ler.
A preferência não aumenta autorização para dados/produção/Git e não transforma
leitura de código/instruções em ingestão documental.

## Promoção DEV apenas

Plano PIF privado .pif/development/upgrades/0.6.2/plan.json, SHA256:
1d6532d053a369ca50e60ca477c857ffd5fa664e02cb56d795ba6c271208d1a6

Core0.6.2 wheel32561a35283648fc494923332ab0603b172a34ca252c18fa57e87c4878f831bf,
SDK0.3.4 preservado56ce4af7894726dc3c7279b6488a857b84946944a2452e15826bdba8c6ee5f1f,
imagemc2e842a8766f6caf78ec07ed097d50c432c8f91618d51773b62c6a68c76304ba.
Manter endpoint dev8766/control55433/storage/roles/instância anteriores. Snapshot
dos quatro Quadlets antes de alterar; mesmo symlink próprio, troca de imagem
API+worker em conjunto, entrada .pif/development/incoming montada readonly em
/imports/development só no worker. Diretório do projeto para testes sintéticos;
nenhuma drive/fonte real escolhida ou permissões alteradas. PostgreSQL dev e
volume scratch não são reiniciados. Nenhuma migração ou DDL novo.

Operador scripts/upgrade_development.py plan/apply usa lock dev e exige este
commit assinado contendo SHA do plano. Recusa pendências/fontes concorrentes;
fecha API e verifica novamente antes de parar worker. Persiste preimagens, usa
replace atómico de fontes e retoma. Falha com zero pendências restaura fontes/
metadata antigas; trabalho admitido impede um rollback que mate jobs. Crash
abrupto exige recuperação por journal/preimagens, não apagar locks ou dados.
Serviços envolvidos só pif-dev-api/pif-dev-worker; produção0.6.0 preservada.

Provas: novo conector/trigger/CLI/API/SDK/PG reais, partial/deferred e retração;
wheel instalado, imports fora do checkout,2casos/12,71s. Quatro testes dirigidos
do operador passaram, incluindo corrida de admissão e falha da nova unit.
Packaging/contexto nativo passou com quatro ficheiros e sem segredos; scanner
com DB07-11, após patches apt/zlib:11CVEsHIGH distintos/47ocorrências,0CRITICAL e
0PythonHIGH. Não é scan limpo; nove já conhecidos e dois SQLite novos mitigados
pela ausência do percurso em produçãoPG/changesets/FTS5; ver SECURITY_REVIEW_0_6_2.
Esta revisão DEV não declara promoção/aceitação de produção. Modelos/GPU não
foram invocados e recursos Knowledge não foram alterados.

Rollback global: manage.py rollback do journal dos dois targets, preservando
outros ficheiros. Rollback dev: zero pendências, parar só API/worker dev, restaurar
os quatro preimages do plano e metadata anterior, daemon-reload/start e health;
sem apagar PG/data/identidades/datasets. Preservar estado experimental.

## Fontes revistas

| Ficheiro | SHA-256 |
| --- | --- |
| scripts/development_environment.py | e236c5be275f44c8d2aca8b3aefb0b682a260ea49f81f1fe9ba7a8f1770db62a |
| scripts/upgrade_development.py | 915653c252df71afac1bac6b4b641ae45f319c77decdb47281bf82918d064797 |
| deploy/pif-dev-worker.container.example | e879d049a534312c2acc0c868b473e66c009629fdb61e540d55af2e98143a918 |

Delta antes da aplicação dev: readiness espera até15s por bind/HTTP200, mantendo timeout de request2s, sem proxies/redirects. Teste dirigido cobre ConnectError transitório e deadline;1passed. Não muda plano, imagem, migração ou units.

## Fecho DEV0.7.0 — budgets, progresso e checkpoints

Autorização explícita do proprietário08-11, implementação e promoção P1/P2/P3.
Aplicar só API/worker DEV pelo operador existente, mantendo prod0.6.0 e suas units.
Plano privado .pif/development/upgrades/0.7.0/plan.json SHA256:
d70c9b830d167cae8bcccd2c9ad4a42b34c96c03b8d532b4c848b36b9ed91dbf

Core0.7.0 e0bbed9ac4dbeda2c1654946ac5efb23c8843ec433d15ef476c7dcd5575fa398;
SDK0.3.4 preservado56ce4af7894726dc3c7279b6488a857b84946944a2452e15826bdba8c6ee5f1f;
imagem88ad9d202df504e9a8ea07508989fde2ee6977bb17b5a8130a89d43b0f2274db.

Delta de integração: worker recebe PIF_INFERENCE_LOCK_DIR=/run/pif-inference e
mount rw,z do diretório privado PIF .pif/inference-admission, só locks/guardas de
admissão GPU. Não partilha control/datasets/credenciais dev/prod. Os workers que
participem devem montar o mesmo diretório; não cerca outros clientes GPU.
Nenhuma alteração de firewall/VPN/Serve/grants/Ollama/GPU, nenhum modelo invocado.
PGdev/scratch não reiniciam; schema7 sem DDL/migração. Recusa pendências e
drift, conserva preimages/metadata, fecha API e troca conjuntamente API/worker.
Rollback anterior com zero pendências; nunca executar jobs0.7 com worker0.6.
Commits/tags/push PIF continuam suspensos; este é só o registo host exigido.

Provas: wheel instalado19passed/8,11s, com imports do runtime0.7, testes novos
de checkpoint/UNKNOWN/cancel/tempo GPU, PGdescartável e backup/restauro nativo;
API/SDK034 coerentes. Guardas/upgrade DEV13passed/0,74s. Packaging/contexto
passou com quatro ficheiros. Scanner local:11HIGH/47ocorrências,0CRITICAL,
mesmos achados da0.6.2, sem alegar scan limpo ou aprovação nova de risco prod.
Não repetir P2 nem o run f1cancelado. Ensaio83p ficará a cargo do consumidor.

| Fonte PIF | SHA-256 |
| --- | --- |
| scripts/development_environment.py | 929573fa35dbc53707a3089c0035b2662121f4b73bc1d8f53abb8d43235aefbf |
| scripts/upgrade_development.py | 87c44ecc2224839584f656348c69e64f40b9020495abe16e4c8acde301f7c768 |
| deploy/pif-dev-worker.container.example | 0fc3bbc0172d78341849ff815748a1096d0202832b924c986ceb2a725a92ed6e |
