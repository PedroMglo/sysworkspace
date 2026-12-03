# NVIDIA · perfis de retoma de um boot

Estado físico em 03-12-2026: ambos os canários foram retirados, sem adoção diária.
Nenhum qualificou suspensão com D3hot. No controlo legacy, a VRAM passou mas o
SSD USB perdeu a ligação: não é sucesso global da plataforma. Ver resultados,
cobertura e recuperação no
[relatório experimental](../../../docs/reports/2026-12-01-px13-ada-experiment.md#resultado-dos-controlos-s0ix0-e-procfs-legacy-3-de-dezembro).
Os comandos abaixo documentam o mecanismo; não reativar estado retirado nem
interpretar um carregamento correto como qualificação de retoma.

Este controlador reutiliza o mesmo módulo b058/RTD3 fisicamente qualificado para
preparar duas combinações **não qualificadas**. Não contém Ada, firmware,
suspensão, reinício, alteração de limites, rebuild de initramfs ou carregamento
no boot de preparação. Não altera o loader diário, a qualificação, a árvore
privada existente, opções NVIDIA, imagens stock ou política de atualizações.

| Perfil | Argumentos de módulo explicitamente acrescentados | Política real exigida após load |
| --- | --- | --- |
| `s0ix-zero` (default) | `NVreg_EnableS0ixPowerManagement=0` | S0ix 0 / DPM 3 / Preserve 2 / Notifiers 1 |
| `legacy` | `NVreg_UseKernelSuspendNotifiers=0 NVreg_PreserveVideoMemoryAllocations=1` | S0ix 1 / DPM 3 / Preserve 1 / Notifiers 0, interface procfs presente |

O perfil legacy muda os **dois** parâmetros acoplados para selecionar a
preservação procfs nativa com todas as alocações preservadas. Não desliga a
preservação de VRAM. A configuração existente S0ix=1 permanece intacta. A
presença do módulo/interface e os parâmetros corretos não provam uma retoma
bem-sucedida nem promovem qualquer combinação à utilização diária.

Pré-requisitos comuns: PX13 HN7306WV, PCI `10de:28a0` em `0000:c4:00.0`, kernel
`7.3.6-200.fc44.x86_64`/Build ID `5e01708db7500dec84d4fd9ba3d1be168095c012`,
core b058 e payload comprimido qualificado `3a10fe32…`. Preparação e armamento
exigem AC, bateria ≥50% e baseline carregado b058/S0ix 1/DPM 3/Preserve 2/
Notifiers 1, incluindo ao preparar legacy. Guardas técnicas não substituem a
coordenação humana dos workloads e da janela física.

Cada perfil tem destinos separados; não migra, modifica nem reutiliza o estado
do outro perfil:

| Perfil | STATE | LIB | Unidade | Entrada BLS |
| --- | --- | --- | --- | --- |
| `s0ix-zero` | `/var/lib/sysworkspace-nvidia-s0ix` | `/usr/local/libexec/sysworkspace-nvidia-s0ix` | `sysworkspace-nvidia-s0ix-canary.service` | `sysworkspace-nvidia-s0ix-zero-20261203` |
| `legacy` | `/var/lib/sysworkspace-nvidia-legacy` | `/usr/local/libexec/sysworkspace-nvidia-legacy` | `sysworkspace-nvidia-legacy-canary.service` | `sysworkspace-nvidia-legacy-20261203` |

Rever `prepare.py`, `load-canary.py` e a unidade do perfil selecionado. A identidade
inclui exatamente esses três ficheiros; o README não é executado. Passar sempre
o mesmo `--profile` a todas as operações de um ensaio. A omissão conserva a API
`s0ix-zero`. Usar caminhos absolutos com pkexec, que muda o cwd.

```sh
python3 /caminho/sysworkspace/scripts/benchmarks/nvidia-s0ix/prepare.py --profile legacy --print-source-identity
pkexec /usr/bin/python3 -I -B /caminho/sysworkspace/scripts/benchmarks/nvidia-s0ix/prepare.py prepare --profile legacy \
  --reviewed-sources-sha256 IDENTIDADE_LEGACY_REVISTA
pkexec /usr/bin/python3 -I -B /caminho/sysworkspace/scripts/benchmarks/nvidia-s0ix/prepare.py status --profile legacy
# Só depois de rever o estado/manifesto privado e coordenar a janela física:
pkexec /usr/bin/python3 -I -B /caminho/sysworkspace/scripts/benchmarks/nvidia-s0ix/prepare.py arm --profile legacy
```

As fontes atuais têm identidades novas. O primeiro ensaio S0ix, de identidade
`99c78e5d59babf8bbce977419ad0de79ed37a516639c8e56f473df25d3bedf0f`, foi retirado
antes desta extensão. O loader instalado e os recibos anteriores ficam
imutáveis. Para consultar/gerir esse estado antigo usar a cópia exata revista
arquivada em
`local/px13-unlock-20261201/s0ix-zero-source-99c78e5d`, com os três ficheiros da
mesma revisão. Não contornar o erro de identidade, substituir o seu manifesto
ou sobrescrever os ficheiros antigos com as fontes novas.

`prepare` instala apenas o loader, a unidade e a BLS do perfil escolhido. Os
recibos STATE ficam root/0700; manifesto e markers são 0600. A unidade própria é
habilitada em sysinit, depois de remount e antes dos loaders anteriores e do
autoload. A sua invocação instalada inclui explicitamente `--profile`. Ambos os
perfis exigem `sysworkspace.nvidia_initfs=1`, que faz o loader diário declinar
este ensaio, mais exatamente um marcador específico:

```text
# s0ix-zero
sysworkspace.nvidia_initfs=1 sysworkspace.nvidia_s0ix_canary=1
# legacy
sysworkspace.nvidia_initfs=1 sysworkspace.nvidia_legacy_canary=1
```

Marcadores misturados, repetidos ou alheios são recusados. A nova BLS conserva
as imagens e todos os campos normais, acrescentando apenas os dois argumentos
e o título. O initramfs existente é inspecionado sem extrair nem reconstruir:
módulos NVIDIA, Ada, hooks ou firmware do desbloqueio impedem o ensaio. As
expansões de opções são revistas; initrd adicional de tuned é recusado.

O perfil legacy exige que `nvidia-suspend.service`, `nvidia-resume.service` e
`nvidia-hibernate.service` **já estejam enabled**. A preparação captura o cat
efetivo de cada unidade, incluindo drop-ins, e os hashes/links dos fragmentos,
do script `/usr/bin/nvidia-sleep.sh` e dos links em cada target `.wants`. Exige
o ExecCondition nativo `sh -c`/grep de `UseKernelSuspendNotifiers: 0`, a sequência
logger/script, Type=oneshot, WantedBy e ordenação nativos. Inclui os targets de
suspend, hibernate e suspend-then-hibernate da unidade de resume e o drop-in
genérico `10-timeout-abort.conf` quando presente. Armamento e loader repetem as
verificações; qualquer mudança ou unidade desabilitada bloqueia o carregamento.
O manifesto privado contém os hashes exatos para revisão antes de armar.

O controlador não inicia, habilita, desabilita ou altera essas três unidades
nativas. Só gere a unidade canário do perfil. O comportamento do script do
pacote permanece intacto: fgconsole guarda o VT, chvt 63 ocorre em suspend/
hibernate, escreve-se a interface procfs e resume restaura o VT guardado.
Não se troca este comportamento por uma sequência própria de suspensão.

`arm` repete hashes e a inspeção, exige o mesmo boot de preparação, saved_entry
e variáveis de boot intactos, ausência de BootNext e next_entry alheios. Cria o
marker próprio antes de selecionar apenas `grub2-reboot`; não reinicia. Uma falha
de armamento retém marker/recibo e exige rever/disarmar antes de continuar.

No boot seguinte o loader reserva um recibo exclusivo e consome o marker antes
de o interpretar. Recusa NVIDIA já carregado ou outro experimento ativo, kernel,
Build ID, hash, link ou configuração alterados. Fixa também todos os inputs da
qualificação original. Os inputs `/boot` são conferidos apenas antes de armar;
o loader cedo confere a identidade real do kernel e todos os inputs root.

O preview é a saída nativa de modprobe com a árvore existente e os argumentos
finais do perfil. A saída é congelada sem edição manual e comparada byte a byte
no boot. O recibo exige a política real completa em `/proc/driver/nvidia/params`
e a nota b058 do módulo carregado. Legacy exige adicionalmente o ficheiro
`/proc/driver/nvidia/suspend`. Um sucesso só significa
`loaded_unqualified_s0ix_zero` ou `loaded_unqualified_legacy`; não qualifica
retoma, preservação VRAM, residência RTD3 ou desempenho.

Erros de tentativa ficam no primeiro `<boot>.loader.json`; o marker reclamado
fica em `<boot>.loader-claimed`. Não há retry implícito, unload, reset ou rebind.
O autoload stock continua disponível. Se o boot falhar, selecionar a entrada
Fedora normal: sem os dois argumentos, a unidade própria é ignorada e o loader
diário conserva o comportamento anterior. Não usar o stock e1b9 como se fosse o
controlo b058, pois tem a regressão RTD3 já corrigida por este último.

Para cancelar/retirar apenas o perfil selecionado:

```sh
pkexec /usr/bin/python3 -I -B /caminho/sysworkspace/scripts/benchmarks/nvidia-s0ix/prepare.py disarm --profile legacy
pkexec /usr/bin/python3 -I -B /caminho/sysworkspace/scripts/benchmarks/nvidia-s0ix/prepare.py retire --profile legacy
```

`disarm` só limpa next_entry se ainda for o próprio e conserva o marker por
rename. Nunca apaga BootNext nem next_entry alheios. `retire` verifica os hashes,
desabilita apenas a sua unidade e renomeia a sua BLS para
`.conf.retired-sysworkspace`, fora do catálogo `.conf`. Retém loader, unidade e
dados, sem tocar no outro perfil ou nas unidades NVIDIA nativas. Se a retirada
ocorrer no boot experimental, o módulo ativo só muda no próximo boot normal.
Os outputs são T2, rever em 14 dias, sem eliminação automática; nenhuma remoção
de provas está incluída.
