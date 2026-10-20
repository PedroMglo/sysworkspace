# Sistema operativo e conta global

Este domínio observa Fedora/kernel/boot, contas locais, configuração persistente
e atualizações. Gere também ambiente e utilitários globais já declarados:
`home/.config/environment.d/`, btop e o desktop-doctor. A instalação é do gestor
HOME; pacotes e unidades pertencem aos respetivos gestores. Boot e utilizadores
observados não são adotados como configuração desejada.

Consultar `list system`, `paths --domain system`, `audit` e `coverage --live`.
`inspect boot`, `paths boot` e `boot --json` localizam fontes externas e distinguem
tokens do arranque atual, inputs kernel-install, atribuições GRUB e entradas BLS.
Procedimentos, fronteiras e recuperação em [BOOT](BOOT.md). Não há deployment ou
adoção declarativa desses recursos. A leitura não executa ferramentas de boot.
O audit guarda só parâmetros de kernel selecionados, nomes de boot/configuração,
metadados de atualização e contas sem shadow, GECOS ou credenciais. Não altera
bootloader, initramfs, UID, permissões de contas ou definições de atualização.

Alterar a fonte indicada por paths, rever `plan --layer home` e validar os testes.
Para um novo recurso privilegiado definir primeiro o owner e o manifesto system;
não escrever em paralelo através de Ansible. Recuperação HOME e privilegiada em
[RECOVERY](../../docs/RECOVERY.md). O catálogo não promete reconstrução de boot,
particionamento ou contas apenas porque os respetivos nomes foram observados.
