# Ambientes e interfaces alternativos observados

Alternate-desktop-state reúne decisões de preservação do estado local,
com metadados autoritativos em applications.json. A presença destes nomes na
baseline não declara intenção de instalação, sessão ativa, serviço redundante
ou ficheiro obsoleto. O utilizador confirmou em 23-10-2026 a preservação dos dez
namespaces iniciais como estado local observado. As duas decisões administrativas
posteriores para Swaync/nwg-displays estão separadas abaixo. Até existirem preferências selecionadas e revistas, não
há fontes desejadas ou deployment deste componente. Nada é removido ou lançado.

```sh
sysworkspace inspect alternate-desktop-state --json
sysworkspace paths alternate-desktop-state --json
sysworkspace inspect observed-config:Thunar --json
sysworkspace inspect observed-config:xfce4 --json
sysworkspace inspect observed-config:cosmic --json
sysworkspace inspect observed-config:waybar --json
```

Paths apresenta locais convencionais, com source=null e deployment=false;
não prova a raiz nativa/XDG ou o seu conteúdo. O componente não tem plano HOME
ou requisitos de pacotes. Os gestores já declarados de outros componentes
mantêm os seus contratos; a decisão não cria outro writer.

| Namespace | Autoridade documentada e limites |
| --- | --- |
| Thunar | A [fonte do plugin UCA](https://raw.githubusercontent.com/xfce-mirror/thunar/master/plugins/thunar-uca/thunar-uca-model.c) lê/grava Thunar/uca.xml. Ações personalizadas podem executar comandos; não são importadas ou iniciadas pelo inventário. |
| xfce4 | O [backend xfconf](https://github.com/xfce-mirror/xfconf/blob/master/docs/spec/perchannel-xml.txt) tem canais XML no diretório XDG e políticas de sistema. A plataforma gere esses canais; não se assume que um XML observado esteja carregado ou possa ser substituído em concorrência com o daemon. |
| cosmic | [Cosmic Config](https://pop-os.github.io/libcosmic/src/cosmic_config/lib.rs.html) distingue configuração por aplicação/versão, defaults e estado separado. Essas convenções não identificam a versão/raiz efetiva desta conta ou uma instalação desejada. |
| cosmic-initial-setup-done | A [aplicação de setup](https://github.com/pop-os/cosmic-initial-setup/blob/master/src/main.rs) lê/cria este marcador relativo ao HOME. Não o reproduzir noutra conta para simular que o setup foi concluído; presença não prova autoria ou momento histórico. |
| nemo | A [fonte Nemo](https://raw.githubusercontent.com/linuxmint/nemo/master/libnemo-private/nemo-file-utilities.c) distingue configuração local, scripts em dados e outras preferências. Não se capturam scripts, histórico, documentos, ligações ou GSettings em bloco. |
| nemo-compare.conf | A [extensão](https://github.com/linuxmint/nemo-extensions/blob/master/nemo-compare/src/utils.py) pode gravar o ficheiro ao carregar/guardar e selecionar executáveis. Um import não é um diagnóstico read-only adequado. |
| rofi | A [configuração Rofi](https://github.com/davatorium/rofi/blob/next/CONFIG.md) admite config.rasi, temas e imports. A política preserva inputs do utilizador, sem executar dumps, imports ou módulos para descobrir preferências. |
| swayosd | A [fonte de configuração](https://raw.githubusercontent.com/ErikReider/SwayOSD/main/src/config/user.rs) admite config.toml XDG, fallback de sistema e caminho explícito. Servidor, backend, regras e controlo de volume/brilho exigem decisões separadas; não são ativados. |
| waybar | O [contrato Waybar](https://github.com/Alexays/Waybar/wiki/Configuration) admite config/config.jsonc, includes e comandos em módulos. Não se inferem redundância com DMS ou serviços ativos apenas pelo nome. |
| wofi | O [manual upstream distribuído pelo Debian](https://manpages.debian.org/unstable/wofi/wofi.1.en.html) documenta inputs XDG, camadas de sistema e caminhos explícitos. Não prova uma versão Fedora instalada ou a ausência de binários manuais. |

As referências identificam contratos públicos; não provam quem escreveu estes
ficheiros na estação. A consulta RPM de 23-10 não encontrou o pacote wofi naquela
base, sem demonstrar ausência do namespace ou de outra instalação. Os conteúdos
nativos não foram lidos, seguidos por symlink, copiados ou executados nesta revisão.
As classificações da baseline conservam-se e não se criou uma captura nova.

## Swaync e nwg-displays

A revisão posterior preserva também estes dois namespaces, sem novos pacotes ou
targets. [SwayNotificationCenter](https://raw.githubusercontent.com/ErikReider/SwayNotificationCenter/main/README.md)
documenta config.json/estilo XDG e comandos/scripts. Não recolher notificações,
executar ações, iniciar o daemon/cliente ou fazer reload para validar esta política.
A máscara e o drop-in systemd já declarados conservam HOME: a consulta selecionada
de 23-10 confirmou quatro targets das máscaras Swaync/Hyprpolkitagent iguais ao
Git, sem alterar ativação. Essa prova não declara toda a política de notificações.

[nwg-displays](https://github.com/nwg-piotr/nwg-displays) distingue o JSON de
preferências do GUI dos outputs de monitores/workspaces e admite destinos explícitos.
A sua execução pode aplicar mudanças no compositor; não é usada como diagnóstico.
Não atribuir-lhe outputs da sessão ou conflito com outros gestores apenas pelo
namespace observado. Fontes declaradas mantêm os seus escritores, e a exclusão
da reconciliação DMS/Coucou continua em vigor. Não modificar includes ou displays.

Para alterar uma preferência, identificar primeiro a aplicação/versão, o input
efetivo e eventuais escritores. Uma adoção declarativa precisa de seleção explícita,
fonte publicável, plano, validação isolada e recuperação; a política atual protege
o restante estado. Alterar defaults de sessão, ativar um daemon ou executar scripts
não decorre da consulta. Não substituir configurações de projetos.

O sysworkspace não restaura estes conteúdos locais através de rollback HOME.
Preferências/dados privados requerem backup privado revisto e recuperação própria
da aplicação; em contas novas, reconstruir os inputs suportados e rever migrações
antes de ativar uma alternativa. Os mecanismos HOME existentes continuam a cobrir
apenas os ficheiros selecionados das suas transações. Não há limpeza automática.

## Hyprshell

A decisão administrativa posterior preserva também hyprshell. O
[README upstream](https://github.com/H3rmt/hyprshell/blob/hyprshell-release/README.md)
descreve o switcher/launcher, ações, integração Hyprland e recarga de preferências.
Não o iniciar, executar plugins ou gerar configurações para inventário. O
[guia de configuração](https://github.com/H3rmt/hyprshell/blob/hyprshell-release/docs/CONFIGURE.md)
avisa que está desatualizado; as convenções documentadas não provam formato,
versão ou caminho efetivo na estação. Config generate/edit pode escrever e ativar
integrações; mesmo um check precisa de revisão do input e efeitos antes de uso.

Em 23-10, a consulta RPM não encontrou o nome exato hyprshell. Isso não prova
ausência de instalação manual, namespace obsoleto ou redundância com DMS.
Não se leu estado local, mudou compositor, removeu configuração ou instalou
pacotes. A política reutiliza o procedimento de preservação/recuperação acima;
não muda os inputs geridos de outros componentes ou a exclusão Coucou/DMS.
