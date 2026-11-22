# PIF0120 — revisão da janela com consumidores já ausentes

Complemento que substitui apenas a coordenação de backup da review0ddbe9a.
Mesmo plano imutável1a93f17f2df27cf7d994ad4ab82fa2bba65fbdc839848627ab4093583109d7cb,
ownerpif0120_20261122, CI45040636934, tagv0.12.0 assinada e bundle/handoff conferidos.
Sem mudanças de fonte/runtime, schema, grants ou imagem relativamente à review.

Observação antes de qualquer pausa: dockerinspect dos containers exatos
pdkp-production-{reconciler,paperless,api,mcp}-1 devolve no-such-object para todos.
Nenhum deles foi parado, removido ou recriado nesta tarefa. A ausência é anterior
à janela; não se pode afirmar retoma nem backup coordenado desses workloads.
Produção PIF mantém5unitsactive e zero runs/SQLpendentes. O callback Knowledge
fica preservado, mas não será executado contra workloads inexistentes. A PIF
não recebeu nem copiou chaves/configurações/credenciais de consumidores.

Procedimento revisto: mesmo operations.lock/owner, quiesce e checkpoint oficiais
PIF. Este backup inclui catálogo/registry/ledger/artefactos PIF e continua a excluir
media/bases dos consumidores, conforme o contrato. Será UMcheckpointnovo.
Cifra local pelo GnuPG2.4.9 já instalado, sem instalação/configuração global:
--no-options --homedir DIRETORIO_PRIVADO_DO_PROJETO --batch --no-tty
--pinentry-mode loopback --passphrase-file FICHEIRO_PRIVADO_PIF
--cipher-algo AES256 --s2k-digest-algo SHA512 --compress-algo none
--force-aead --aead-algo OCB --output NOVO_ARQUIVO.gpg --symmetric CHECKPOINT.
A passphrase é nova, aleatória256bits, exclusiva da PIF, criada0600/owneronly em
.pif/production/secrets/checkpoint-local.passphrase e nunca impressa/exportada.
HomedirGPG fica em .pif/production/operations/checkpoint-gnupg,0700.
Não reutiliza chave Knowledge, credencial control ou dados de outra aplicação.

Conferir decrypt com o mesmo GnuPG/--passphrase-file para scratch privado, exit0 e
SHA256 do plaintext igual ao checkpoint oficial. Apagar só esse scratch; manter
o checkpoint0400, cipher0600, chave local0600 e recibo com hashes independentes.
Fixture sintética passou roundtrip e rejeitou ciphertext com um bit alterado.
Nenhum checkpoint de produção foi usado nessa prova. Não declarar autenticação
apenas por o comando de cifra terminar. O ACK real só será escrito após decrypt e
igualdade do hash; offsite_verified=false, owner_exception=ssd-unavailable.

A chave e o envelope estão no disco anfitrião nesta exceção; perda desse disco
não tem cobertura externa e não se afirma redundância. Esta é a exceção explícita
do proprietário, sem enfraquecer a política normal de releases futuras.
Se qualquer passo falhar, manter journal e recuperar mesmoowner, sem recapturar.
A retirada DEV e o aviso à sessão continuam condicionados a prod/handoffaceites.
