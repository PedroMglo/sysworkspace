# Discos e KeePassXC na barra

O KeePassXC voltou ao ícone StatusNotifier original. O clique e o menu seguem o
comportamento nativo da aplicação. O widget KeePassTray e o respetivo helper
foram removidos, bem como a dependência adicional declarada para esse helper.
O pacote PyNaCl já existia na máquina e não foi desinstalado. O cofre e os
fatores de autenticação não foram modificados.

O ícone USB usa a vista nativa `qs.Modules.ProcessList.DisksView` do DMS, com
as suas barras de ocupação, percentagens e estatísticas de leitura/escrita.
A alteração limita-se ao modelo da lista: em vez de nomes genéricos de pontos
de montagem, mostra o modelo físico e o rótulo de cada volume externo.
O espaço usado, total e disponível vem de statvfs no próprio volume montado;
o valor livre exclui blocos reservados. Não duplica bind mounts, não apresenta
leitores de cartões vazios nem pequenas partições reservadas/EFI nesta consulta.
Partições principais desmontadas ou sem sistema de ficheiros reconhecido
continuam visíveis, com a ocupação desconhecida indicada por um travessão.
Os nomes USB genéricos são resolvidos pelos IDs físicos na base usb.ids local;
não se fixam caminhos /dev/sdX nem se leem números de série.

A lista atualiza ao abrir e de cinco em cinco segundos enquanto está aberta.
O botão direito no ícone abre o menu original udiskie, com as ações de montar,
abrir, desmontar e remover. O udiskie mantém a montagem automática. Periféricos
sem armazenamento continuam nos painéis próprios da sessão.

As fontes e os alvos são declarados em manifests/files.json. Aplicar apenas os
ficheiros alterados, com backup do gestor HOME. Para repor o ícone KeePassXC na
sessão, o filtro DMS_HIDE_TRAYIDS volta a conter apenas udiskie; retirar
keepassTray das barras e plugin_settings, recarregar as unidades e reiniciar
dms.service. Os ficheiros do widget/helper removido têm backup local separado,
com um transaction.json compatível com o rollback do gestor HOME.

Validação: inventário dos discos USB ligados comparado com lsblk e statvfs;
testes de identidade USB, espaço reservado/disponível e volumes desmontados.
O helper passa a ser apenas de leitura; as ações ficam exclusivamente no
udiskie original. O layout é fornecido pelo componente DMS instalado, sem
uma cópia local do seu desenho.
