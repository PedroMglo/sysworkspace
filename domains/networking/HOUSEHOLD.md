# Casa inteligente: operação e arquitetura

O domínio networking relaciona a infraestrutura doméstica com as consultas e
responsabilidades já existentes. `sysworkspace home` é uma entrada da mesma CLI;
a TUI tem o botão Casa inteligente e o catálogo tem o componente household.
Não é outro gestor de firewall, VPN, DHCP ou dispositivos.

## Consultas

```sh
sysworkspace home status
sysworkspace home inventory --json
sysworkspace home inventory --workloads --private --output local/household/inventory.json
sysworkspace home doctor
sysworkspace home doctor --active
sysworkspace home validate --workloads --json
sysworkspace home plan
sysworkspace inspect household
```

A pasta de output deve existir. Snapshots são exclusivos, 0600, e recusam symlinks.
`--private` permite IP/MAC e nomes registados; sem essa opção o inventário público
omite essas identidades. Ficheiros em local/ e os dados do workload são privados,
ignorados pelo Git. Não publicar dumps, endereços públicos ou credenciais.

Consultas normais leem interfaces, decisões de routing/DNS existentes, cache de
vizinhos e anúncios já presentes na cache Avahi. Não fazem scans, adotam
observações como dispositivos, iniciam serviços ou contactam APIs de containers.
`--workloads` é uma leitura explícita dos prefixos Docker/Podman; Docker só é
consultado quando o serviço já está ativo. Podman pode inicializar estado do
runtime: esta opção nunca corre automaticamente no ecrã TUI.

`doctor --active` envia dois pings ao gateway e a um destino por família IP e
resolve example.com e solicita descoberta mDNS ao Avahi já ativo (pelos seus links
configurados). Conta respostas da Ethernet sem adotar identidades. Ausência de
anúncios não demonstra falha. Usa o routing existente; não contorna VPN/kill switch.
Uma ausência de ICMP não demonstra falha de todas as aplicações. A cache mDNS
não prova descoberta física fim a fim. IPv6 link-local/GUA não prova Matter.

`validate` verifica intenção e conflitos no âmbito observado; default routes são
excluídas da comparação de sobreposição, restantes prefixos não. Inclui redes
rootless apenas com a consulta explícita correspondente. Rotas remotas ainda não
anunciadas, equipamentos desligados e configuração privada do router podem ficar
fora do levantamento. Código 0 = conforme no âmbito; 1 = problema confirmado;
2 = incompleto. Matter fim a fim exige hardware e continuará desconhecido.

## Intenção e inventário

manifests/household.json é a fonte da arquitetura proposta: primeira instalação
de produção em Home Assistant Container no Fedora, bridge rootless, quatro
prefixos candidatos e políticas futuras. HAOS dedicado fica como evolução.
`check.py` valida esse contrato; editar e versionar a fonte não cria redes reais.
Não há writer de router/VLAN/Avahi nem scripts para aplicar regras experimentais.

O inventário real pertence ao projeto ~/home-infrastructure em
.private/devices.json, schema=1, com devices como lista. Não é capturado por HOME.
Uma lista vazia é válida. Cada dispositivo explicitamente registado tem exatamente:

| Campo | Conteúdo |
|---|---|
| id | Identificador único, minúsculas, números, hífen ou underscore |
| name, room, type, protocol | Nome, divisão, classe e protocolo |
| manufacturer, model | Texto ou null se desconhecido |
| ip, mac | Endereço válido ou null; sempre privado |
| ha_integration | Integração conhecida ou null |
| cloud_dependency | none, optional, required ou unknown |
| connectivity | Observação registada, não prova de disponibilidade atual |
| network_policy, notes | Política pretendida e notas sem segredos |

Todos os campos são texto limitado a 2000 caracteres ou null, salvo as restrições
específicas acima. Não incluir QR Matter, network keys Zigbee/Thread, passwords,
tokens ou informação de presença pessoal. A CLI não associa automaticamente um
vizinho a um dispositivo registado: a cache pode conter entradas antigas/falhadas.
Exemplos sintéticos existem apenas nos testes.

## Home Assistant no Fedora

```sh
sysworkspace home service plan
sysworkspace home service status
sysworkspace home service doctor
sysworkspace home service validate
sysworkspace home service configure # preview; só aceita migração revista
sysworkspace home service start --execute
sysworkspace home service stop --execute
```

O código, lock da imagem e configuração do workload vivem no seu repositório
próprio ~/home-infrastructure. Sysworkspace só integra o ponto de entrada.
A imagem oficial é fixada por digest. O projeto gere uma rede rootless
exclusiva e um container identificado; não toca em outros recursos Docker/Podman.
A branch main contém a aplicação de produção. A branch dev e o checkout
~/home-infrastructure-dev contêm os testes e probes descartáveis, com porta
18124, prefixo 10.204.0.0/24, rede isolada e dados próprios. Nunca trocar o
checkout ativo para dev nem copiar os seus dados privados para fazer testes.
O código comum é testado a partir de dev nas duas árvores antes da publicação.

A interface usa exclusivamente http://127.0.0.1:18123; sem USB, sockets do host,
modo privilegiado ou host networking. Usa 2 CPUs/2 GiB. O seed mínimo
omite default_config, descoberta LAN e cloud; não substitui configurações runtime.
A configuração atual permite saída para Internet e LAN, autorizada pelo utilizador,
com verificação do routing Proton antes do arranque. O kill switch continua sob
gestão da aplicação VPN; a observação de rotas não é um ensaio de fugas. A entrada
web fica apenas no computador. Descoberta LAN, callbacks e Matter não estão validados.
O seed inclui ficheiros privados próprios para automações, scripts e cenas da UI;
a migração exige configuração anterior exata e backup, sem substituir preferências.

A fonte da unidade home-assistant.service pertence a este domínio e tem uma entrada
HOME própria. O runtime e a configuração continuam no projeto. A unidade adota o
container existente e tenta reiniciar após falha; não muda suspensão, VPN, routing
ou regras de firewall. `systemctl --user status home-assistant.service` mostra a
supervisão efetiva. O Fedora tem de permanecer ligado e acordado. O arranque antes
de login depende da VPN e do linger existente; sem VPN o arranque é recusado.
`home lab` continua como alias de compatibilidade, sem criar outro gestor.

A publicação de versões pertence à pipeline do projeto: dev passa por lint/testes,
a promoção prepara uma PR com o SHA dev fixado, e main validada gera tag, release,
fontes e checksum. Não há auto-merge nem runner público com acesso à LAN.
O deploy é local e explícito:

```sh
sysworkspace home service deploy --release v0.1.0
sysworkspace home service deploy --release v0.1.0 --execute
```

A segunda operação só aceita uma release publicada com CI concluída. Guarda backup,
fixa o checkout na versão, valida YAML e recupera a versão anterior em falhas
previstas. A produção usa um HEAD destacado na tag; desenvolver no checkout dev.
Consultar CONTRIBUTING.md no projeto para os limites de recuperação de falhas
abruptas. O plano GitHub atual recusa proteção de branches em repositórios privados;
o fluxo por PR continua uma convenção de operação, sem imposição pelo servidor.

Aplicação revista da unidade, por seleção exata:

```sh
python3 scripts/manage.py plan --target .config/systemd/user/home-assistant.service
python3 scripts/manage.py apply --target .config/systemd/user/home-assistant.service
systemctl --user daemon-reload
systemctl --user enable --now home-assistant.service
```

Antes de backup/restauro, parar o gestor para impedir recuperação concorrente:

```sh
systemctl --user stop home-assistant.service
sysworkspace home service stop --execute
sysworkspace home service backup --execute
# Apenas para recuperar um backup escolhido explicitamente:
sysworkspace home service restore --backup /caminho/exato/backup.tar.gz --execute
systemctl --user start home-assistant.service
```

Rollback do arranque: `systemctl --user disable --now home-assistant.service`,
rever `scripts/manage.py history`, planear o rollback do journal exato com
`rollback --backup CAMINHO --dry-run`, depois executar esse rollback e
`systemctl --user daemon-reload`. Isto para o HA; para continuar manualmente,
usar `home service start --execute`. Não apagar os dados para reverter a unidade.

Backups de configuração e dados pertencem ao projeto, em arquivos privados 0600
com checksum e imagem. Exigem laboratório parado. O restauro recusa links/caminhos
perigosos, divergência de imagem/checksum, cria salvaguarda e prepara extração antes
de substituir dados. Para retirar só a integração sysworkspace, reverter o commit;
para retirar o workload, seguir o README próprio e selecionar recursos exatos.
Backups do anfitrião e journals HOME/system mantêm os mecanismos existentes;
restaurar um ficheiro não recompõe sessões VPN, DHCP ou políticas dinâmicas.

## Evolução e Home Assistant de produção

| Opção | Operação, protocolos e recuperação | Decisão |
|---|---|---|
| HAOS dedicado | Independente do desktop; gestão integrada de apps/updates/backups; USB físico; requer anfitrião disponível | Evolução futura, sem compra agora |
| HAOS numa VM | Mesma experiência HAOS; requer hypervisor permanente e rede/USB revistos; backup HA mais guest | Alternativa futura se existir anfitrião adequado |
| HA Container | Runtime/updates/serviços auxiliares geridos separadamente; USB e multicast exigem integração; backup de dados próprio | Primeira instalação real no Fedora, sem representar Matter suportado |
| Desenvolvimento Fedora | Checkout dev com estado, rede e porta próprios; depende do computador | Testes e experiências separados da casa |

A documentação oficial recomenda HAOS e identifica HAOS + Matter Server como o
percurso suportado de Matter. Container requer serviços e configuração adicionais;
o laboratório não os instala. [Instalação](https://www.home-assistant.io/installation/)
e [Matter](https://www.home-assistant.io/integrations/matter/).

Inicialmente HAOS, dispositivos Matter Wi-Fi e a ligação LAN do border router
Thread ficam na mesma LAN/VLAN, com IPv6 e multicast preservados. Um refletor
mDNS isolado não resolve automaticamente routing IPv6, ACLs ou commissioning.
Thread é transporte mesh IPv6, Matter é aplicação; Zigbee é outra integração,
normalmente com coordenador próprio. Não partilhar um rádio entre protocolos por
defeito. [Thread](https://www.home-assistant.io/integrations/thread/).

As redes personal/iot/services/guests têm prefixos candidatos .10/.20/.30/.40,
sem aplicação. Primeiro gateway, switch e APs têm de suportar o desenho; VLANs
no Fedora não segmentam dispositivos ligados diretamente ao NOS. Na primeira
segmentação Matter continua junto do controlador; services destina-se aos outros
serviços. Convidados sem acesso interno, administração autorizada e exceções por
integração são propostas, não regras efetivas. DNS/reservas DHCP ficam no gateway
quando suportados; não iniciar DHCP/DNS concorrentes no Fedora.

O acesso remoto será por Tailscale no futuro anfitrião, sujeito à configuração
revista desse anfitrião. Não há port forwarding WAN, anúncio de subnet ou alteração
de ACLs Tailscale nesta entrega. Funcionamento sem Internet depende da integração
real de cada dispositivo e será testado quando houver equipamentos.

## Hardware e bloqueios

Não há compras obrigatórias para inventário, diagnóstico ou laboratório. Antes de
produção, verificar se já existe equipamento com disponibilidade permanente,
Ethernet, armazenamento fiável e recursos HAOS. Só adquirir coordenador Zigbee
quando houver Zigbee, e border router Thread quando houver Thread sem um existente
compatível. Switch/APs geríveis 802.1Q só quando for concretizada segmentação;
o gateway também precisa de routing/ACL IPv4+IPv6 e DHCP/DNS compatíveis.
Confirmar portas, PoE, ventilação e espaço no ATI antes de escolher equipamentos.
Modelo/firmware NOS, reservas DHCP, isolamento Wi-Fi e suporte multicast/VLAN
continuam verificações externas; não foram inferidos a partir da interface HTTP.

## Reinstalação

Conservar ambos os repositórios e os backups privados num destino seguro antes
de reinstalar. O checkout sysworkspace integra o projeto em ~/home-infrastructure,
mas não contém o workload nem os seus dados. Repor esse checkout próprio, manter
a assinatura Git e ativar os seus hooks versionados com `git config core.hooksPath
.githooks` dentro do projeto. O repositório privado
[PedroMglo/home-infrastructure](https://github.com/PedroMglo/home-infrastructure)
contém as fontes e o histórico assinado da aplicação. Para recuperar o checkout,
com autenticação GitHub autorizada:

```sh
git clone https://github.com/PedroMglo/home-infrastructure.git ~/home-infrastructure
git -C ~/home-infrastructure config core.hooksPath .githooks
```

Dados runtime, inventário privado, backups e credenciais não são enviados para
esse repositório. A recuperação desses dados segue os backups privados do
workload, nunca capture HOME.
