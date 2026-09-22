# Como o ambiente se liga

```mermaid
flowchart TD
    Login[Login existente] --> UWSM[UWSM / Hyprland]
    UWSM --> Lua[Configuração Lua modular]
    UWSM --> Services[graphical-session.target]
    Services --> DMS[DMS: painel, launcher, dock, lock, notificações]
    Services --> Overview[Quickshell: overview spatial]
    Services --> Support[OpenLogi, udiskie, nm-applet, Proton, IBus]
    Lua --> Native[Layouts / grupos / regras / atalhos nativos]
    Lua --> Helpers[Helpers GTK e CLI sob pedido]
    DMS --> Displays[Perfis ecrãs / dms.outputs]
    Overview --> Native
```

`hyprland.lua` carrega env/input, saídas, appearance/animations, preferências,
tiling, workspaces, regras de janelas/DMS, atalhos e autostart. `tiling.lua` contém
os quatro layouts e ações que variam com o layout. Não há plugin de tiling.
Os nomes dos workspaces atualizam-se por eventos; apps não são movidas por classe.

`quickshell/spatial` é o overview ativo, com previews enquanto está aberto,
pesquisa, arrasto entre workspaces, menu de contexto e janelas minimizadas.
Lê preferências e paleta DMS. Os defaults permitem arrancar antes de o DMS gerar
a cache de cores; não se versiona a cache inteira.

Serviços systemd usam o ciclo da sessão e `ConditionEnvironment=...Hyprland`.
DMS é o único dono de notificações/lock/OSD/painel. SwayNC e hyprpolkitagent estão
mascarados no snapshot para evitar duplicação; a autenticação é fornecida pelo DMS.
O NetworkManager secret agent é nm-applet; não se reproduzem rotas ou credenciais VPN.

`~/bin` contém controlos sob pedido e auxiliares existentes. Instalar o repositório
não cria nenhum daemon adicional nem watcher Git. Ferramentas antigas (Waybar,
Wofi, SwayNC, Hyprshell, overview anterior) estão em `archive/legacy-home`, só como
referência e **não são instaladas/iniciadas**. Os scripts de rollback antigos
dependem de backups locais históricos e também não são usados pelo instalador novo.

Os ficheiros legados `.conf` e alguns módulos de saída permanecem no snapshot para
preservar a estrutura dos gestores existentes. A cadeia ativa é a de Lua/DMS.
Não misturar opções hyprlang antigas com a API Lua de Hyprland 0.56.2.

Integrações externas opcionais: `hypr-docker` espera a instalação Docker já
existente (no original, `/usr/local/bin/docker` liga a `/usr/bin/docker`);
`nvidia-run` precisa de switcheroo-control e de drivers adequados. Instalar este
ambiente não instala/configura containers, Docker daemon, Tailscale ou drivers.
