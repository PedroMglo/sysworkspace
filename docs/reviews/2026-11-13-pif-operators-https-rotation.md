# PIF0112 — completar revisão HTTPS da rotação, issue15

13-11-2026. Complementa37ca4aebe849d390314dd26404de3ae41f1d18a0, sem alterar
core/SDK/imagem/contratos/schema9/5serviços/identidades/refs/scopes. Não há nova
janela, migração, captura, token ou inferência. Sessão0112 e consumidor retomados.

A revisão estática Knowledge identificou recover() da rotação com o mesmo
HTTPloopback recusado pela gateTailnet. Não ocorreu rotação real; owner guard
pif0112_operator_finalize e timers parados impediram efeitos. Corrigir apenas
readiness para load(ROOT/deployment-receipt.json)[endpoint], com TLS normal,
sem headers falsos ou bypass. SHA final production_rotation.py:
2f60962657d9d8a713732f014feac6c3a2261f607be01015ce71ec5b1e1b65c2.
Maintenancea09fced24b5ca767847c9ee5b27d10029df5e053f9b5d38ba1b97fbbb6299833
mantém-se. Produção-CIoverlay6510628d59483bda3ab9935bd0bbcfc1ca55643f4ff7368743ee87738d643f97 igual.

83testesdirigidosPASS6.17s. Regressão: readinessHTTPS200 abreMESMOowner; falha
preserva journalROTATING/latchfechado; recuperação não repete tick/credenciais.
Auditoria dos wait_ready em production*.py/promote não encontrou outro loopback.
Não repetir testesGPU/PDF/Drive/P2/backup aceites nem exercer rotação real paraACK.

Exigir operator-quality verde da source assinada, com mesma prova de core/SDK/
contratos/migrações/dependências/PGtests idênticos àtagv0.11.2/sourceb56ad288,
CI43489904864. Alargar allowlist apenas rotation e seu teste, além dos ficheiros
já revistos. CoreCI redundante só cancelar após prova dirigida; não o chamarverde.
Nova revisão operacional Git/mainoverlay explícito, sem mover tag0112/reescrever
wheel/imagem. Atualizar recibo source/CI/files e pinrotation na Knowledge após
review estática/ACK; os outros6pins e callbackknowledge.daily@1 são imutáveis.

Manter guard/timers até maincanonicalhashes+consumerpinACK. Libertar MESMOguard e
restaurar somente estados anteriores dos dois timers pelo ownerPIF. Código de
projeto ficaPIF; esta review regista integração dos operadores já autorizada.
Sem alteração globalrede/VPN/Serve/grants/GPU/SELinux e sem interferir em staging
Lua/Coucou ou outrosworkloads. Hooks/assinaturaYubiKey ativos; sem merge implícito.
