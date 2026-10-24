# Zram: memória comprimida, inputs e recuperação

O componente zram reúne o programa gerador, o template de preparação e a saída
dev-zram0.swap observada. Os caminhos e o procedimento vivem neste domínio;
as aplicações e o systemd conservam os caminhos Linux. O gestor é EXTERNAL,
sem fonte desejada do input ou pedido novo de instalação/ativação. A saída
continua DYNAMIC: não copiar o ficheiro gerado de /run para /etc.

## Consultar e compreender

```sh
sysworkspace inspect zram --json
sysworkspace paths zram --json
sysworkspace dependencies zram --mermaid
sysworkspace inspect service:system:dev-zram0.swap --json
sysworkspace boot --json
```

As quatro primeiras consultas usam o catálogo e observações datadas. boot lê
fontes explícitas selecionadas: systemd.zram sem valor ou com 0/1 passa agora
pela allowlist. Outros valores são omitidos e assinalados pelo nome da opção;
ocorrências repetidas não são reduzidas a uma política efetiva. Não lê comandos
dos inputs zram. Valores omitidos, ausência de uma opção ou falha de leitura não
provam o tamanho da swap, o comportamento do próximo boot ou ausência do recurso.

O [manual do generator v1.2.1](https://github.com/systemd/zram-generator/blob/v1.2.1/man/zram-generator.md)
descreve a geração de unidades para dispositivos de RAM comprimida, a preparação
por systemd-zram-setup@ e o carregamento do módulo. Reiniciar a preparação recria
o dispositivo, pode deslocar páginas de swap para outra memória e perde conteúdo
de um filesystem zram. Não é uma validação de leitura nem uma operação trivial
de aplicar configuração. Uma swap existente não é por si drift permanente.

## Onde configurar e quem gere

| Localização | Responsabilidade e limite |
| --- | --- |
| /usr/lib/systemd/system-generators/zram-generator | Programa associado ao RPM zram-generator. Não é o dono dos overrides administrativos. |
| /usr/lib/systemd/system/systemd-zram-setup@.service | Template vendor; estado por instância e efeitos do dispositivo são separados. |
| /usr/lib/systemd/zram-generator.conf e .conf.d | Inputs vendor, sob RPM/DNF quando associados a pacotes. |
| /usr/local/lib/systemd/zram-generator.conf e .conf.d | Inputs locais convencionais; presença e proprietário exigem revisão. |
| /etc/systemd/zram-generator.conf e .conf.d | Administração local, sem fonte Git atualmente declarada. |
| /run/systemd/zram-generator.conf e .conf.d | Inputs transitórios possíveis; não promover automaticamente a configuração persistente. |
| /proc/cmdline | Argumentos do arranque atual; o output boot preserva só valores públicos selecionados. |

O [contrato de configuração v1.2.1](https://github.com/systemd/zram-generator/blob/v1.2.1/man/zram-generator.conf.md)
inclui ficheiros principais e drop-ins, estes com precedência sobre o principal
e ordenação por nome. systemd.zram pode sobrepor a política de ficheiros. As
opções podem referenciar dispositivos de writeback, montagens e comandos set!;
preservar parâmetros privados e não invocar o parser/generator como diagnóstico.
O modo de teste documentado não é uma garantia geral de ausência de efeitos.

## Baseline selecionada — 24-10-2026

A consulta RPM encontrou zram-generator e zram-generator-defaults 1.2.1-5.fc44,
com systemd 259.10-1.fc44. A inspeção dos oito caminhos explícitos de configuração
encontrou dois ficheiros regulares: /usr/lib/systemd/zram-generator.conf e
/etc/systemd/zram-generator.conf. Os outros dois ficheiros principais e os quatro
diretórios de drop-ins estavam ausentes nessa leitura, sem inspeção recursiva.
O ficheiro vendor associa-se a zram-generator-defaults e o seu hash coincide com
o cabeçalho RPM local. A leitura selecionada do arranque atual não encontrou
ocorrências systemd.zram, sem inferir daí defaults ou ausência de zram.
Isso não verifica assinatura, histórico ou conteúdo efetivo
do override /etc, cujo texto não foi lido/capturado. Metadados privados em
local/zram-inputs-current-readonly.json; não são uma fonte de instalação.

SourcePath não reportado na saída observada continua desconhecido. O catálogo
não inventa uma relação generated-from para /etc ou /usr, nem fecha a revisão
de política apenas por localizar estes candidatos. Alias e socket SSH têm
[inputs próprios](../security/SSH-LOCAL.md); não são atribuídos a zram ou fstab.

## Alterar, validar e recuperar

Primeiro definir a intenção de memória/swap e o responsável por cada override.
Uma adoção futura exige fonte pública revista no Git, destino explícito e um
único writer. Não restaurar uma cópia vendor antiga sobre atualizações do RPM.
Guardar o input anterior e atributos num backup privado antes de mudar valores;
fontes de writeback e comandos continuam fora de uma captura genérica.

Preparar candidato e plano, verificando RAM disponível, consumidores, dispositivos,
requisitos de boot e acesso de recuperação. Testar sintaxe e efeitos numa VM
descartável antes de uma aplicação autorizada. Não executar swapoff, mkswap,
restart, reload, escrita sysfs ou reboot na estação para provar esta consulta.
O ensaio de fstab/Btrfs em storage não prova compressão, pressão de memória,
hibernação, writeback ou recuperação de zram.

Repor o input e restaurar o estado de memória são operações distintas. Os journals
system atuais não gerem estes inputs; não prometem recuperar páginas de swap ou
conteúdo transitório. A alteração real requer procedimento de arranque/recuperação
adequado ao caso. Reverter o catálogo ou a allowlist apenas reverte as consultas,
sem modificar o dispositivo. [Boot](../system/BOOT.md) e
[recuperação geral](../../docs/RECOVERY.md) conservam os contratos existentes.
