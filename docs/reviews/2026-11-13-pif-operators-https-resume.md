# PIF0112 — revisão operacional da retoma HTTPS

13-11-2026. Código de projeto preparado e testado, não publicar main sem os
commits/CI dirigidos abaixo. Core/SDK/imagem/tag permanecem imutáveis0112.
Complementa e4453ae61af31874abe68f96c938e811c8e37f85 e plano
55d30a783294298818c3d515a9cc90d3188ad483b759583d584ec7eb3c8e1347.

Runtime0112 realmente ativo: schema9, API/batch/streamworker/streamcontroller/
graphcontroller, tailnetpreservada, image5eea2f71c446673b55711cb31e4013d3495b617328ac518485dd7e3696783dd1.
A segunda espera de maintenance.resume ainda usava HTTPloopback, recusado403.
O owner recuperou pelo endpointHTTPSaprovado/TLSnormal sob MESMOoperations.lock/
owner: verificou5imagens/effectivegraceful/readiness real e abriu admission pela
CLI oficial. SessãoRESUMED, scopedchecksPASS e consumidor retomado. Não se
atribui sucesso ao apply que parou; journal mantém recovery explícito.

Corrigir UMA linha: production_maintenance.resume lê endpoint de deployment-
receipt em vez de127.0.0.1. SHA final do helper
 a09fced24b5ca767847c9ee5b27d10029df5e053f9b5d38ba1b97fbbb6299833.
Sem headers forjados/sslmode relaxado, novos scopes/tokens/refs, migrations/DDL,
paragens/restarts, checkpoints/PDF/Drive/GPU ou novo callback. Prova dirigida:
82testes PASS5.66s; regressão fixa origemHTTPS e conserva latch fechado na falha.
Prova nativeHTTPS real já ocorreu durante recuperação; não repetir captura.

Revisão operacional Git própria, componente separado do corewheel. Exigir CI
operator-quality da revisão assinada, verificando que só mudaram helper/teste,
workflows de prova e guias e que core/SDK/contratos/migrações/dependências/PGtests
são byte-idênticos ao source b56ad288cba98942816c46189e0aec75951a4b51,
cujo CI43489904864 passou814offline/97PG/108installed/5supervision. Não repetir a
bateriaPG sem alteração desses inputs. Se algum input protegido mudou, esta
review não autoriza reutilizar a prova. O CI amplo redundante pode ser cancelado
apenas após a classificação e execução dirigida; não o chamar verde.

Main parte da tagv0.11.2, com overlay EXPLÍCITO de operador/produção-CI por blobs
Git revistos e hashes selados. operator_overlay no recibo identifica commit/CI/
base/files; produção-CI verifica sucesso tanto do corebase como da revisãoops.
Não mover tags, alterar wheels/assets publicados nem instalar pacotes por job.
Source do workflowprod overlay SHA6510628d59483bda3ab9935bd0bbcfc1ca55643f4ff7368743ee87738d643f97.
Guardar prova da revisão e atualizar guias/manifeso; consumidores devem rever
novo SHA do helper antes da adoção dos pins. Callbackknowledge.daily@1 imutável.

Até finalizar os helpers, ownerpif0112_operator_finalize detém hold oficial de
operadores (pilot-hold; não GPU/não budgetP2): impede backup/rotação concorrentes,
sem fechar API ou parar jobs normais. Timers PIF antesativos aguardam. Após blobs
main conferidos +ACKpins, libertar MESMOhold pelo CLI e restaurar apenas estados
anteriores dos dois timers. Não deixar hold implícito nem declarar fecho antes.
Nenhum token emitido/revogado; preservar4ROroleparents e rawvalues. Sem alterações
VPN/firewall/Serve/GPU/serviçosalheios/Lua/Coucou/stagingconcorrente. Esta review
regista o procedimento da integração; código/ambientes continuam no repoPIF.
