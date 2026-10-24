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
`inspect accounts`, `paths accounts` e `audit --probe accounts` distinguem grupos
persistentes/do processo e intervalos subid locais. [Conta de destino e restauro](ACCOUNTS.md)
explica pré-condições, fontes externas e recuperação sem adotar os privilégios observados.
O audit guarda só parâmetros de kernel selecionados, nomes de boot/configuração,
metadados de atualização e contas sem shadow, GECOS ou credenciais. Não altera
bootloader, initramfs, UID, permissões de contas ou definições de atualização.

Alterar a fonte indicada por paths, rever `plan --layer home` e validar os testes.
Para um novo recurso privilegiado definir primeiro o owner e o manifesto system;
não escrever em paralelo através de Ansible. Recuperação HOME e privilegiada em
[RECOVERY](../../docs/RECOVERY.md). O catálogo não promete reconstrução de boot,
particionamento ou contas apenas porque os respetivos nomes foram observados.

## Inputs de ambiente e diagnóstico da conta

app:account-environment referencia o input existente
[50-config-layout.conf](home/.config/environment.d/50-config-layout.conf), instalado
pelo gestor HOME em ~/.config/environment.d/. Só define GH_CONFIG_DIR e
STARSHIP_CONFIG, renderizados para o HOME escolhido. O primeiro aponta para a
configuração autenticada GitHub, que permanece privada; o segundo aponta para
a preferência Starship já declarada. Não há cópia de credenciais ou novo mapeamento.

O restante environment.d tem política administrativa de preservação: ficheiros
adicionais podem pertencer à conta ou a aplicações. O [contrato systemd v259](https://raw.githubusercontent.com/systemd/systemd/v259/man/environment.d.xml)
e o [generator](https://raw.githubusercontent.com/systemd/systemd/v259/src/environment-d-generator/environment-d-generator.c)
distinguem raízes, ordenação de nomes e ambiente exportado por serviços user.
Uma variável num ficheiro não prova o ambiente de toda a sessão, UWSM ou shell.
Não consultar show-environment, /proc/*/environ ou capturar diretórios para rever
estes dois caminhos; o inventário existente de nomes conserva a sua fronteira.

```sh
sysworkspace inspect account-environment --json
sysworkspace paths observed-config:environment.d --json
sysworkspace plan --layer home --component account-environment --profile portable
sysworkspace paths observed-config:desktop-doctor --json
```

Para alterar, editar a fonte selecionada e rever consumidores/precedência antes
do plano. O gestor HOME aplica e recupera somente o ficheiro escolhido com
backup; rollback não reverte ambientes já herdados por processos. Não executar
daemon-reload, import-environment ou reiniciar a sessão para validar metadados.
Os outros inputs precisam de revisão e recuperação próprias, sem exportar segredos.

Em 22-10-2026, o gestor instalou o input num HOME temporário, sem diferenças no
segundo plano. O generator nativo correu em Bubblewrap sem rede, HOME/ambiente da
conta ou inputs globais/vendor: confirmou os dois caminhos renderizados, depois
a precedência de um ficheiro sintético 90-. Rollback removeu apenas o input
declarado e preservou esse ficheiro externo. É prova de parser/instalação/recuperação
do candidato; não de herança ou funcionamento dos consumidores na sessão ativa.

O restante namespace desktop-doctor também é preservado. A implementação local
lê explicitamente HOME/.config/desktop-doctor/hardware.json; a
[fonte hardware](../hardware/home/.config/desktop-doctor/hardware.json) continua
no gestor HOME e domínio hardware. Cache e medições usam os seus caminhos XDG e
continuam locais. Não iniciar o diagnóstico geral, ler relatórios ou inferir
hardware a partir desta decisão; [procedimento GPU](../../docs/HARDWARE.md).

## Preferências procps da conta

O agrupamento diagnostico preserva o namespace procps na aplicação/utilizador,
sem acrescentar pacotes ou targets. O [manual top](https://man7.org/linux/man-pages/man1/top.1.html)
e o manual instalado procps-ng 4.0.6 descrevem configuração pessoal XDG/procps,
compatibilidade de input legado e entradas Inspect que leem ficheiros ou executam
comandos/pipelines. Não se inicia top, lê processos/comandos privados ou ativa
essas entradas para inventário. A política não prova o conteúdo ou raiz nativos.

inspect observed-config:procps e paths diagnostico localizam a convenção e os
gestores dos inputs anteriores. Para alterar preferências, confirmar privadamente
versão/input e fazer backup revisto; uma seleção publicável futura exige formato,
validação e recuperação próprios. O restante conteúdo continua local, sem captura
ou execução. Reverter a política não remove a configuração nem muda processos.

[ABRT e alertas SELinux](DIAGNOSTICS.md) têm políticas locais separadas dos
relatórios, credenciais de reporting e política efetiva do sistema. Consultar
metadados não executa eventos, importa interfaces ou envia dados.
