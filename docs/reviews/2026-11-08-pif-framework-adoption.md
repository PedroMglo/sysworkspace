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
