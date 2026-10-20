# Hardware e armazenamento

Grupos de pacotes hardware-ASUS/NVIDIA são explícitos. Fontes de energia, udev,
sysctl e overrides vivem no manifesto system e em `files/` e `selinux/`; variantes HOME em
`profiles/` deste domínio. `inspect hardware` identifica recursos e [HARDWARE](../../docs/HARDWARE.md)
explica consumidores, diagnóstico e recuperação específicos.

A auditoria observa drivers via sysfs sem nvidia-smi nem acordar intencionalmente
a GPU, estado energético, blocos/montagens sem UUID/serial e nomes de regras udev.
Não lê imagens, volumes, partições ou dados. Boot/Secure Boot, módulos e suspensão
não são considerados reproduzíveis apenas porque os respetivos pacotes existem.

Alterar fontes/grupos após rever o hardware e validar com os testes isolados.
Não aplicar um perfil a outro computador sem escolher `portable` e rever caminhos.
Planos preservam destinos, ownership e SELinux; recuperação via gestor e
[procedimentos específicos](../../docs/HARDWARE.md). Não mudar boot/drivers nesta entrega.
