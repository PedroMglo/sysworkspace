# Integrações do sistema de origem

Estes ficheiros completam o inventário da máquina, mas **não são aplicados** por
`scripts/manage.py` nem por `scripts/packages.py`. Não contêm credenciais nem
estado de autenticação. Foram lidos no sistema em 23-09-2026.

## Proton e Tailscale

O serviço existente usa `/usr/local/sbin/proton-tailscale-routing`; a cópia em
`/usr/local/bin` não é a chamada pelo serviço nem pelo dispatcher.

| Ficheiro | Função |
| --- | --- |
| `usr/local/sbin/proton-tailscale-routing` | Acrescenta/remove as regras IPv4 5190 e 5200 para tráfego marcado do Tailscale |
| `etc/systemd/system/proton-tailscale-routing.service` | Aplica as regras no arranque; remove-as ao parar |
| `etc/NetworkManager/dispatcher.d/90-proton-tailscale-routing` | Reaplica após eventos da rede/VPN |
| `etc/dnf/repos.override.d/99-config_manager.repo` | Regista a exclusão dos pacotes Proton no repositório Terra |

A marca `0x80000/0xff0000` e a tabela Proton `245447468` são valores desta
integração. Antes de a reproduzir, comparar `ip -4 rule show`,
`ip -4 route show table 245447468` e as versões dos dois clientes. Não assumir
que estas regras cobrem IPv6 ou provam a ausência de fugas de tráfego.

Numa reinstalação, instalar os clientes opcionais e autenticar separadamente.
Configurar o Advanced Kill Switch na aplicação Proton e validar a conectividade.
Se a integração continuar necessária, guardar cópia de cada destino existente,
instalar o script/dispatcher com modo 0755 e a unidade com modo 0644, preservando
os mesmos caminhos relativos à raiz. Só então recarregar systemd e ativar
`proton-tailscale-routing.service`. Isto altera o routing de todas as sessões,
incluindo GNOME, e fica deliberadamente separado da restauração do desktop.

Para desfazer a integração, parar e desativar o serviço (o `ExecStop` remove
as duas regras), retirar o dispatcher e restaurar os ficheiros anteriores,
seguido de `systemctl daemon-reload`. Não remover ficheiros que já existiam
antes da instalação.

Se Terra estiver configurado, rever a exclusão específica de pacotes Proton
através de `dnf config-manager`; não substituir o ficheiro inteiro de overrides,
que pode entretanto conter outras opções. Sem Terra, esta exclusão é irrelevante.

## Aparência GTK partilhada com GNOME

`../manifests/shared-desktop-settings.json` regista oito valores GSettings que
as aplicações GTK herdam do utilizador: tema, ícones, cursor, fontes e botões.
O DMS e os ficheiros Hyprland não bastam para reproduzir esses valores numa
conta nova. O instalador não os escreve, porque também afetam o GNOME existente.

Para comparar, usar `gsettings get SCHEMA KEY`, com os campos do manifesto.
Caso se pretenda reproduzir esses valores numa conta nova, guardar primeiro os
valores atuais e aplicar cada um com `gsettings set SCHEMA KEY GVARIANT`.
As aspas do valor GVariant fazem parte do argumento; preservar o manifesto como
JSON ao automatizar este passo, evitando construir comandos de shell por concatenação.

Não se copia a base dconf inteira, perfis NetworkManager, dados Tailscale,
preferências privadas do Proton, chaves, credenciais nem configurações de boot.
