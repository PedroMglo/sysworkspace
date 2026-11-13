# Prioridade Ethernet e Wi-Fi

O NetworkManager usa por omissão métricas IPv4 e IPv6 de 300 para Ethernet e
400 para Wi-Fi, através de `50-prefer-ethernet.conf`. Quando ambas as rotas
normais estão disponíveis e são equivalentes, a métrica inferior prefere o cabo;
o Wi-Fi continua disponível quando o cabo não está ligado. A escolha efetiva
pode também depender de tabelas, políticas, conectividade e rotas mais específicas.
As VPNs e as suas regras continuam sob gestão própria.

As métricas explícitas dos perfis têm precedência sobre este padrão. Em
07-11-2026, os 13 perfis Wi-Fi existentes tinham 100/100 e os três Ethernet
300/300. Foram alteradas apenas as métricas dos perfis Wi-Fi para 400/400 com
`nmcli connection modify uuid UUID ipv4.route-metric 400 ipv6.route-metric 400`;
perfis e credenciais continuam na gestão privada do NetworkManager. Não foram
copiados para o repositório. Perfis futuros com métricas explícitas devem ser
revistos individualmente; este padrão não as substitui.

O ficheiro é gerido pelo grupo isolado `network-link-priority`. Rever com
`python3 scripts/system.py plan --group network-link-priority` e aplicar com o
gestor de sistema. `sudo nmcli general reload conf` recarrega a configuração sem
reiniciar ligações; a métrica de uma ligação já ativa pode exigir reativação.
A transação de sistema permite recuperar o ficheiro, mas não os perfis NM:
para desfazer a alteração num perfil revisto, usar o comando acima com os valores
anteriores 100/100 e recarregar a ligação quando apropriado. Não restaurar em
massa sem verificar alterações posteriores. Para verificar, comparar as métricas
dos perfis e as rotas IPv4 e IPv6 ativas com cabo e Wi-Fi ligados, tendo em conta
as tabelas da VPN. A observação inicial foi feita com o Wi-Fi desligado. Uma revisão
posterior deve comparar também os valores atuais dos perfis: em 13-11-2026, o
perfil Wi-Fi ativo voltou a ter 100/100, com precedência sobre os 300/300 do cabo.
O registo anterior não prova que a preferência continue aplicada.

Para docks USB/Thunderbolt, consultar também
[identidade estável do perfil Ethernet](DOCK-ETHERNET.md). Uma métrica correta
não resolve um perfil associado a um nome antigo da interface.
