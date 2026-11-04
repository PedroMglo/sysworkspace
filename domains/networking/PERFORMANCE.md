# Rede: operação e medições pontuais

A CLI existente passa a expor `sysworkspace network`. Não instala um segundo
comando, não cria serviços e não escreve políticas. O diagnóstico anterior `rede`
continua responsável pelo painel detalhado, fingerprints e notificações do timer.
As fontes de routing, DNS, firewall e aplicações conservam os gestores atuais.

```sh
./sysworkspace network status
./sysworkspace network diagnose
./sysworkspace network routes --json
./sysworkspace network firewall
./sysworkspace network vpn
./sysworkspace network optimize
./sysworkspace network diff
./sysworkspace network validate
./sysworkspace network rollback
```

`status` mostra interfaces, quatro decisões de routing já definidas em `rede`,
serviços e limitações. JSON acrescenta contadores e seleção DNS sem endereços dos
resolvers/domínios privados. `diagnose` acrescenta driver, link, rings, EEE,
offloads, estatísticas, qdiscs e sysctl; indisponível não significa vazio.
`vpn` observa os mesmos serviços/rotas; não autentica nem altera clientes.
`firewall` mostra frescura/códigos do export existente, não simula avaliação de
pacotes. Para regras e portas detalhadas, usar o painel privado `rede tudo`.
O export pode estar desatualizado: seguir [VPN.md](VPN.md) para atualização
explícita pelo mecanismo existente. Nenhuma consulta nova inicia esse serviço.

`diff` e `validate` derivam os componentes networking do catálogo e delegam no
mesmo `drift.collect` usado pela CLI principal. Incluem HOME selecionado, inputs
system e verificadores existentes. Contagens por componente podem sobrepor
recursos. `validate` retorna 2 se houver desconhecidos, 1 para drift e 0 no âmbito
verificado. Um resultado conforme não demonstra ausência de fugas ou acesso remoto.
`optimize` apresenta observações e critérios de decisão, sem escrita automática.

## Benchmark e histórico privado

```sh
mkdir -p local/network
chmod 700 local/network
./sysworkspace network benchmark
./sysworkspace network benchmark --execute --output local/network/teste-1.json
# Repetir só quando necessário; usar o ID devolvido na primeira medição:
./sysworkspace network benchmark --execute --server-id 52533 --output local/network/teste-2.json
./sysworkspace network compare --before local/network/teste-1.json --after local/network/teste-2.json
```

Sem `--execute`, benchmark apenas explica o plano. A execução faz um Speedtest
Ookla, potencialmente vários GB, com interface `proton0` explícita, verificação
prévia da rota IPv4, 20 pings idle e amostras CPU por núcleo/TCP/interfaces/softnet
a cada segundo durante o teste. Não aceita licenças automaticamente. A interface
explícita restringe o teste ao túnel, sem alterar routing ou o kill switch.
Falhas do cliente/licença/timeout são erros, nunca throughput zero.

Conservar servidor, data, estado antes/depois, contadores e condições concorrentes.
Ookla usa bytes/s no JSON: Mbps = bandwidth × 8 / 1 000 000. Latência sob carga
é a métrica IQM do próprio cliente; low/high não são percentis. ICMP idle usa
outro destino e não é uma série contínua durante download/upload. Contadores
TCP são globais; não atribuir retransmissões só ao benchmark. CPU em ticks
contabiliza os oito campos iniciais, evitando somar guest duas vezes.

`compare` alerta para redução de throughput >20% e aumento de latência sob
carga simultaneamente >20% e >10 ms. São limiares operacionais, não significância
estatística. Mostra se o servidor coincide; comparar VPN, carga concorrente e
rota continua necessário. Os ficheiros explícitos constituem o histórico, sem
novo daemon; alterações de configuração continuam no Git e journals existentes.

Os snapshots criados por `--output` são 0600, exclusivos, sem sobrescrita e com
recusa de symlinks. A pasta deve existir. Não versionar resultados brutos.
A projeção Ookla exclui IPs, hosts e URL de partilha; inventários manuais locais
podem conter topologia privada. Rever mesmo os outputs resumidos antes de publicar.

## Método para investigar latência

1. Parar apenas os testes/workloads que o utilizador autorizar; registar os restantes.
2. Consultar status/diagnose e export com timestamp. Guardar erros, drops,
   qdisc/backlog e contadores antes da carga.
3. Fazer duas medições espaçadas no mesmo servidor, com VPN e ligação constantes.
   Evitar correr a suite de testes em paralelo. Observar CPU por núcleo,
   softnet, retransmissões e taxas calculadas pelos deltas de bytes/tempo.
4. Se a inflação continuar, comparar outro servidor e horário, com justificação
   para o consumo adicional. Um servidor independente ajuda a separar o teste.
5. Só usar iperf3 LAN com outro endpoint físico autorizado. Loopback não mede LAN.
6. Testar PMTU com poucos pacotes DF pelo túnel; não aumentar MTU por analogia.
   Sucesso de um tamanho/destino não prova PMTU de todos os caminhos.
7. Para separar VPN de acesso/router, preparar uma experiência que preserve
   proteção; qualquer bypass/desativação exige autorização explícita.

SQM/CAKE no gateway pode ser uma experiência futura se a fila estiver a montante.
Primeiro identificar modelo/firmware, capacidade real, tarifário e acesso local;
exportar configuração privada, registar valores antigos, mudar um único parâmetro,
medir e restaurar pela administração local se houver regressão. Não há valores de
shaping seguros a derivar da negociação Ethernet ou de um único Speedtest.
O fq_codel local gere a sua fila de saída; não demonstra controlo da fila no router.
BBR é controlo de congestionamento do emissor TCP; mudá-lo no cliente não muda
automaticamente o emissor remoto do download. Rings/offloads/EEE/IRQ só mudam
com evidência de drops/CPU ou problema do driver.

## Aplicação e recuperação

Consultar `paths`/`inspect` para identificar o proprietário exato. Rever o plano
system/HOME correspondente e aplicar apenas a seleção suportada e autorizada;
o grupo network inclui serviços, Polkit, firewall e routing críticos.
Não o aplicar integralmente para resolver um sintoma. Perfis NM autenticados,
Proton/Tailscale e redes dos projetos permanecem privados e sob os seus clientes.

`network rollback` mostra o procedimento e comandos de consulta, sem executar
recuperação. Usar [RECOVERY](../../docs/RECOVERY.md) e o journal exato, com acesso
local previamente confirmado. Backups de ficheiros não recuperam automaticamente
DHCP, sessões VPN ou regras dinâmicas. Uma intervenção futura em rede ativa precisa
de recuperação local concreta e aprovação; reversibilidade teórica não chega.
Para retirar apenas esta funcionalidade, reverter o commit de código/documentação:
não existe estado de rede a repor. Snapshots locais podem ser conservados.

Referências técnicas: [filas e distribuição de processamento no kernel](https://docs.kernel.org/networking/scaling.html),
[fq_codel](https://www.man7.org/linux/man-pages/man8/tc-fq_codel.8.html),
[coexistência de VPNs no Tailscale](https://tailscale.com/docs/reference/faq/other-vpns).
