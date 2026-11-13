# Ethernet de uma dock USB/Thunderbolt

O perfil deve identificar a placa pelo MAC permanente, consultado com
`ethtool -P INTERFACE`, em vez de depender do nome atribuído à interface. Na
estação, a mesma placa apareceu como `eth0`, `enp100s0u1u4u1` e
`enp4s0u1u4u1`. Os três perfis guardados para esses nomes representavam uma só
ligação física.

O [contrato nativo do NetworkManager](https://networkmanager.dev/docs/api/latest/nm-settings-nmcli.html)
desaconselha `connection.interface-name` para Ethernet USB. O campo
`802-3-ethernet.mac-address` seleciona pelo MAC permanente sem mudar o endereço
da placa. Esta identidade fica no perfil privado; não a copiar para Git.

## Plano e aplicação dirigida

1. Consultar `nmcli device status`, os perfis Ethernet e os eventos da interface
   no journal. Confirmar carrier, MAC permanente e DHCP antes de atribuir uma
   falha ao driver. Verificar `GENERAL.AUTOCONNECT`: desligar um dispositivo pelo
   painel pode suspender a sua autoconexão até uma ativação explícita.
2. Guardar só os perfis Ethernet envolvidos num diretório privado em `local/`,
   com diretório 0700 e ficheiros 0600. Usar o keyfile nativo libnm e validar a
   leitura de volta; nesta intervenção os perfis só tinham connection, ethernet,
   ipv4, ipv6 e proxy, sem credenciais. Não generalizar este método a perfis com
   segredos. Registar também as métricas anteriores do Wi-Fi selecionado.
3. Comparar os perfis antes de consolidar. Neste caso, eram iguais salvo nome,
   UUID, interface e timestamp. Preservar um UUID existente e rever alterações
   adicionais se houver IP fixo, 802.1X, rotas ou outras diferenças.
4. Rever os valores das variáveis abaixo a partir da observação local. Alterar
   apenas o perfil escolhido:

   ```sh
   nmcli connection modify uuid "$dock_uuid" \
     connection.id 'Ethernet — Dock UGREEN' connection.interface-name '' \
     802-3-ethernet.mac-address "$dock_permanent_mac" \
     connection.autoconnect yes connection.autoconnect-priority 10 \
     ipv4.route-metric 300 ipv6.route-metric 300
   nmcli --wait 30 connection up uuid "$dock_uuid" ifname "$dock_interface"
   ```

5. Confirmar IP, gateway e a rota para o endpoint VPN. Se o Wi-Fi atual tem
   métrica inferior a 300, rever esse perfil segundo
   [LINK-PRIORITY](LINK-PRIORITY.md), guardar o valor anterior e usar 400/400.
   `nmcli device reapply "$wifi_interface"` aplica as métricas sem desligar o
   rádio; confirmar o resultado efetivo e o túnel, pois reapply pode falhar.
6. Depois de validar a ligação consolidada e o backup, apagar com
   `nmcli connection delete uuid UUID` apenas os dois perfis equivalentes
   revistos. Confirmar uma só entrada Ethernet e autoconexão do dispositivo.

As variáveis são valores privados revistos para a intervenção, não seletores
globais. Os perfis e as suas credenciais continuam sob gestão do NetworkManager.
Não reiniciar o NetworkManager, desligar a proteção VPN ou alterar interfaces de
containers para resolver este problema.

## Verificação e recuperação

Verificar carrier, estado NM, autoconexão, métricas IPv4/IPv6 e rota do endpoint
VPN com cabo e Wi-Fi ligados. Confirmar DNS e HTTPS pelo túnel. Uma reconexão
dirigida do perfil permite testar o percurso sem reiniciar a estação; não prova
a enumeração Thunderbolt num novo arranque. Após o próximo reboot, comparar o
UUID, o MAC e a autoconexão, mesmo se o nome da interface mudou.

O backup dos keyfiles é local e não é uma transação do gestor de ficheiros de
sistema. Para recuperar, rever mudanças posteriores e instalar apenas os
keyfiles selecionados em `/etc/NetworkManager/system-connections/`, como root,
modo 0600, com `restorecon` e `nmcli connection load CAMINHO`. Para o UUID que
ainda existe, consultar primeiro o seu ficheiro ativo e substituir esse caminho;
não criar dois ficheiros com o mesmo UUID. Para os UUIDs apagados, confirmar a
ausência antes de criar o respetivo ficheiro. O UUID existente recebe os valores
anteriores; os UUIDs apagados voltam a existir.
Repor só as métricas Wi-Fi alteradas e reativar explicitamente o perfil revisto.
Não recarregar ou restaurar todos os perfis em massa.
