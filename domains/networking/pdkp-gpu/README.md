# Guardas da ligação GPU Knowledge PRD

A reserva aprovada atribui um /28 privado à saída do adaptador na VPS e `TCP 8447` ao ingress no Fedora. Este candidato mantém a terminação mTLS no Nginx do Fedora. O Tailscale transporta a sessão TCP e o Ollama permanece numa rede isolada. Os IPv4 efetivos dos dois dispositivos, o IPv4 do ingress na bridge Fedora, o /28 reservado e o grant ficam nos registos privados dos operadores.

## Política e precedência

| Anfitrião | Tabela exclusiva | Fluxo admitido |
| --- | --- | --- |
| VPS | `inet pedrolabs_pdkp_gpu_out` | `br-pdkp-gpu-out` → `tailscale0`, origem no /28 reservado, IPv4 Fedora aprovado, TCP 8447. Respostas estabelecidas só na direção inversa e para a mesma tupla original. |
| Fedora | `inet pdkp_gpu_ingress` | `tailscale0` → `br-pdkp-gpu-in`, origem IPv4 VPS aprovada, DNAT da combinação IPv4 Tailscale Fedora e TCP 8447 para o IPv4 ingress e TCP 8443. Respostas estabelecidas com a mesma tupla original. |

As cadeias próprias em INPUT, OUTPUT e FORWARD usam prioridade −10. No readback, DNAT Docker está em PREROUTING a −100, FORWARD iptables-nft em 0 e firewalld em +10 no Fedora. Na VPS a guarda Paperless ocupa −5. A guarda GPU decide só tráfego das suas interfaces, o binding Fedora reservado e as respostas correspondentes. A aceitação deixa os filtros posteriores existentes em vigor. Cada transação substitui só a sua tabela. O reload e o rollback desta configuração deixam a tabela Paperless e as zonas firewalld existentes no lugar.

O binding Fedora é aprovado para DNAT no kernel. A guarda fecha TCP 8447 em INPUT e o acesso local direto à bridge em OUTPUT. Assim, um fallback userspace ou uma publicação que não siga a tupla prevista falha fechado. A ponte Fedora tem um IPv4 de endpoint fixo aprovado, uma única instância de ingress e nenhum membro extra. A ponte VPS tem um único membro, o adaptador. Validar o MTU efetivo do túnel e o configurar nas bridges antes de ligar os containers. O adaptador usa o IPv4 privado explícito, configura resolução local sem forward DNS e valida o nome TLS do servidor.

## Preparação em janela autorizada

1. Confirmar a reserva, o NAT de fronteira, os IDs dos dispositivos e os dois IPv4 Tailscale. Rever a política ativa e provar que o grant futuro é exclusivo de VPS PRD → Fedora TCP 8447. Confirmar IPAM/ifnames livres e o IPv4 do ingress na bridge local Fedora. Repetir a leitura de prioridade e a saúde do Airflow, PostgreSQL, Marquez, Paperless e SSH. Guardar o rollback.
2. Renderizar os ficheiros de ensaio com dados sintéticos. Usar staging privado para renderizar com os IPv4 operacionais aprovados. Executar `nft --check --file` para cada resultado e confirmar propriedade das tabelas se já existirem. Instalar somente o ficheiro renderizado desse anfitrião e a unidade correspondente.

   | Anfitrião | Renderizador | Ficheiro renderizado | Unidade |
   | --- | --- | --- | --- |
   | VPS | `render.py vps FEDORA_TAIL_IPV4 VPS_EGRESS_SUBNET` | `/etc/nftables.d/pdkp-gpu-egress.nft` | `pdkp-gpu-vps-guard.service` |
   | Fedora | `render.py fedora FEDORA_TAIL_IPV4 VPS_TAIL_IPV4 INGRESS_IPV4 VPS_EGRESS_SUBNET` | `/etc/nftables.d/pdkp-gpu-ingress.nft` | `pdkp-gpu-fedora-guard.service` |

   Manter ficheiros renderizados regulares root:root, 0600, e unidades root:root, 0644. As unidades ficam em `/etc/systemd/system`. Recarregar só a configuração systemd e iniciar a guarda do anfitrião. Verificar a tabela, os filtros e os serviços existentes. A unidade da VPS ordena-se após nftables e a do Fedora após firewalld. `PartOf` reaplica quando o serviço correspondente reiniciar. `ExecReload` reaplica a tabela própria. O stop da unidade conserva as regras até ao rollback deliberado.

3. O arranque dos workloads GPU depende da respetiva guarda `Requires=` e `After=` e de uma verificação explícita da tabela esperada imediatamente antes de anexar ou publicar. Os candidatos Compose mantêm o arranque automático Docker desativado. Confirmar em ensaio operacional que uma falha ou ausência da guarda impede iniciar só o workload GPU. Provar a preservação da tabela após reload normal do firewall e o reaparecimento da guarda quando o serviço base reiniciar, em janela de manutenção própria. Os serviços existentes continuam independentes.
4. Apenas na janela própria, criar as bridges, aplicar o grant estreito e iniciar ingress/adaptador. Confirmar a tupla original após DNAT e que o Fedora observa o IPv4 de origem aprovado, a negação por outro peer, porto, LAN e IPv6 e a validação mTLS. Se a publicação cair em INPUT, fechar e diagnosticar o percurso; a guarda não abre o proxy userspace. Verificar no namespace do adaptador que o DNS embutido não encaminha para resolvers externos.

## Rollback da guarda

Pausar e parar só os workloads GPU, retirar apenas o grant desta ligação e confirmar zero membros nas duas bridges. Com o binding já retirado, parar/desativar a unidade GPU, verificar que a tabela ainda pertence a esta proposta e remover só essa tabela, o ficheiro renderizado e a unidade. Recarregar systemd e repetir os checks de Paperless, Airflow, PostgreSQL, Marquez e administração Tailscale. As bridges têm procedimentos de criação e eliminação próprios.

## Ensaio local

A fixture cria só sockets, veth, conntrack e regras de teste em namespaces descartáveis. Usa endereços sintéticos para representar os dois dispositivos Tailscale e o ingress Fedora, mais um /28 sintético na rede de teste. Valida o fluxo permitido em ambos os lados, a recusa IPv6 em INPUT, origens, destinos e portas, os fluxos diretamente encaminhados, o fallback INPUT, duas aplicações em sequência, a preservação de uma tabela testemunha e o rollback focalizado.

```sh
outer_netns=$(readlink /proc/self/ns/net)
for role in vps fedora; do
    unshare --user --map-root-user --net \
        python3 -I tests/fixtures/pdkp-gpu-netfilter.py "$role" "$outer_netns"
done
```

- [Manual nftables do Debian](https://manpages.debian.org/trixie/nftables/nft.8.en.html)
- [Filtros e integração Docker com firewalld](https://docs.docker.com/engine/network/packet-filtering-firewalls/)
