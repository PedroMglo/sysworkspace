# Armazenamento e ficheiros

HOME contém preferências Dolphin/Yazi, menus KIO, o helper `ficheiros` e a unidade
udiskie. Os destinos mantêm-se em XDG; `manage.py` aplica as fontes declaradas em
files.json. Temas KDE/Matugen partilhados pertencem ao desktop e são localizados
pelo catálogo, sem segunda cópia de configuração.

Consultar `paths --domain storage`, `inspect ficheiros` e `audit --json`.
O audit observa blocos/montagens e fstab com campos selecionados, sem guardar
sources de rede, passwords, credentials=, UUIDs, discos de VMs ou conteúdo de
volumes. Montagens de runtime são DYNAMIC. Dados e backups pertencem aos seus
procedimentos/projetos; o inventário não os torna reproduzíveis.

Alterar preferências no Git, usar plan HOME e testar num HOME temporário.
Não desmontar discos nem executar ferramentas de escrita para validar esta camada.
Para novos requisitos de mount/ACL, definir um owner e recuperação antes de adotar.
[Operações](../../docs/OPERATIONS.md) · [Recuperação](../../docs/RECOVERY.md).
