# PIF M1 — destino PostgreSQL próprio de investigação

Pedido do proprietário: implementar #21/#22 e promover capacidades M1, mantendo
a separação por projeto. Esta revisão autoriza exclusivamente o plano de destino
SHA256 8dadc6e9edd064d7873bf08fbd8d9330b303ba2551a0d1893b5b460d1e1e7020.
Fonte do operador: PIF develop commit assinado ee005cd8713ae04f10622173849aa672d19225ce.

No servidor existente pmglo-postgresql criar apenas database/schema trading_research
e roles pif_trading_research_migrator/writer/reader, sem adotar nomes existentes.
O plano privado fixa SHA da migration do consumidor e do ledger PIF. A migration
foi congelada após atualização explícita do cabeçalho batch append0.13; não é
EVENT. Dois objetos de domínio: context_observation e ingestion_receipt. PKs e
recibos preservam revisões/falhas; sem trades ou dados Home/Personal.

Aplicar DDL limitado e ledger public.pif_append_receipts por Atlas no novo destino.
Writer: SELECT/INSERT nestas duas tabelas e ledger, sem UPDATE/DELETE/DDL. Reader:
SELECT apenas nas duas tabelas de domínio. Revogar acesso PUBLIC ao novo destino.
Migrator é proprietário apenas deste destino e não entra nos workers. Novas três
folhas mTLS, CN igual à role, assinadas pela autoridade existente já confiada;
fingerprint CA 8d221b22b13ab6cb62bbc1aa924d488ee469efe99574ca5404f0949320b53307.
Não alterar CA, HBA, configuração do servidor, rede ou grants de outras aplicações.
Passwords/certificados/chaves permanecem locais,0600 e diretórios0700, sem Git.

Preparar env e mounts RO mínimos writer/reader; injeção no batch worker exige
plano separado de promoção PIF assinado que fixa os hashes desses ficheiros.
API e stream worker não recebem estas credenciais. Nenhum job sintético neste
destino de produção; conferir identidade/TLS/privilégios por metadata. Aceitação
com dados reais cabe às pipelines/outputs aprovados do consumidor após deploy.

Recuperação: journal/marker vinculam plano; nomes preexistentes recusados. Falha
parcial não autoriza takeover nem apagar roles/DB. Reexecutar apenas o mesmo
plano/credenciais preservadas; divergência exige revisão owner. Após escritas
reais, não restaurar ou eliminar este destino automaticamente. Antes de ativar
conexões, pode ficar provisionado sem exposição ao consumidor.

Fonte reproduzível: scripts/production_research_destination.py e migrations
versionadas PIF/consumidor, snapshots SHA no plano privado. Não copiar material
privado para sysworkspace. Testes dirigidos do operador e ledger nativo PASS.

## Correção de transporte do operador

O commit PIF assinado529336be76bec1f42711aa6f7b3b49d229465bad corrige apenas
a representação da DSN em URI para o Atlas, incluindo encoding seguro. O plano
8dadc6e9edd064d7873bf08fbd8d9330b303ba2551a0d1893b5b460d1e1e7020 mantém-se
exato. Primeira execução já criou o destino/roles próprios marcados pelo plano;
Atlas recusou keywordDSN antes de aplicar DDL. Autorizada continuação pelo mesmo
journal e material privado, sem recriar/adotar recursos alheios. Teste de
round-trip URI confirma encoding de espaços e caracteres reservados.
