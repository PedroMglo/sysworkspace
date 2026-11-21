# PIF0.8.1 — correção streaming Drive, 09-11-2026

Âmbito autorizado: terminar intake real da pasta atribuída em produção. Sem Git
PIF, alterações de rede/GPU/PostgreSQL/ACL/workflows ou novo teste PDF/P2.

Incidente: primeira recolha030files, PDF17MB descarregava cerca20–30KB/s;
callback de autorização/heartbeat era invocado por pequeno bloco de rede e
abria múltiplas transações mTLS. Cancelado oficialmente antes de outbox/POST,
zero uploads Paperless. Não é falha de OCR nem timeout a aumentar.

Delta core0.8.1: streaming/checksum/limites por bloco preservados; controlo caro
a cada0.5s e imediato antes de novo pedido. HTTP inactivity timeout mantém10s,
sem relaxar escopos, tamanho, deadline ou revogação. SDK0.3.5 permanece byteigual.
36 testes dirigidos passaram, incluindo tiny chunks1MB/4096blocos com <=2checks,
cancelamento no intervalo e integridade/routing/archive. Operador promoção5PASS
incluindo perfis UI; evita duplicar mounts em patch e rebind apenas metadata.

## Planos imutáveis

DEV: 662e96f8b32388269b994786d13efccc97b694d09ba70bd1581ef2e46db0603d
PROD: 30192b277ecfc5986c781c099da5189ac389621c9206ad3a698f683b43d100e3

Core wheel4ffa00e2ababea99305793727a4d645c86b17fbb27d043911aa057a7397f2185
SDKfedcf3ed481fc73400c76463607199bf4eb8321fd9fee016221c8d1c343a6b11
Imagem0cb29ca79dd0665cb92158d105508cb32c288d0a3eaaf63ad9010311e22464de

pif-api.container SHA 399aee2210aa499d4911c58abc76c4b22bca94693460e424c44500e9f14b54cb

pif-worker.container SHA b63c309396504e3dec7fc921769a64cbeae84a7e156bcd7bd6669b5f49dbce9c

Operador promote_production.py SHA 3bc0a013c226f62e4bba203dab8b2de950e5c3c1ea1484dd0791d862f8fc4afb

## Aplicação/recuperação

Promover DEV primeiro, somente plano/pair0.8.1. Sem modelos/dados reais em DEV.
Depois janela curta PIF: zero jobs/SQL e interrupção coordenada do reconciler,
checkpoint oficial fresco+ACK cifra/offsite antes do swap. Sem nova adoção Atlas
ou migração; preservar sources/core0.8.0 e4rolesKG+6UI/archive/token values.
API+worker juntos, readiness/UI/recibos, retoma controller original pelo owner.
Não repetir a recolha cancelada por resubmit automático; operador reabre somente
a intenção native trigger terminal, conservando o histórico0POST. Fazer UMA
recolha final e verificar receipts/audit antes de ativar timer revisto10min.

Issuer mantém fonte d04356/mesma unit runtime080 compatível com estado; os novos
perfis ligam-se sempre ao deployment atual. Helpers/callback/backup intactos.
Antes de efeitos archive: rollback só imagens+metadata sob mesmo lock. Depois
de efeitos, preservar outbox/roots e reconciliar sem repetir POST/SQLunknown.
Base/dependências iguais às0.8.0,11HIGH conhecidos,0CRITICAL; scan da nova imagem
regista achados reais, sem alegação de scan limpo ou exceção ocultada.
