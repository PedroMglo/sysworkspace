# Ethernet da dock após arranque — 13-11-2026

O utilizador reportou nova dificuldade em usar o cabo após arrancar o PC,
três entradas Ethernet e funcionamento apenas por Wi-Fi. A investigação encontrou
uma única placa física Realtek RTL8156 na dock UGREEN TBT5, com driver r8152,
carrier e negociação a 1000 Mb/s full duplex.

## Evidência e relação com a intervenção anterior

Neste boot, a dock foi descoberta aos 2,8 s, a placa apareceu aos 12,5 s,
houve carrier aos 15,9 s e DHCP/ativação aos 22,9 s. Isto comprova enumeração e
ativação pelo NetworkManager; não comprova acesso Internet na altura do relato.
O journal regista uma desconexão solicitada por cliente aos 84,8 s e tentativas
recusadas por `mismatching interface name`. No início do diagnóstico, o dispositivo
estava disconnected, com autoconexão suspensa, apesar do carrier presente.

Os três perfis Ethernet eram equivalentes salvo nome, UUID, interface e timestamp.
Cada um estava preso a um nome diferente: `eth0`, `enp100s0u1u4u1` ou
`enp4s0u1u4u1`. Os dois primeiros não eram compatíveis com o nome deste arranque.
As três entradas eram perfis privados da mesma ligação, não três portas ou cabos.

A [intervenção de 10-11](2026-11-10-network-proton-startup.md) corrigiu o ciclo
de instâncias Proton e validou Ethernet naquela sessão; não alterou a associação
dos perfis. O registo dessa ocasião esclarecia que a dock foi ligada depois do
boot. Não há nesta análise fundamento para alterar drivers ou a autorização
Thunderbolt.

O perfil Wi-Fi ativo tinha métricas explícitas 100/100, enquanto Ethernet tinha
300/300. O ficheiro gerido `50-prefer-ethernet.conf` estava correto, mas os
defaults 400/400 não substituem valores explícitos. A origem da reposição de
100/100 desde a revisão anterior não ficou estabelecida. O journal contém ainda
um aviso de conflito ARP com o MAC Wi-Fi deste próprio computador; os endereços
DHCP observados eram distintos. Não se concluiu haver um segundo aparelho com
IP duplicado nem se alteraram regras ARP com base nesse aviso.

## Aplicação e recuperação

Antes de escrever, guardaram-se os três keyfiles Ethernet através da libnm, com
leitura de volta e validação nativas, em
`local/network-recovery/20261113T183257Z/` (diretório 0700, ficheiros 0600).
Foram revistas as secções: connection, ethernet, ipv4, ipv6 e proxy, sem segredos.
O backup guarda também as métricas anteriores do perfil Wi-Fi selecionado.
Nenhum keyfile, MAC permanente, UUID privado ou credencial entrou no Git.

Preservou-se o UUID do primeiro perfil, agora `Ethernet — Dock UGREEN`:
`connection.interface-name` vazio, seleção pelo MAC permanente da placa,
autoconnect=yes, prioridade de autoconexão 10 e métricas 300/300. O perfil foi
ativado explicitamente na placa observada, restaurando também a autoconexão do
dispositivo. O perfil Wi-Fi ativo passou de 100/100 para 400/400 e recebeu
`nmcli device reapply`, sem desligar o rádio. Após validação de HTTPS e rotas,
apagaram-se só os dois perfis equivalentes obsoletos já guardados.

O [procedimento revisto](../../domains/networking/DOCK-ETHERNET.md) contém o plano,
os comandos parametrizados e a recuperação seletiva dos keyfiles. O plano do
grupo `network-link-priority` confirmou que o ficheiro de sistema já correspondia
à fonte; não houve aplicação de outros grupos ou transação desnecessária em /etc.
Não se reiniciou NetworkManager nem se alteraram drivers, contas VPN, kill switch,
redes de containers ou outros perfis Wi-Fi.

## Validação e limites

Depois da aplicação, uma única entrada Ethernet estava connected, com carrier,
IPv4/gateway e autoconexão ativa. As rotas físicas tinham métricas cabo=300 e
Wi-Fi=400. A rota para o endpoint Proton passou pelo cabo; a consulta para um
destino Internet público continuou em `proton0`, na tabela VPN. HTTPS devolveu
HTTP 200 antes e depois da mudança de prioridade e de uma reativação explícita
do perfil consolidado. O Wi-Fi continuou associado como alternativa.

`scripts/check.py`, diff-check e os 59 testes de `test_rede.py` passaram.
A suite completa executou 2084 testes
em 144,8 s: três falhas e 28 skips. As três falhas decorrem da mesma divergência
de hashes na referência de `.local/bin/coucou`: duas em SourceLayoutTests e uma
na prova Git que executa esses testes numa cópia temporária. Confirmou-se que a
fonte Coucou, a referência de conteúdo e a entrada da política relevante são
iguais às do HEAD anterior a esta intervenção. Não se alterou a política ou o
trabalho concorrente para fazer passar essa validação.

O próximo arranque e a remoção/reinserção física da dock não foram executados.
A ausência de associação ao nome da interface resolve a incompatibilidade
observada; não constitui uma promessa sobre todas as falhas de rede futuras.
