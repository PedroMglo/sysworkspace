# Acesso ao Model Pool em DEV

O endpoint do Model Pool usa TCP/2222 no IPv4 privado da VPS. O gateway do
Airflow DEV só deve chegar ao listener a partir do seu IPv4 de saída na tailnet.
O SSH de administração e a configuração do serviço MCP têm ciclos próprios.

1. Confirma a origem DEV observada, o IPv4 Tailscale da VPS e o listener privado.
   No controlo da tailnet, revê um grant só com esses dois IPv4 e `tcp:2222`.
   Confirma na pré-visualização que a regra concede acesso apenas a esse par.
2. Usa `model-pool-dev-nft.py CONFIG_ATUAL IPV4_ORIGEM_DEV IPV4_VPS` para renderizar
   o candidato a partir do ficheiro nftables gerido e confirmado no anfitrião.
   Faz o mesmo após qualquer regeneração da configuração base da Contabo. O
   candidato acrescenta uma regra na cadeia existente e deve passar `nft --check`.
3. Usa a janela de manutenção do perímetro Contabo, com consola de recuperação,
   acesso SSH privado confirmado e o procedimento de snapshot e rollback. Revê o
   diff e confirma que contém apenas a regra de `tailscale0` com origem DEV,
   destino VPS e porta 2222. Conserva a versão anterior do ficheiro e da tabela
   ativa, aplica o candidato revisto à tabela existente e confirma persistência.
4. Verifica uma sessão administrativa nova, MCP pelas duas contas DEV, recusa
   da chave do outro domínio e recusa de TCP/2222 de outras origens. Em rollback,
   restaura a configuração anterior e retira apenas o grant específico desta rota.

Referência do consumidor [Knowledge Base #25](https://github.com/PedroMglo-Labs/knowledge-base/issues/25).
