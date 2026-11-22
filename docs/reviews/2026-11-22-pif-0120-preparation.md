# PIF 0.12.0 — preparação e autorização do proprietário

Pedido 22-11-2026: resolver issues que bloqueiam outros projetos e promover a
produção. O SSD externo está indisponível e o proprietário determinou que isso
não impede o deploy. Manter checkpoint novo cifrado/autenticado local; declarar
explicitamente ausência de cópia externa e o risco de perda do disco anfitrião.

Após aceitação de produção, remover os seis containers DEV PIF (API, batch,
stream worker, dois controllers e PostgreSQL) e retirar os oito links Quadlet
próprios que os recriam. Preservar dados/volumes, credenciais locais e fontes do
projeto. Não alterar outros workloads, VPN, firewall, Tailscale ou GPU.

Fonte candidata assinada 3d86206685db1272b8a1f9c5b4263a391ee02db9; CI45037773692
é gate antes da janela. Core845014b91bdc09e8c726c48c0a52413648ba9ef923508b708176bb84be8a9feb,
SDKd294d76d0a03774b361914866cd15f04f66187cda417fedd1beda88c7ad454f7,
imagem7c66d125f775ce95c5616359488276078aaf9f2c05f09ca15d07fea88c455737.
Não há novo deployment neste registo. Runtime preparado numa pasta nova;
produção0112 recuperada pela reposição do arquivo imutável e HTTPSready200.

Imagem candidata: wheel/contexto de quatro ficheiros conferidos, rootless
API/SDK/CLI/worker/sandbox contra PG descartável PASS. Scan com DB local existente:
0HIGH/0CRITICAL,1MEDIUM; não afirmar advisory lookup atualizado. Test fixture
removido após a prova. Não repetir PDF/Drive/modelos aceites.

O owner autoriza commits sem assinatura ou pelo agente do PC nesta sessão,
porque se afasta da YubiKey. Hooks mantêm-se ativos. Preferir uma assinatura
nativa disponível sem alterar configuração global; não fabricar assinatura,
verificação ou cópia externa. O gate da tag será verificado separadamente.

Quando produção e handoff do consumidor estiverem conferidos, avisar a sessão
01a20388-dd85-7b51-8ac9-5372054f1400. Não enviar credenciais/documentos nesse aviso.
