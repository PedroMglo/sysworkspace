# PIF 0.11.1 — plano DEV quiescido revisto

12-11-2026. Atribuição explícita do proprietário: resolver issues #3 e #9.
PREPARADO; aplicar apenas após CI verde e igualdade dos artefactos. Nenhuma
pausa/alteração de produção é autorizada por este plano DEV.

Plano DEV SHA`dc333adc4f20be58788eaae875522b01f88019003966d7758f70e4041d8a041f`.
Path local PIF `.pif/development/upgrades/0.11.1-quiesced/plan.json` na instalação existente.
Operador `scripts/upgrade_development.py apply --streaming` não é necessário:
a opção é de plan; apply usa os bytes/hash do plano já fixado.

Artefactos:
- personal_ingestion_framework-0.11.1-py3-none-any.whl SHA`0f4da28f774db6b808a0a0c42152bc0b5282856873f3ed01de737209dd5c14d1`.
- pif_sdk-0.3.11-py3-none-any.whl SHA`d294d76d0a03774b361914866cd15f04f66187cda417fedd1beda88c7ad454f7`.
- Imagem SHA`8ebce6543a7b9016f75a6007aea14efec015882c2ac522874f48f102f1972c43`.

Mesmo controlo DEV/registry/instância/credenciais, loopback8766/PG55433 existente.
Atlas CE pinado aplica 008–009 na base ingestion_control_dev, usando migrator
local apenas durante o cutover; runtime mantém role sem DDL. Sem novo servidor,
nova identidade/conexão de consumidor ou cópia de gerações de produção.

Fluxo: lock exclusivo, zero trabalho, parar API/batch, UM backup oficial DEV,
hash de estado lógico, Atlas all-transaction, latch fechado, troca conjunta,
cinco serviços, readiness/imagens, abrir latch por último. Reversão cedo testada
007→009→007→009; se houve mudança lógica, RECOVERY_REQUIRED em vez de perda.
Nenhum job/inferência é submetido automaticamente.

Quadlets e drop-ins após o gerador são fontes da PIF. O plano fixa estes hashes:
- `pif-dev-api.container`: `d9796039eb87992eaf3cadfb865f217006c91fd1afcbe466f4fddab42feaf98f`.
- `pif-dev-graph-controller.container`: `8ebb77436a24391f9ad159c8bfd985f51ae6fdd7775aff725ba68971d36d5b37`.
- `pif-dev-postgres.container`: `58ddb8078add44b6e093767c515dcfd3f3deaeb72dafd7296bb7efdf1086cf72`.
- `pif-dev-scratch.volume`: `080fc1f062d78f543a58ff5576378b21f2e84e46ca59ada413fc578202377e39`.
- `pif-dev-stream-controller.container`: `ff7a3c41432d63101a30fc76855d3ac6257eefd01d1ed912987fb7c770d5a625`.
- `pif-dev-stream-scratch.volume`: `b1a2d82cadc7f4e3ad764f309ca731b8798a974340732cdeed0ccdcec5aa99f8`.
- `pif-dev-stream-worker.container`: `86c3640f371fbd4bf0ab0a6a03ec5b2383efd7d77791551322daf4935f73386c`.
- `pif-dev-worker.container`: `c5fbdd60c0ce3ae01b771706bc5e9dd1bc27a78920c1a30f6eec9ae52d306fff`.
- `pif-dev-api.service.d/40-pif-lifecycle.conf`: `409efbd1c8d3ce70dc28024c5f84729386e58e5c673941150227d15ed195159c`.
- `pif-dev-graph-controller.service.d/40-pif-lifecycle.conf`: `34417addd2459875777ab1535fc542a92f0a9af3471ed857f7fa559a2a053faf`.
- `pif-dev-stream-controller.service.d/40-pif-lifecycle.conf`: `58298631efcaa078fdd258688d2843869bc4c7ec4b7e652c90e5e049b9326ef5`.
- `pif-dev-stream-worker.service.d/40-pif-lifecycle.conf`: `c63a9f34578ba58dab60922727c24937848d8e4b7ffeb4b744e04e72e6cf97a5`.
- `pif-dev-worker.service.d/40-pif-lifecycle.conf`: `3c6516b422f75bf06e694e39c9877d91b4ae549edc636b5125ff17e7b8b087db`.

Os novos controllers têm apenas controlo runtime e estado RO; stream worker
usa env de secrets dedicado inicialmente vazio, estado RW/scratch próprio.
Sem Google/Paperless/Knowledge/GPU mounts herdados do batch. CPU/RAM/PIDs
limitados. API Notify=healthy; startup300/TimeoutStart420; stop infinito com
ExecStop/ExecStopPost repostos no drop-in posterior ao Quadlet, sem rm -f.

Provas: 61 regressões locais +1 promoção stream dirigida; 2 controllers com
PostgreSQL tardio; 3 Atlas roundtrips/guards +1 owner/latch/replay dirigido.
Ruff/82 módulos mypy/contratos PASS. Gerador Quadlet5.8.9 nativo PASS; não é
ensaio de boot real. Imagem verificada em isolamento, sem inferência; scan por
DB cached 12Nov conserva 1MEDIUM zlib,0HIGH/CRITICAL, não scan limpo global.

Não tocar VPN/firewall/Tailscale/SELinux/GPU/Ollama nem serviços/ficheiros de
outros projetos. Não pausar consumidores enquanto builds/assinaturas pendentes.
Preservar Lua/Coucou/staging concorrente no checkout sysworkspace principal;
esta review está num worktree isolado. Assinatura YubiKey e hooks ativos.

Após aplicação: conferir cinco units/imagens/drop-ins efetivos, ready, latch
aberto e regressão sintética limitada. Registar recibo; nenhum PDF/Drive/P2 ou
backup histórico repetido. Produção exige plano/review/janela/checkpoint externo
próprios; este commit DEV não autoriza nem comprova a sua promoção.

Adenda antes da assinatura/aplicação: plan exige Quadlet>=5.8.9 e o apply
confere ExecStop/ExecStopPost/TimeoutStopUSec efetivos antes de abrir o latch.
O primeiro CI43328293093 recusou quatro fixtures incompletas e um gerador
Ubuntu antigo; corrigidos no harness com recusa explícita de versão no operador.
CI final verde continua obrigatório. Core/SDK/imagem/plano/units não mudaram.

Esta review substitui a preparação2356976/714d8c, nunca aplicada: o catálogo
DEV mudou legitimamente enquanto pending0. O plano novo fixa a captura lógica
após a paragem e o checkpoint; não exige congelar dados desde plan. O journal
liga o hash da preimagem ao checkpoint e ao plano antes de Atlas. Nenhum
serviço/DDL/credencial foi alterado para preparar esta revisão. CI final verde
e igualdade de bytes continuam pré-condições; plano antigo é preservado.
