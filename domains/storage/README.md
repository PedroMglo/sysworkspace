# Armazenamento e ficheiros

A [governação local](GOVERNANCE.md) acrescenta descoberta, lineage de processos,
políticas T0–T4, tendências limitadas, leases de builds e execução externa
fail-closed. O manifesto próprio separa esta integração das alterações HOME
concorrentes. Os relatórios privados não são configurações reproduzíveis.

[A entrada externa tesy-ssd](EXTERNAL-ENTRIES.md) conserva só a referência do link
local, sob preservação manual; destino, finalidade e dados não são adotados.

[Zram e swap em RAM](../hardware/ZRAM.md) têm inputs e riscos próprios de memória;
uma saída swap gerada não implica uma entrada fstab.

HOME contém preferências Dolphin/Yazi, menus KIO, o helper `ficheiros` e a unidade
udiskie. Os destinos mantêm-se em XDG; `manage.py` aplica as fontes declaradas em
files.json. Temas KDE/Matugen partilhados pertencem ao desktop e são localizados
pelo catálogo, sem segunda cópia de configuração.

O [diagnóstico do arranque do Dolphin](../../docs/reviews/2026-11-21-dolphin-startup.md)
regista a mitigação do ciclo de pastas com o terminal integrado: guardar o painel
fechado, preservando o restauro de separadores e o acesso ao terminal com `F4`.

Consultar `paths --domain storage`, `inspect ficheiros` e `audit --json`.
O audit observa blocos/montagens e fstab com campos selecionados, sem guardar
sources de rede, passwords, credentials=, UUIDs, discos de VMs ou conteúdo de
volumes. Montagens de runtime são DYNAMIC. Dados e backups pertencem aos seus
procedimentos/projetos; o inventário não os torna reproduzíveis.

Alterar preferências no Git, usar plan HOME e testar num HOME temporário.
Não desmontar discos nem executar ferramentas de escrita para validar esta camada.
Para novos requisitos de mount/ACL, definir um owner e recuperação antes de adotar.
[Operações](../../docs/OPERATIONS.md) · [Recuperação](../../docs/RECOVERY.md).

[Diretórios pessoais XDG](USER-DIRECTORIES.md) relaciona o mapa versionado,
xdg-user-dirs e o marcador local de locale. A ordem de inicialização importa:
restaurar o ficheiro não cria as pastas e o utilitário pode repor paths ausentes.

A [integração opcional do SSD](OPTIONAL-SSD.md) reúne unidade/helper/udev e fstab.
Templates de reconstrução têm paths consultáveis, mas permanecem MANUAL. Ansible
só prepara candidatos privados; não monta discos nem gere dados dos projetos.

[Montagens persistentes e recuperação](RECOVERY.md) descreve autoridade, validação
prévia com libmount e o cenário VM storage-mounts, limitado a um filesystem
sintético no guest. Não declara novas montagens no anfitrião.

## Entradas fstab e saídas systemd

A [unidade de integração do SSD](OPTIONAL-SSD.md#autoridade-manual-consultável--24-10-2026)
tem autoridade administrativa manual explícita e três candidatos consultáveis por
inspect/paths da própria unidade; os templates não passam a deployment.

`generated --json` e `dependencies generator-input:/etc/fstab --reverse --json`
localizam as unidades cuja propriedade SourcePath reporta /etc/fstab. O catálogo
marca a entrada MANUAL e as saídas confirmadas DYNAMIC. Não captura o conteúdo de
fstab nem transforma as montagens observadas em requisitos. A origem RPM do
systemd-fstab-generator identifica a ferramenta; não torna RPM dono de fstab.

Antes de alterar uma montagem, rever consumidores, disponibilidade do dispositivo,
permissões, SELinux e procedimento de arranque/recuperação. Preparar backup privado
do ficheiro com atributos e uma forma de o restaurar fora de uma sessão que dependa
da montagem. A sintaxe revista e um ensaio numa VM com discos descartáveis devem
preceder a aplicação; esta consulta não executa mount, umount, fsck ou ferramentas
de escrita. Caminhos, identidades e credenciais de storage não entram no Git sem
uma política explícita de seleção.

O rollback do gestor system cobre apenas os alvos que o seu manifesto declara;
fstab continua fora dele. A [decisão administrativa explícita](RECOVERY.md#preservação-administrativa-do-input--24-10-2026)
revê a retenção local sem declarar montagens ou valores; é consultável pelo input
e pelas unidades geradas. Repor manualmente um backup não reverte por si o estado
das montagens ou do arranque. Essa reconciliação exige procedimento e autorização
adequados ao recurso. A reprodução/recuperação integral de storage permanece
pendente; [serviços](../services/README.md#unidades-geradas-e-configurações-de-origem)
explica os limites dos metadados.
