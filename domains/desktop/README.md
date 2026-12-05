# Desktop e conta

[Incidente dock/sessão/VPN de 25-10](../../docs/reviews/2026-10-25-dock-session-vpn.md):
crashes e modo seguro confirmados, eventos históricos separados do estado atual,
guardas propostas e limites dos ensaios. Não aplicar patches à sessão ativa nem
interpretar serviço ativo como ausência de falhas anteriores.

[Estado local da conta](PRIVATE-ACCOUNT-STATE.md): dconf, contas GNOME,
teclado/monitores, perfil LibreOffice e clientes privados preservados localmente,
sem exportar identidades, bases ou dados.

[Ambientes e interfaces alternativos](ALTERNATIVES.md): convenções XFCE/Thunar,
COSMIC/Nemo, Rofi/Waybar/Wofi e SwayOSD, com preservação local e sem adoção,
remoção ou inferência de sessão ativa a partir da baseline.

[Áudio da sessão](AUDIO.md): pacotes PipeWire/WirePlumber, proveniência das
unidades, preferências pavucontrol e proteção do estado privado PulseAudio;
o backport Bluetooth mantém gestão separada.

[UWSM e a sessão Hyprland](UWSM.md) relacionam o template RPM, a instância
observada e os três inputs HOME existentes. inspect/paths uwsm-session localizam as
fontes sem executar o ambiente, recompilar plugins ou reiniciar a sessão.

O **greeter** é o ecrã de início de sessão: o DMS Greeter apresenta a interface,
o greetd coordena a autenticação através de PAM e inicia a sessão escolhida.
O grupo session de [system.json](../../manifests/system.json) declara os seis
ficheiros dessa integração. As fontes ficam em files/ deste domínio, exceto
[PAM](../security/files/etc/pam.d/greetd), no domínio security. Os destinos
/etc/greetd e /etc/pam.d respeitam os contratos das aplicações. O helper
[restore-gdm](files/usr/local/sbin/restore-gdm) permite regressar ao GDM;
[recuperação](../../docs/RECOVERY.md) e [ensaio isolado](../../automation/testing/VM.md#pré-requisitos-gráficos-emulados-para-o-greeter)
distinguem a configuração preparada da autenticação e sessão efetivamente testadas.
`sysworkspace inspect greeter`, `paths greeter` e `dependencies greeter` reúnem
esses recursos sem repetir os seis mapeamentos do manifesto. Os pacotes conservam
o gestor packages, os ficheiros/ações system e o runtime systemd; a vista não adota
a cache ou identidades. `inspect greetd` continua a resolver o pacote existente.
O preview privilegiado é `sysworkspace plan --layer system --system-group session
--json`; mostra o comando sem o executar. `--component` no plano continua limitado
a HOME, conforme o contrato da CLI.
GDM faz parte de desktop-base como requisito do helper de recuperação já
versionado. A declaração permite reconstruir esse fallback sem depender da
presença de um inventário RPM anterior; instalar o pacote e escolher o serviço
de login continuam operações separadas dos gestores packages e system.

`manage.py` gere HOME por mapeamento source/target e perfis, com fragmentos INI/JSON/TOML,
preservação de pais externos e backup. Hyprland/DMS/Quickshell, shell e terminais
ficam em `home/` deste domínio; [arquitetura da sessão](../../docs/ARCHITECTURE.md) e
[guia detalhado](../../docs/DESKTOP-GUIDE.md) descrevem finalidade e dependências.

Consultar `inspect desktop`, `list desktop`, `status` e `audit` para autostart,
unidades e ambiente (só nomes, sem valores privados). O DMS pode reescrever os
ficheiros da sua integração. Cores e cursor usam seeds em `seeds/hypr/dms/`,
instalados apenas quando ausentes. binds-user.lua é o input persistente editado
pela UI, declarado e carregado depois do base. As regras persistentes usam um
fragmento em `fragments/hypr/dms/`, preservando o bloco automático da aplicação.
Layout tem dois inputs xray persistentes e fallback inicial no mesmo diretório;
geometria e alvos posteriores continuam a ser gerados pela aplicação.
O [contrato de geração e os limites atuais](GENERATED.md) distingue outputs de
ficheiros que também contêm inputs persistentes.
Os temas Kitty/WezTerm usam [seeds de terminal](../../docs/adr/0014-terminal-theme-seeds.md)
com destinos inalterados; os ficheiros de preferências continuam em home/.
`inspect` mostra overrides por perfil e fontes exatas.

`inspect mime` e `inspect qt-settings` reúnem associações e preferências Qt já
declaradas. O [mapa de preferências partilhadas](PREFERENCES.md) distingue as
chaves geridas do estado restante, precedência XDG, handlers e plugins efetivos;
inclui as fronteiras privadas de Proton/rclone sem lhes capturar configuração.

O [contrato Dux 2](../../docs/adr/0015-dux-namespace-migration.md) prepara os 24
mapeamentos/fontes canónicos, preferências convertidas e helper sem patches/cache
no layout novo. A sessão não foi alterada. Não seguir/remover aliases legados
para capturar o restante estado ou redirecionar journals antigos.
`inspect dux` e `inspect dms` resolvem o mesmo componente e os mesmos recursos.

`inspect app:shell` e `paths shell` reúnem o pacote Zsh, o .zshrc existente e
as ferramentas já declaradas. A fonte integral está em home/.zshrc deste domínio;
o gestor HOME mantém instalação, comparação, captura revista e recuperação.
`plan --layer home --component shell` seleciona .zshrc e a preferência Atuin;
não seleciona automaticamente outros inputs por serem lidos pela shell. Esta
associação corrige uma omissão de consulta, sem novos targets ou requisitos.
Drift continua a respeitar os grupos de pacotes escolhidos; um pacote fora deles
é excluded, não ausente. Rever paths/identidades/comandos antes de capturar .zshrc;
não executar source, hooks ou ferramentas de inicialização como diagnóstico.

Atuin usa fragments/atuin/config.toml: enter_accept é a preferência gerida e
sync.records é metadado só de criação. Capture copia apenas a preferência tipada;
cabeçalhos, contas, histórico e chaves continuam locais. O plano preserva o resto
do TOML; rollback continua por ficheiro completo e pode conflitar com edições da
aplicação. [Contrato e runtime](../../docs/adr/0016-partial-toml-preferences.md).

O Atuin 18.12.1 instalado aceitou o fragmento composto com estado privado
sintético em Bubblewrap e recusou enter_accept com tipo inválido no mesmo path.
O teste preserva campos não geridos, prova reaplicação/rollback e nunca executa
o código de integração gerado ou abre histórico real. Isso valida consumo/parser;
teclas, execução de comandos e sincronização continuam fora dessa prova. A
documentação upstream atual descreve um layout mais recente; confirmar versão
e paths antes de migrar dados, sem alterar os da estação para acompanhar defaults.

Alterar a origem revista e usar `manage.py plan --profile portable --target-home
/tmp/ensaio-home`. A suite aplica, verifica idempotência e recupera HOME temporário.
Não executar scripts capturados durante testes. [WORKSTATION](../../docs/WORKSTATION.md)
explica captura, passos locais e limites; [RECOVERY](../../docs/RECOVERY.md) explica backup.

O autostart XDG pode produzir unidades dinâmicas. Consultar `generated --json`
para relacionar a saída com o resource ID da entrada HOME declarada, sem copiar
fragmentos de /run nem capturar ficheiros privados. Alterar a fonte desktop
mapeada por files.json e rever o plano HOME; isso não autoriza reiniciar a sessão.
[Unidades geradas](../services/README.md#unidades-geradas-e-configurações-de-origem)
separa entrada, generator documentado, origem RPM e frescura dos metadados.

## Companions e portais

`inspect companions` reúne preferências Coucou, atalhos e arranque. O fork fica
referenciado em `recipes/coucou-fork.json`; o código/build permanece no projeto.
[Instalação e ativação atuais](COUCOU.md), [histórico de voz](../../docs/COUCOU-VOICE-SESSION.md). O drop-in
do portal KDE conserva o tema específico do backend sem mudar o tema das apps.

`home/.local/bin/ia-barra` é o wrapper global da barra de sessões. A conciliação
seletiva de 642d74b conserva a ação focus sem iniciar outra sessão e exige uma
janela identificável quando várias partilham o mesmo PID. Os testes simulam
inventário e chamadas do compositor; não leem conversas nem operam a sessão real.
O wrapper instalado coincidiu por SHA-256 com a fonte revista em 21-10.
O launcher Coucou e o helper DMS têm agora fontes próprias neste domínio e
mapeamentos HOME. O prefixo manual é preparado separadamente; o RPM permanece
fallback e a revisão exata da fonte mochi.25 ainda está pendente. A conciliação
verificou os bytes selecionados, sem aplicar preferências nem reiniciar a app.

## Pesquisa de ficheiros (Dux Search)

`home/.config/dsearch/config.toml` é a configuração revista do `dsearch.service`
usado pelo launcher DMS. Indexa o HOME até profundidade 6, com 4 workers, e
exclui resultados de experiências, SDKs vendorizados, workspaces ignorados e o
alias legado do repositório (`results`, `google-cloud-sdk`, `local`, `worktrees`,
`graphify-out`, `artifacts`, `models`, `fedora-hyprland`). Medição de 05-12-2026
numa reindexação completa: 144 413 → 37 015 ficheiros, 3 min → 50 s, ~463 s →
~133 s de CPU, pico de memória 3,8 → 1,5 GB e índice 1,5 GB → 454 MB. O índice
em `~/.cache/danksearch` é regenerável e não é capturado. Após alterar a fonte:
`sysworkspace apply --layer home`, `systemctl --user restart dsearch` e
`dsearch index generate`; confirmar com `dsearch index status`.

## Restante estado Hyprland, Quickshell e Matugen

app:desktop-session-state reúne três decisões administrativas de preservação,
sem pacotes, targets ou escritor exclusivo. Os subconjuntos declarados mantêm
fontes/gestores, perfis, seeds, fragmentos e regras de geração. Consultar os
namespaces observados para localizar esses subconjuntos; a decisão não executa,
captura ou promove configurações adicionais a requisitos de instalação.

| Namespace | Contrato de consulta e limites |
| --- | --- |
| hypr | A [documentação Hyprland](https://wiki.hypr.land/Configuring/Start/) localiza o input Lua em XDG. Os includes e integrações declarados mantêm revisão própria; nomes/presença não provam código carregado ou o autor de outros ficheiros. Plugins, Lua adicional e projetos continuam externos. |
| quickshell | O [contrato Quickshell 0.2.1](https://quickshell.org/docs/v0.2.1/guide/introduction/) distingue procura XDG, configurações com shell.qml, -c e caminho explícito -p. O subconjunto spatial existente mantém o gestor HOME; outras shells/código QML não são capturados ou iniciados. |
| matugen | A [fonte upstream](https://raw.githubusercontent.com/InioX/matugen/main/src/util/config.rs) admite caminho explícito e default de plataforma. Os dois inputs declarados continuam HOME; templates/hooks adicionais, imagens e caches ficam locais. A referência não prova igualdade com o binário instalado, flags ativas ou outputs gerados. |

```sh
sysworkspace paths observed-config:hypr --json
sysworkspace paths observed-config:quickshell --json
sysworkspace paths observed-config:matugen --json
sysworkspace inspect desktop-session-state --json
```

Para alterar, selecionar o recurso indicado por paths e seguir o seu gestor/
procedimento; uma mudança pode executar código ou regenerar outputs e exige
revisão dos consumidores. Backup/rollback HOME cobre só os ficheiros selecionados,
com conflitos de edições posteriores; restantes configurações precisam de backups
e recuperação próprios. Não iniciar geradores/hooks, fazer reload do compositor ou
executar Lua/QML para verificar esta política. Coucou/Mochi/DMS continuam sem
reconciliação nesta revisão. [Inputs e outputs](GENERATED.md).

Na continuação UX, `guided_write_holds` em `manifests/catalog.json` bloqueia
operações guiadas nos membros HOME de `companions` e `dms`, incluindo inputs
partilhados. É uma restrição do novo percurso, distinta da classificação e dos
gestores históricos: as diferenças continuam visíveis, sem prometer que o estado
local corresponde ao Git. Não captura projetos nem executa geradores. Rever a
política e a seleção de campos antes de levantar esta restrição; não contorná-la
aplicando um grupo maior.
