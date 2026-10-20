# Discos e KeePassXC na barra

O KeePassXC voltou ao ícone StatusNotifier original. O clique e o menu seguem o
comportamento nativo da aplicação. O widget KeePassTray e o respetivo helper
foram removidos, bem como a dependência adicional declarada para esse helper.
O pacote PyNaCl já existia na máquina e não foi desinstalado. O cofre e os
fatores de autenticação não foram modificados.

O ícone USB usa a vista nativa `qs.Modules.ProcessList.DisksView` do DMS, com
as suas barras de ocupação, percentagens e estatísticas de leitura/escrita.
A lista mostra o modelo físico e o rótulo de cada volume externo, preservando
o componente instalado e o seu desenho. As linhas recebem uma área de clique
que acompanha a criação e reciclagem dos delegados nativos.
O espaço usado, total e disponível vem de statvfs no próprio volume montado;
o valor livre exclui blocos reservados. Não duplica bind mounts, não apresenta
leitores de cartões vazios nem pequenas partições reservadas/EFI nesta consulta.
Partições principais desmontadas ou sem sistema de ficheiros reconhecido
continuam visíveis, com a ocupação desconhecida indicada por um travessão.
Os nomes USB genéricos são resolvidos pelos IDs físicos na base usb.ids local;
não se fixam caminhos /dev/sdX nem se leem números de série.

A lista atualiza ao abrir e de cinco em cinco segundos enquanto está aberta.
Clique num volume montado abre-o no Dolphin, escolhendo a raiz do sistema de
ficheiros em vez de um bind mount de uma pasta de projeto. Num volume desmontado,
o clique mostra as ações disponíveis. O botão direito numa linha permite abrir,
montar/desbloquear e abrir, desmontar, remover em segurança ou consultar o volume
no utilitário Discos, se estiver instalado. Partições sem formato reconhecido
não recebem uma opção de montagem. O botão direito no ícone continua a abrir o
menu original udiskie. Periféricos sem armazenamento continuam nos seus painéis.

As fontes e os alvos são declarados em manifests/files.json. Aplicar apenas os
ficheiros alterados, com backup do gestor HOME. Para repor o ícone KeePassXC na
sessão, o filtro DMS_HIDE_TRAYIDS volta a conter apenas udiskie; retirar
keepassTray das barras e plugin_settings, recarregar as unidades e reiniciar
dms.service. Os ficheiros do widget/helper removido têm backup local separado,
com um transaction.json compatível com o rollback do gestor HOME.

Validação: inventário dos discos USB ligados comparado com lsblk e statvfs;
testes de identidade USB, espaço reservado/disponível e volumes desmontados.
As ações voltam a ler o inventário e verificam o diskseq do disco físico,
recusando dispositivos desligados ou nomes /dev/sdX reutilizados. Remover
desmonta os volumes antes de pedir power-off e interrompe-se após qualquer
falha; não usa desmontagem forçada. Montar/desbloquear usa o udiskie e só abre
o gestor de ficheiros após sucesso e nova validação. Os fatores de um volume
LUKS ficam no diálogo nativo. Testes cobrem estes casos e o bloqueio de pedidos
com identificação antiga. O layout vem do DMS instalado, sem cópia do desenho.

## Desligar o dock e recuperar de erros

Antes de desligar o cabo do dock, fechar aplicações que usem o SSD e usar a ação
de remoção segura. Se a desmontagem falhar por estar ocupado, resolver essa
utilização antes de retirar o cabo. Caches e perfis apontados para o disco por
symlink também dependem dele; deixar esses caminhos externos preservados.

Em 17/10/2026, a remoção manual do dock durante escritas deixou a montagem ext4
com `shutdown` e erros EIO. O `desktop-doctor` passa a detetar esse sinal através
de `/proc/self/mountinfo`, sem sondar ficheiros no volume e sem o acordar.
Uma montagem sem esse sinal não constitui prova de integridade do disco.

Recuperação pendente: voltar a ligar o SSD, confirmar a identidade do volume
(os nomes `/dev/sdX` podem mudar), identificar os processos que o usam e libertar
a montagem antiga de forma normal. Verificar o sistema de ficheiros apenas
quando estiver desmontado, com backup dos dados importantes, antes de decidir
qualquer reparação. Não executar `fsck` numa montagem ativa, desmontagem forçada
ou reparação automática. Os erros observados não provam avaria física do SSD.
