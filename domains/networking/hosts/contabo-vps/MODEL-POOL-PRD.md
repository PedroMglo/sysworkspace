# Acesso ao Model Pool em PRD

O gateway do Airflow PRD liga à porta TCP/2222 do endereço de bind da VPS na
bridge interna `br-pdkp-mcp-p`. Usa um IPv4 de origem reservado nessa bridge.
O Airflow Manager gere o gateway e o Model Pool fornece o listener SSH dedicado.

Na leitura do ruleset ativo, o `input` do perímetro Contabo rejeitou o SYN da
bridge. As duas camadas têm de admitir o mesmo par de IPv4 e porta. A tabela
privada controla também o resto do tráfego da bridge, com bloqueio por omissão.

1. Confirma o ID da bridge reservada e os dois IPv4 com o recibo de topologia.
   Confirma a ausência de outros membros na bridge e de um listener em conflito.
   Revalida o hash da configuração base em uso, o ruleset e o acesso de emergência.
2. Usa `model-pool-dev-nft.py CONFIG_ATUAL ORIGEM_GATEWAY DESTINO_VPS --prd-network SUBREDE`
   para escrever um candidato privado. Revê o diff. A única adição fica antes do
   `counter drop` final, limitada à bridge, aos dois IPv4 e a TCP/2222. O comando de
   DEV mantém a sua sintaxe e suporta a presença da regra PRD. Após regenerar a
   configuração base, volta a construir ambos os candidatos em uso.
3. Usa as regras privadas `table inet kb25_mcp_prd` da revisão de topologia.
   Guarda-as em `/etc/nftables.d/kb25-mcp-prd-rules.nft`, com custódia root e
   conteúdo fixado pelo recibo. A entrada `kb25-mcp-prd.nft` repõe apenas essa
   tabela. Instala a unidade `kb25-mcp-prd-guard.service` e o drop-in
   `model-pool-mcp-prd-ssh-firewall.conf` em
   `/etc/systemd/system/model-pool-mcp-prd-ssh.service.d/90-firewall.conf`.
4. Antes de ativar, verifica os dois candidatos e a reversão com `nft --check`.
   Guarda os bytes anteriores e o ruleset observado. Usa a transação de firewall
   revista pelo custodiante e valida em leitura só as duas tabelas envolvidas.
   A regra base integra o ficheiro persistente de `nftables.service`. A tabela
   privada carrega pela unidade dedicada antes do listener.
5. Confirma o acesso administrativo separado. Após a ativação do gateway e do
   listener, verifica a chave de host a partir do worker PRD e a recusa de outras
   origens e do encaminhamento cruzado entre contas. Guarda a evidência privada.
   Em rollback, suspende o acesso PRD, restaura os bytes da base apenas se ainda
   corresponderem ao candidato aplicado e retira a tabela e a unidade próprias.

[Migração Knowledge Base #25](https://github.com/PedroMglo-Labs/knowledge-base/issues/25)
