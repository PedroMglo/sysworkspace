# UWSM e a sessão Hyprland

UWSM gere a sessão Wayland através do systemd do utilizador. O template
wayland-wm@.service suporta instâncias do compositor; o nome observado nesta
estação é wayland-wm@hyprland.desktop.service. O [upstream 0.27.1](https://github.com/Vladimir-csp/uwsm/blob/v0.27.1/README.md)
documenta templates, ambiente por desktop e configuração gerada para a sessão.
Isso não prova quais os comandos ou valores efetivos nesta máquina.

## Responsabilidades e fontes

```sh
sysworkspace inspect uwsm-session --json
sysworkspace paths uwsm-session --json
sysworkspace dependencies uwsm-session --json
sysworkspace inspect service:user:wayland-wm@hyprland.desktop.service --live --origins --json
```

uwsm-session é a vista completa. A consulta antiga uwsm conserva a seleção da
configuração da conta, limitada a env-hyprland, incluindo no plano HOME.
O componente em manifests/catalog.json reúne referências; cada gestor conserva
a sua autoridade. O pacote uwsm já é requisito de desktop-base em packages.json,
com instalação/atualização por DNF/RPM. O template vendor fica no pacote, sem cópia
Git para /usr/lib/systemd/user. systemd/UWSM conserva o runtime; este componente
não declara enablement nem transforma unidades geradas em fontes estáticas.

Três inputs já existentes são instalados por manage e files.json: env-hyprland,
o drop-in 20-hypr-plugins.conf da instância e o helper hypr-plugins-build. As fontes
ficam em home/ deste domínio, nos mesmos caminhos relativos à conta. O ambiente
é código shell; o drop-in contém ExecStartPre para o helper. Consultar os ficheiros
Git não os executa. Estado de compilação, repositórios/cache de plugins e efeitos
em GPU/ambiente não são capturados ou reconstituídos só por restaurar esses inputs.

O greeter tem [componente e procedimentos próprios](README.md). O ecrã de entrada,
a autenticação e a escolha da sessão não são provados pelo template da sessão já
carregada. Não conciliar Coucou/Mochi ou preferências DMS durante esta consulta.

## Observar uma instância sem renovar a baseline inteira

```sh
sysworkspace owners --instance wayland-wm@hyprland.desktop.service --scope user --json
# Publicar apenas depois de rever o resultado:
sysworkspace owners --instance wayland-wm@hyprland.desktop.service --scope user --write --json
```

O comando usa os adaptadores systemd/RPM existentes: exige Id exato, LoadState
loaded, Transient=no, NeedDaemonReload=no e FragmentPath igual ao template
convencional em /usr/lib/systemd/user ou system. Faz uma consulta RPM desse path e
volta a conferir as mesmas propriedades. Não procura outras instâncias, percorre
unit-paths, abre corpos/EnvironmentFiles, lê configurações privadas ou executa
programas da unidade. As duas leituras não são um snapshot atómico nem verificam
bytes, assinaturas ou o instalador histórico. Um erro preserva a baseline.

A publicação usa ownership.json, método rpm-loaded-instance-template e
loaded_template com path público e data próprios. As contagens/datas da enumeração
antiga e as outras entradas ficam intactas; a seleção não é um nome descoberto
por list-unit-files. Uma enumeração futura conserva seleções não enumeradas com
as datas antigas, sem as apresentar como novamente consultadas. Providers
ambíguos mantêm todos os candidatos; não se escolhe um RPM nem se assume ausência.

Sem --write, a consulta não altera o Git. --output pode guardar relatório privado.
--instance e --verify-shared são seleções distintas e mutuamente exclusivas;
--scope isolado continua recusado. A recolha normal conserva o seu âmbito.

A associação RPM publicada identifica apenas o fornecedor observado do template.
Os drop-ins HOME continuam com manage; o drop-in genérico vendor tem associação
separada a systemd na leitura live. Nenhum deles passa a ser o instalador histórico
ou gestor de todos os overrides. Fonte/ativação efetiva, conteúdos e runtime
continuam não verificados no catálogo offline.

## Alterar, validar e recuperar

Para alterar os inputs selecionados, editar as fontes encontradas por paths,
rever plan --component uwsm-session --layer home e usar os backups/rollback HOME existentes.
Esse plano seleciona os três inputs; não inicia a sessão, instala RPMs ou substitui
o template. Validar shell/unidade em isolamento e rever efeitos de ambiente,
compilação e arranque antes de uma aplicação deliberada. Não executar source,
daemon-reload, restart ou o helper de compilação como teste de inventário.

Alterações ao template/RPM, cliente UWSM, ativação ou entradas desktop exigem
procedimento nativo e ambiente de teste; remover os inputs não restaura o pacote
ou uma sessão em execução. Recuperação HOME cobre os inputs declarados, não
processos, plugins compilados, ambiente de aplicações, login ou identidade.
[Recuperação geral](../../docs/RECOVERY.md) distingue estes âmbitos.

O leitor deve ser atualizado antes de publicar o novo método. Leitores antigos
recusam a extensão fechada de observações, em vez de a confundir com um fragmento
ordinário. Para recuar o código, repor também o snapshot compatível ou retirar só
as entradas selecionadas novas a partir do histórico revisto. Não alterar datas
das entradas antigas. Os gestores diretos e journals/locks não mudam; recuperar
configuração nativa não depende desta observação opcional do catálogo.
