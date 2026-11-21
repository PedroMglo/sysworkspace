# PIF0.8.3 — adoção sem upload, revisão final da mesma janela

Substitui SOMENTE a candidata0.8.2, que não foi aplicada na produção.0.8.2 é
preservada por hash. Produção ainda0.8.1, quiescida no ownerpif082_20261109.
O checkpoint oficial5a9a8dac/cifraACK516b é o MESMO desta janela fresca: comparação
REPEATABLE READ READ ONLY de todas as tabelas lógicas com o manifesto cifrado
confirmou igualdade total, excluindo identidades como no backup. Nenhuma
política/pipeline foi registada ou serviço trocado desde a captura. Não repetir
captura/offsite ou reutilizar pausas anteriores: manter sessão atual/mesmoowner.

Delta necessário para cumprir autorização sem reimportar: além de reconciliar
Taskfailure17 semreupload, para18/19 a PIF reconhece SHA aprovado ANTES de POST.
Intenção adopting durável antes dos GETs, sem tarefa fictícia(task_id=null,
not_submitted). Recibo distinto, criação original evidência histórica só.
Perda de resposta metadata retoma porGET, nuncaPOST. Aprovação/ACL atuais,
revogação/catalog/leases preservados.87testes afetados e7operador já incluídos,
Ruff/mypy PASS; novos0POST/0PATCH/readloss/backupadoption reais em SQLite/ASGI.
Sem novo efeito Paperless/ACL/DDL/modelo nesta revisão. Scope humano é EXATAMENTE
o autorizado no plano704e22 e aplicaçãoDMLjáverificada, sem novos pedidos.

## Hashes finais aplicáveis (os valores0.8.2 abaixo são só histórico)

DEVplan SHA 033f8d7267c477da06127d2f68d537450a75dbfcd63d90d254e3868e705713a2
PRODplan SHA 118b2295e3314bde860c47c9d87c8619752b668eef91e4c7cbf5778d1ff4bc98
personal_ingestion_framework-0.8.3-py3-none-any.whl SHA 6489a8de50522cc13343188725c7eac0afe9060b443e522057e8cfa4a158e04f
pif_sdk-0.3.5-py3-none-any.whl SHA fedcf3ed481fc73400c76463607199bf4eb8321fd9fee016221c8d1c343a6b11
Imagem99fe0fe2ac1d878f9acc7343392a53a6492a6203e7f3c431dae2c1556d6623d5
Timer service FINAL SHA 4030fce598c74af1d0014a1ed11b4e000920fa921b5801ffcc287447e6055f06
Operador FINAL SHA 897f55959aa227341776890e009c53269df85fbe095f0e8afce31b1f88750d6b

AplicarDEV083/planofinal primeiro, depoisregistometadadospolítica/fila2sobmesmaQUIESCED eimagem083conjunta,tokenvaluespreservados. Hostreviewassinadadeveconterosplanosacima.0.8.2NÃOéimagemativa. Todososlimites/rede/recuperação/risco11HIGHiguaisdarevisãoabaixomantêm-se.

## Âmbito aprovado e mecanismo original

# PIF0.8.2 — adoção explícita de documentos existentes,09-11-2026

O owner autorizou literalmente «Autorizo este âmbito exato» para o plano domínio
704e223ef22b78e49c18d60920a94ea1a5f5711f37b0cabc29ae861e9dae8dcb:
seis grants objeto view/change publisher13 só nos roots17/18/19 e tagRever4 só19;
owner/resto tags/leitor6 preservados, sem KBopt-in/purge/restore/reimportação.
O owner Knowledge aplicou/verificou só esse DML; nenhum DDL ou segredo entregue.
O producer não altera ACL por este rollout. Novos uploads já autorizados na raiz
Drive mantêm review/restricted e v2finalização nativa por objeto.

## Correção e contrato

Paperless duplicate_in_trash é agregado sobre matches, não trash state do root
selecionado. Root17 é ATIVO/real/hash igual. Run081falhou após3arquivos novos;
sem reenvio, outbox preservado.0.8.2 reconcilia a tarefa própria já falhada por
GET e reutiliza SOMENTE roots/hashes/ACL aprovados em política local imutável,
pinned em pipeline revision2. Aprovação é vinculada a source/destination refs,
hashes de conexão, projeto/pipeline/target e identidade publisher. Conexões e
grants dos tokens PIF continuam iguais, incluindo6UI/archive+4Knowledge.

Política não é configuração inline do cliente. Revogação e alterações são
verificadas pelo worker em cada checkpoint; HTTP não executa extração. O destino
físico e assignment não mudam. Receipt archive_adopted/pif/archive-adoption/v1
declara operationadopt_existing, taskfailure preservada, originalcreationtask
como evidência histórica do owner. Não fabricar upload/tasksuccess ou OCR novo.
Nenhuma escrita Paperless no ramo de adoção, GETs de metadata apenas.

78testes dirigidos PASS (conector/archive/routing/negativas/revogação/SDK.audit),
7do operador de tradução de aprovação preservandoleitor6, Ruff/mypy dos4módulos
alterados e schemas sincronizados PASS. Não repetir PDF83p/P2/GPU/backups aceites.

## Artefactos e planos

DEVplan SHA 3d3def79b8ddb3a04f0d045051f880ddc945161e014999d84d600b7b0e683fb3
PRODplan SHA 6d0bdcdd407a892c8d8eb4de1118992bc7501a932818ed2e358eae1c592ba6f7
personal_ingestion_framework-0.8.2-py3-none-any.whl SHA 71ea9161b626429e712339721d02e956f7145bb914b4a318ad1f673a39eee901
pif_sdk-0.3.5-py3-none-any.whl SHA fedcf3ed481fc73400c76463607199bf4eb8321fd9fee016221c8d1c343a6b11
Imagem d076abbe365999cc182c9d5fdcba7498da3bb99a4c225fbb4be259ae74e6b1d0
Registo revisão/contratos metadata-only manifesto SHA fcbf50870c94db30b40226634d6a2bab898ea05a68903002c0fe4044d465f52a
Operador production_archive_adoption.py SHA 897f55959aa227341776890e009c53269df85fbe095f0e8afce31b1f88750d6b
Timer service SHA 921b18944b411067db797312ec64db6883888ff4a2e8c1808511d65d302c6c9b
Timer SHA f66b20e91fa61c06fe1a7bd94b5d56e4f49a4549c8f5dda66e058349b1c7ead2

## Integração limitada e sequência

DEV primeiro, mesmo imagepair/hash, sem modelo/upload live. Depois convocação
fresca ownerpif082_20261109: pausa só reconciler pelo seu owner, quiesce nativo
PIF/drenagem0jobsSQL, UMcheckpointoficial novo e ACK cifra/offsite antes do swap.
Registar política+pipeline2 pelo operador nativo sob MESMOlock/QUIESCED, sem
criar conexões/roles, e desativar revision1 mantendo histórico. Troca API/worker
conjunta; readiness/UI/metadata dos perfis sem rotação/reemissão. Retoma controller
original pela Knowledge e libertação do lock. Só depois novo scan explícito;
reconcilia oldintent e3efeitos confirmados, não repete uploads/OCR dessesarquivos.

Timer10min (mesmo timer source) é ativado só após scan completo/recibos/auditoria.
Nova source do service aponta runtime082/pipeline2 e journal UI da revision2;
mesmo principal/backend, chave60s/backpressure. Verificar/instalar apenas2symlinks
próprios; nada em rede/VPN/Serve/grants/firewall/GPU/serviços globais.

Antes de novos efeitos, rollback fontes+metadata/policyactive/pipelinestate sob
lock; não desfazer ACL domínio automaticamente. Após adoção/efeitos, conservar
outbox/receipts e usar runtime0.8.2, sem replay ou restauração cega pré-swap.
Backup/maintenance/callback/issuerSources preservados, estado e credenciais dev
separados de produção. Sem nova migração/Atlas/DDL nesta troca.

Scan nova imagem/baseadvisory09Nov:11HIGH/47ocorrências,0CRITICAL, mesmosfindings;
sem dependências novas, não é scan limpo.0.8.0/0.8.1/SDK035anteriores imutáveis.
Commits/tags/push PIF continuam held. Este commit só regista integraçãohost e
preserva trabalho Lua/Coucou/workstation/network concorrente.
