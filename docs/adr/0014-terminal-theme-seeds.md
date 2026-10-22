# ADR 0014 — Temas de terminal com geração própria

Estado: preparado e ensaiado em isolamento; 21-10-2026. Sem aplicação nativa.

## Evidência e decisão

Os configs públicos do pacote dms mapeiam três outputs que files.json ainda
tratava como preferências estáticas capturáveis:

| Destino Linux preservado | Fonte inicial no Git |
| --- | --- |
| .config/kitty/dank-tabs.conf | domains/desktop/seeds/kitty/dank-tabs.conf |
| .config/kitty/dank-theme.conf | domains/desktop/seeds/kitty/dank-theme.conf |
| .config/wezterm/colors/dank-theme.toml | domains/desktop/seeds/wezterm/colors/dank-theme.toml |

Foram revistos matugen/configs/kitty.toml, configs/wezterm.toml e os três templates
de /usr/share/quickshell/dms/. O RPM identifica dms 2.0.0-1.fc44; a CLI dms-cli
tem a mesma versão e indica Dux Shell como origem. Matugen é 4.2.0-1.fc44.
O layout literal de kitty-tabs coincide com o snapshot, excetuando as substituições
de cores. Os outros dois outputs são paletas. As configurações de template são
evidência de escrita prevista; não provam execução histórica do gerador.

Escolhe-se reutilizar create-only do [ADR 0006](0006-application-output-seeds.md).
As três fontes movem-se fisicamente de home/ para seeds/, sem mudar bytes,
destinos ou modo inicial. capture=false e application_writer explicitam que o
gestor HOME só cria a ausência; DMS/Matugen gere conteúdo e modo posteriores.
As preferências Lua/kitty.conf, os templates de utilizador e outros inputs
declarados conservam a gestão. Não há outro writer nem outra cópia desejada.

O tema Konsole é um caso separado: o repo gere os inputs Matugen revistos e não
declara o output como ficheiro estático. Atuin e restantes configurações não são
tratados como outputs descartáveis.

## Migração e recuperação

1. Atualizar manifestos, fontes e gestor compatível em conjunto. Atualizar as
   associações de aplicação/documentação e validar hashes na fixture de revisão,
   sem alterar a baseline original da migração.
2. Consultar plan/paths. Um destino regular existente é preservado; ausência cria
   o seed. Links/tipos inseguros continuam recusados, incluindo pais externos.
3. Ensaiar criação, geração, segunda aplicação, captura e rollback em HOME
   temporário. Não aplicar à sessão, que pode consumir alterações imediatamente.

Os locks e journals/paths legados permanecem. Backups contêm os mesmos destinos
e estados normais, não dependem da nova pasta fonte. Uma regeneração posterior
bloqueia rollback normal; force continua explícito e foi usado só no fixture.
Um escritor antigo que ignore create-only não implementa esta política; usar o
gestor/manifesto revistos e não fazer downgrade durante operações pendentes.
Reverter a decisão exige rever fontes, manifesto e contrato em conjunto.

## Prova e limites

O cenário dms-outputs/colors passa a cobrir colors.lua e os três temas, além do
seed de cursor. DMS/Matugen reais geram quatro outputs no sandbox; o cursor não
é gerado por esse ensaio. A reaplicação preserva a geração e o rollback normal
a protege. Um controlo negativo recusa sucesso se só Hyprland for gerado.

A geração Kitty depende de o consumidor ser descoberto. O sandbox fornece
apenas um executável sintético kitty com exit 0, em PATH privado, sem cliente,
socket ou instalação no host. Renderer/templates são reais; disponibilidade,
renderização e reload do terminal não são provados. /usr fica read-only, o
ambiente/rede/sessão do host estão isolados e templates de utilizador desativados.

A fonte WezTerm carrega o seu tema em Hyprland. kitty.conf usa envinclude
KITTY_HYPRLAND_THEME; a origem/ativação desse input continua por confirmar.
[Semântica de envinclude](https://sw.kovidgoyal.net/kitty/conf/) e
[configuração WezTerm](https://wezterm.org/config/files.html). A classificação
dos outputs não preenche essa lacuna nem prova reconstrução da sessão gráfica.

### Kitty opcional e input manual — 22-10-2026

A consulta nativa RPM declarou kitty/kitty-kitten não instalados. O verificador
existente de binários confirmou ausência nos seis locais globais suportados,
sem executar programas ou seguir destinos externos. WezTerm foi confirmado por
RPM; packages.json/app:terminais não acrescentam Kitty como requisito. A variável
KITTY_HYPRLAND_THEME estava ausente no processo de diagnóstico, o que não prova
o ambiente de outras sessões/processos. Não se recolheram ambientes completos.

O contrato pretendido fica explícito em applications.json: Kitty é alternativa
opcional, com fallback autónomo e sem ativação automática do tema pelo restauro.
envinclude consome conteúdo de configuração de variáveis, não um booleano ou um
nome de ficheiro; o nome KITTY_HYPRLAND_THEME não impõe uma condição de desktop.
Não se encontrou esse export nas fontes Git ou nos diretórios vendor selecionados
de UWSM/DMS, sem generalizar a procura a todos os inputs da máquina. A origem
histórica continua desconhecida; não é necessária para reconstruir o fallback.

Foi corrigido apenas o comentário enganador de kitty.conf; todas as diretivas,
paleta, destinos, modos e políticas dos seeds permanecem iguais. A fixture de
migração conserva os hashes anterior/posterior e confirma essa revisão explícita.
Não instalar Kitty ou criar um export UWSM/global apenas para ativar uma alternativa
não selecionada. Uma adoção futura requer requisito/seleção próprios, revisão do
conteúdo permitido e parser/renderização nativos; não foi executado um parser
Kitty real nesta revisão. A geração com stub mantém o seu âmbito anterior.

Para alterar/recuperar o fallback, usar paths e o gestor HOME apenas no target
kitty.conf. Alterar um seed não reescreve outputs existentes. Uma ativação futura
tem de escolher explicitamente o âmbito do chamador, preservar outras sessões e
ter recuperação própria do ambiente/processos; rollback HOME não revoga ambientes
herdados. Não houve aplicação nativa, launch ou alteração de UWSM/Coucou/DMS.

## Extensão aos outputs Neovim

A revisão posterior de matugen/configs/neovim.toml confirma dois outputs
integrais: CONFIG_DIR/nvim/colors/dms.lua e
CONFIG_DIR/nvim/lua/lualine/themes/dms.lua. O primeiro contém uma paleta
interpolada, integração base46, leitura de preferências, IPC e watchers. O segundo
é um bridge lualine constante. Ambos têm escrita prevista pelo generator;
isso não demonstra uma geração histórica ou a sua ativação no editor.

Aplicar o mesmo contrato create-only/capture=false, com escritor Dux Shell /
Matugen. As fontes mudam fisicamente de domains/development/home/.config/nvim/
para domains/development/seeds/nvim/, mantendo bytes revistos, modo inicial e
destinos Linux. A edição canónica dms já preparada no seed de cores conserva-se;
não se reescreve o ficheiro ativo. As fixtures preservam a baseline e registam
contratos/caminhos antes e depois. Journals, locks e recuperação antigos não mudam.

O ensaio colors passa a exigir seis outputs e sete seeds, sem executar o editor.
Um canário temporário confirma que o generator escreveu cada output, mesmo que
um template constante produza os mesmos bytes do seed. A reaplicação e a recusa
de rollback após geração usam o gestor real; force só no HOME descartável.
Testes negativos rejeitam a falta de geração Neovim; fixtures preservam conteúdo
e modo existentes e impedem a sua captura. Não é criado um novo adaptador.

Há uma incompatibilidade por resolver no template público instalado: procura
settings.json sob o diretório literal «Dux Shell», enquanto Common/Paths.qml e
o mapeamento revisto usam dms. O seed revisto usa dms. O teste prova geração de
ficheiros e recuperação, não execução desses outputs, disponibilidade/configuração
base46/lualine, consulta IPC, watchers ou rendering. Não se altera o RPM instalado,
preferências DMS ou a sessão para contornar essa limitação. Uma atualização da
integração requer revisão própria antes de declarar o editor reconstruído.

## Extensão às paletas GTK e ao import GTK4

matugen/configs/gtk3-dark.toml e gtk3-light.toml do RPM dms 2.0.0-1.fc44 mapeiam
as paletas completas gtk-3.0/dank-colors.css e gtk-4.0/dank-colors.css. Os templates
gtk-colors.css/gtk-light-colors.css incluem os marcadores DMS e todas as definições
de cores. O snapshot revisto GTK3 só contém esse bloco; não há preferências
persistentes adicionais a mover desse source. Isto identifica capacidade de
escrita, não autoria de todos os bytes existentes na estação.

Mover o source GTK3, sem mudar bytes, para domains/desktop/seeds/gtk/dank-colors.css.
Usar create-only/capture=false e escritor Dux Shell / Matugen, preservando conteúdo
e modo existentes. A fonte inicial é partilhada com um novo target GTK4: o gtk.css
já versionado importa dank-colors.css, mas o manifesto não criava a paleta numa
instalação nova. O seed GTK4 precede o import no manifesto e elimina essa ausência
antes do generator arrancar. Não se copia estado observado nem se cria outra
fonte independente da mesma paleta. O gtk.css continua um input MANAGED.
Editar o seed só afeta ausências; as cores posteriores vêm dos inputs revistos
e do generator DMS. Preferências ou templates personalizados persistentes exigem
fontes/seleção próprias, sem transformar novamente a paleta gerada em input estático.

Os dois destinos Linux conservam os paths XDG. Backups/locks/journals antigos
continuam iguais; não há migração da sessão ativa. A fixture de política regista
a mudança GTK3 e a adição GTK4, sem alterar a baseline original. Um ficheiro
regular existente é preservado; links/tipos especiais continuam recusados.
Captura não lê os outputs. Regeneração posterior protege rollback normal;
force continua exclusivo de uma reposição explicitamente revista, nunca da sessão.

O ensaio colors cria nove seeds e o import persistente. DMS/Matugen reais geram
oito outputs nos modos dark e light dentro do Bubblewrap. Cada modo tem canários,
reaplicação idempotente e preservação do input gtk.css. Gtk.CssProvider GTK3/GTK4
reais carregam o fallback inicial e os dois resultados, sem display/sessão do host.
Retirar a paleta GTK4 só no fixture tem de produzir erro de importação. Resposta
ausente/malformada ou dependência GI indisponível nunca é aceite como esse controlo
negativo. O probe fica num módulo próprio, sem novo parser/reconciliador CSS.

A [API GTK4](https://docs.gtk.org/gtk4/signal.CssProvider.parsing-error.html)
separa warnings de erros e pode diferir parsing até à utilização. O teste cobre
carregamento/serialização imediatos, não widgets, cascade efetiva, fontes,
Libadwaita, rendering ou ativação do tema em aplicações reais. O cenário não
prova outros escritores DMS fora do percurso ensaiado nem gera o cursor.
Não instala PyGObject/GTK se faltarem, não altera preferências ou recarrega apps.
