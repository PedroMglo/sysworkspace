# Hardware e armazenamento

Grupos de pacotes hardware-ASUS/NVIDIA são explícitos. Fontes de energia, udev,
sysctl e overrides vivem no manifesto system e em `files/` e `selinux/`; variantes HOME em
`profiles/` deste domínio. `inspect hardware` identifica recursos e [HARDWARE](../../docs/HARDWARE.md)
explica consumidores, diagnóstico e recuperação específicos.

A auditoria observa drivers via sysfs sem nvidia-smi nem acordar intencionalmente
a GPU, estado energético, blocos/montagens sem UUID/serial e nomes de regras udev.
Não lê imagens, volumes, partições ou dados. Boot/Secure Boot, módulos e suspensão
não são considerados reproduzíveis apenas porque os respetivos pacotes existem.
As blacklists GPU observadas em boot e a relação com a política do pacote NVIDIA
estão no [contrato de boot](../system/BOOT.md#política-nvidia-observada-nesta-estação).

Alterar fontes/grupos após rever o hardware e validar com os testes isolados.
Não aplicar um perfil a outro computador sem escolher `portable` e rever caminhos.
Planos preservam destinos, ownership e SELinux; recuperação via gestor e
[procedimentos específicos](../../docs/HARDWARE.md). Não mudar boot/drivers nesta entrega.

## Parâmetros efetivos do kernel

```sh
sysworkspace list checks --json
sysworkspace inspect check:sysctl:vm.swappiness --json
sysworkspace drift --system-group performance --component check:sysctl:vm.swappiness --json
sysworkspace drift --system-group performance --component check:sysctl:vm.vfs_cache_pressure --json
```

Os verificadores derivam os escalares inteiros das fontes sysctl.d declaradas no
manifesto system. As duas fontes atuais repetem vm.swappiness=20; um só verificador
conserva evidência de ambas. Valores contraditórios ou grupos concorrentes falham
na construção do catálogo, antes de consultar o kernel. Não há segunda lista de
valores esperados. Os ficheiros continuam sob o gestor system e comparação normal
de conteúdo/modo/owner; os verificadores não escrevem nem aplicam parâmetros.

A leitura abre só a chave declarada em /proc/sys, sem invocar sysctl ou carregar
módulos. Symlinks, FIFO, respostas não escalares, falta de permissões e limites
produzem unknown. Uma diferença é effective-kernel-parameter e conta em
runtime_differences; não prova drift persistente, causa do override ou persistência
após reboot. A seleção performance continua opt-in. Não resolve a precedência de
todos os ficheiros externos nem aplica reconciliação automática.

O adaptador suporta deliberadamente apenas chaves pontuadas e inteiros escalares.
Globs, exclusões, prefixos opcionais, barras e valores múltiplos exigem extensão
explícita e testes, conforme a [sintaxe sysctl.d do systemd](https://www.freedesktop.org/software/systemd/man/262/sysctl.d.html).
Para alterar, editar a fonte mostrada em inspect/paths e rever o plano do grupo;
restaurar pelo journal do gestor e validar novamente o runtime. A prova automática
de valores após reboot continua distinta da recuperação dos ficheiros.

## CDI e áudio Bluetooth

`inspect nvidia-cdi` mostra o grupo opt-in, helper PCI e expectativas do doctor.
O grupo não muda drivers nem é selecionado por omissão. `inspect bluetooth-audio`
localiza a receita manual em `recipes/pipewire-hfp/`, hashes e recuperação. O plugin
é instalado num slot próprio da conta; os codecs do vendor não são substituídos.
