# Canário de compatibilidade init-fs · NVIDIA 620.73.04 / Linux 7.3.6

## Motivo e fonte

A captura stock real (9f4ef2d3, modo 3) ficou pronta antes do módulo. A +8,019902 s,
filp_open do config PCI devolveu ENOENT à thread nv-probe, PID 1049. Um evento
retido, 181 hits totais/zero misses, zero overruns/unparsed/cap/linha parcial,
cleaned=true. Raw SHA-256
`558bda508375bcf5b161da03f5f521a9576bade012b2e4a1ea7847f098eb2ad4`.
Raiz do PID1: dispositivo 40/inode 256, config presente; kthreadd: 4/1, ausente.
Registos preservados em /var/lib/sysworkspace-rtd3-experiment e local/; serviço
e ficheiros da captura filp_open foram retirados por hashes.

A [issue NVIDIA #1507](https://github.com/NVIDIA/open-gpu-kernel-modules/issues/1507)
descreve a regressão nullfs. A
[PR #1512](https://github.com/NVIDIA/open-gpu-kernel-modules/pull/1512), ainda
aberta na consulta de 01-12-2026, usa scoped_with_init_fs na abertura e conftests
dos exports. A cópia revista é do head
`c66b7b8abd779011b34ea6285487f0d1f5aa1f5a`, em nvidia-initfs.patch. Não se usa
o workaround unbind/rebind nem se remove uma verificação do driver. O kernel
local exporta userspace_init_fs GPL e fornece a API; o módulo é Dual MIT/GPL.

## Build e retenção

`build-initfs.py` usa exclusivamente o arquivo instalado por RPM Fusion, SHA
`6d4822fa08501868011a564f53712ae96f98f333ff2b7da2aed3c0514b53a444`, e preserva
o hunk kernel-open do set_driver_defaults.patch do SRPM instalado. Sem mudanças
de RM, firmware, limites, bibliotecas CUDA ou restantes módulos NVIDIA.

```sh
systemd-inhibit --what=sleep --mode=block --why=Sysworkspace-RTD3-build \
  python3 scripts/benchmarks/rtd3-boot/build-initfs.py
```

Build interno com flock exclusivo, dois jobs, GCC do kernel, sem instalar ou
chamar depmod. O runner de armazenamento atual só aceita Cargo; este build
nativo mantém lease/identidade/recibo próprios em .build, owner #47/#50, T2,
revisão em 14 dias sem eliminação automática. Preservar até recuperação stock.
Build frio 27,497 s; reutilização 0,662 s e SHA idêntico. Não é ganho da GPU.
Naked-return warnings do RM e BTF indisponível ficam no log para comparação
com o build stock, sem ocultar ou desativar mitigação do kernel.

Artefacto antes da assinatura:
`d528bfb31ca1cf00a8822acc5dfead1b776a8640e35b43bb03a88f99e7f1a9c9`;
Build ID `b0580187453e44f4e7e0d1725bd2adfc2967135e`. Vermagic, licença,
versão, depends, aliases, parâmetros declarados e nomes dos 96 exports iguais
ao stock. Isto não substitui o ensaio físico nem prova toda a ABI interna.

## Aplicação de um único boot

O proprietário autorizou experiências reversíveis e reinícios. Commits/hooks
ficam para o fim deste conjunto, por instrução posterior; fontes são revistas
antes da aplicação e hashes das cópias root ficam nos recibos privados.

1. Conferir fontes/artefacto, kernel Build ID, módulo stock carregado, AC,
   bateria suficiente e ausência de operações críticas. Guardar hashes de BLS,
   grubenv/default, kernel/initramfs e ficheiros stock do driver.
2. Em /usr/local/libexec/sysworkspace-nvidia-initfs root:root, 0755, instalar
   load-initfs.py revisto e uma árvore privada root/lib/modules/7.3.6-200.fc44.x86_64.
   Índices, kernel e restantes módulos são links para os caminhos stock exatos.
   Só extra/nvidia/nvidia.ko.xz contém o candidato. Não editar depmod/índices
   stock, nem criar cópias globais de SDKs. Preservar a assinatura normal akmods
   usando a sua chave local; nunca exportar a chave. O ficheiro próprio recebe
   o contexto SELinux modules_object_t do stock, sem mudar a política.
3. Conferir modprobe --dirname=<árvore privada> --set-version=<kernel>
   --show-depends nvidia: core candidato, softdeps e opções existentes. Fixar
   preview e hashes de entradas/índices/configuração no loader-armed 0600 do
   estado root. O loader confere boot, argumento, kernel/inputs/preview antes de
   carregar. Recusa se NVIDIA já está carregado. Regista retorno e Build ID/modo
   reais em <boot>.loader.json; não descarrega nem substitui um módulo ativo.
4. Instalar as três unidades fornecidas e capture.py no seu LIB anterior,
   com hashes. Habilitar apenas load e inhibit; passive é dependência do loader.
   Não iniciar no boot de preparação. armed do coletor: kernel/driver, expected_mode
   3, prepared_boot_id e revisão/hash das fontes. As guardas exigem exatamente
   sysworkspace.nvidia_initfs=1 e ausência de override NVreg_DynamicPowerManagement.
   Captura passiva notify começa antes do loader; este corre antes de modules-load/
   udev-trigger. Inibidor começa depois de logind e termina com a captura.
5. Nova entrada BLS própria sysworkspace-nvidia-initfs-20261201: mesmas imagens
   stock e apenas título/argumento próprio diferentes. Sem dracut ou firmware.
   O carregamento continua depois do switch_root. Conferir com grubby. Preservar
   saved_entry e exigir next_entry/BootNext alheios ausentes. Selecionar só
   grub2-reboot sysworkspace-nvidia-initfs-20261201. Revalidar antes do reboot.
6. Confirmar no boot seguinte cmdline, kernel e módulo efetivamente carregado
   pelo loader. Modinfo sem caminho continua a descrever o módulo stock em disco;
   não o confundir com a nota do módulo carregado. Preservar JSONL/claimed/loader
   e root receipt antes da limpeza. Falha de load não é resultado qualificado.

## Critérios e recuperação

Antes de adotar: default carregado 3 e Build ID candidato; pelo menos 20 samples
consecutivos com vídeo suspenso e incremento >=20000 ms no contador, acompanhado
de áudio/ponte. Depois da captura passiva: uma consulta NVIDIA delimitada, mesmo
CUDA numérico por hash e regresso ao suspend; ciclo s2idle/retoma e novo CUDA,
sem Xid novo, falha gráfica ou paragem. Se o débito cair >5% repetir controlo/
candidato em condições comparáveis. Validar offload real antes de transferir
qualquer conclusão ao TESY; sem ganho de inferência ou watts presumidos.

Gate falhado ou regressão: não adotar. O próximo boot normal usa a entrada
stock, sem o argumento, e não inicia o loader; os ficheiros oficiais permanecem
intactos. Se o canário não arrancar, selecionar a entrada stock no GRUB. Após
recuperar e preservar raw, desabilitar só as unidades próprias, conferir hashes
e remover só BLS/LIB/units próprios. Preservar backups, raw/claimed e a instalação
CPUFreq anterior. Nunca usar remove-kernel, unload/reset/rebind ou truncar tracing.
Só cancelar next_entry se ainda for o ID próprio. Este canário não é política
permanente de atualizações; uma adoção requer qualificação e manutenção próprias.

## Preparação aplicada em 01-12-2026

Árvore privada e unidades instaladas, sem carregamento no boot stock. Assinatura
akmods com identidade igual ao stock; payload comprimido SHA-256
`55e285193955b980df7a7797259b72ef21087b62bd77afd16acf589c0f3fb357`.
Módulo assinado antes de comprimir:
`294a416043d4c7a162684a5fb42cf50c37b926784b643e05c130ffa8a478488c`.
Entrada própria `sysworkspace-nvidia-initfs-20261201`, SHA-256
`c29cdb104283dbe826164751a81ee7006e45c7475a60e0da82f310b61e712fea`.
Stock/default/imagens preservados por hashes. As três unidades foram iniciadas
no stock para conferir a condição: todas skipped/inactive, marcadores intactos,
sem executar o loader. Depois foi selecionado apenas next_entry próprio.

Controlo CUDA contemporâneo no stock recuperado: 8752 produtos / 18,041536 s,
**8,334003 TFLOP/s**, mesma sentinela/binário e janelas. Pico GPU cerca de 70,51 °C,
~75 W em carga e Gen4 ×8. Saída e supervisor terminaram com código zero. Taint
stock pré-experiência 12288 (O/E); a assinatura/política do kernel não foi mudada.
Nesta etapa o canário ainda não fora executado; o resultado está abaixo.
Recibos root e cópias em local/rtd3-20261201;
não publicar raw, índices, BLS com UUIDs ou material de chaves.

## Primeira tentativa e correção do carregador

Boot 7217d610: **INVALID_CANDIDATE_NOT_LOADED**. O loader falhou a +8,043 s
porque tentou conferir BLS em /boot antes de a partição ext4 estar montada. O
stock e1b9 carregou e o desktop arrancou. Pedidos posteriores encontraram o
recibo O_EXCL e não o sobrescreveram. Não se trata de um negativo da correção
NVIDIA. Raw/primeiro erro preservados, captura própria interrompida e inibidor
próprio libertado; os dados não entram na comparação candidata.

Versão 2 do loader: hashes de /boot exclusivamente no preflight antes do reboot;
no boot confere o Build ID real do kernel e todos os inputs do filesystem root.
Rejeita expressamente uma dependência /boot nessa lista e nunca salta um input
ausente. Consome o marker antes das restantes verificações para garantir uma
tentativa por boot; RemainAfterExit conserva o sucesso e falhas são registadas
com exit 2. Duas fixtures de regressão acrescentadas, 14 específicas passaram.
Módulo/payload/BLS mantidos por hash, sem novo build ou recompilação.

## Segunda tentativa e prova curta de empacotamento/API

Boot 1460f2e7: o loader v2 passou as verificações e tentou inserir o candidato,
mas o kernel recusou a descompressão (`status 6`). A embalagem inicial usara os
defaults CRC64; o stock e scripts/Makefile.modinst do kernel exigem CRC32 e
LZMA2 dict=1MiB. Stock e1b9 voltou a carregar. Esta tentativa é
**INVALID_PACKAGING_BEFORE_DRIVER_INIT**, sem resultado sobre a correção NVIDIA.

Antes de repetir, probe-initfs.c foi compilado e assinado como diagnóstico
delimitado. Não regista driver e termina init com EAGAIN após juntar a thread,
sem módulo/thread residuais. O mesmo binário em CRC64 foi recusado com EINVAL;
CRC32 executou init e devolveu o EAGAIN deliberado. Kernel a +462,034017 s:
`plain=-2 scoped=0 sysfs=1`. Logo, a abertura na thread falha em nullfs e a API
scoped abre o config real neste kernel/SKU. Taint antes/depois 12288, inalterado.

Comando de embalagem do módulo **já assinado**, sem novo build/assinatura:

```sh
xz -T2 --check=crc32 --lzma2=dict=1MiB -c nvidia.ko > nvidia.ko.xz
```

Roundtrip descomprimido obrigatório igual ao SHA do módulo assinado. A embalagem
CRC64 rejeitada é preservada fora da árvore de módulos privada, em evidence/.
Novo marker/recibo v3 reserva outro boot, mantendo código/BLS e os critérios.
O canário NVIDIA continua NOT_RUN até confirmar o GNU Build ID carregado.

## Qualificação física concluída

Boot bb74b99f: loader v2 carregou efetivamente b0580187, modo 3. A embalagem
CRC32 válida tem SHA-256
`3a10fe32f869d8a07cda0a6db295ec4b6d05a547e7496ee07d74abbb5f8f792a`;
o seu roundtrip corresponde ao módulo assinado 294a4160 acima. O payload CRC64
55e28519 pertence à tentativa inválida, não à versão qualificada.

Captura passiva: **600,310 s**, 595 samples, 567 suspensos consecutivos, contador
vídeo final 571724 ms, sem system suspend, interrupção ou consulta NVML durante
a janela. Vídeo, áudio e ponte alcançaram D3cold; asusd e nvidia-powerd ativos.
Raw SHA-256 `70ba90523e3ad87e74c5c606fe4ac410497acfaa89278e21bc0fc3db48a7fd54`.
No controlo stock/modo 2, os 577 samples estiveram ativos e o contador ficou zero.
É uma melhoria medida na residência em repouso, sem estimativa de watts/Wh.

| Ensaio do mesmo CUDA | TFLOP/s |
| --- | ---: |
| Stock contemporâneo | 8,334003 |
| Candidato antes de s2idle | 8,427055 |
| Candidato depois de s2idle | 8,350150 |

Três janelas de seis segundos, warmup excluído, mesmo binário/argumentos e
sentinela; os dois candidatos terminaram com código zero. A diferença curta
não estabelece ganho de desempenho. Sem regressão >5% definida no preflight.
Temperatura máxima nas janelas antes da suspensão: stock 70,51 °C, candidato
66,67 °C; condições iniciais distintas impedem atribuir a diferença à correção.

Uma primeira leitura NVML após D3cold demorou 1,909 s e reportou **590,01 W**.
É uma amostra transitória implausível, preservada e excluída de qualquer conta
energética. Nas janelas medidas antes da suspensão: stock 68,59–75,83 W,
candidato 70,12–75,30 W. Não se interpreta SW Power Cap como defeito.

`vram-resume.cu` conservou 6 GiB com padrão determinístico, atravessou **21,223 s**
reais de s2idle e verificou 1610612736 palavras com **zero divergências**. O
controlador usou RTC apenas após confirmar alarme vazio, libertou o inibidor
próprio, chamou `systemctl suspend` e sinalizou só o seu PID/starttime após
retoma. Três tentativas anteriores do controlador não suspenderam a máquina:
path AC incorreto, inibidor já terminado, e verbo loginctl inexistente. Retidas
como preflights inválidos; não contam como ciclos de suspensão ou falhas do driver.
O código zero do fixture sozinho não prova que houve suspensão; exige também
o delta BOOTTIME−MONOTONIC e o retorno do controlador.

Offload GL NVIDIA passou antes/depois, sem novos Xid nos eventos do kernel
revistos. Após terminar o contexto gráfico, nova janela de 25 samples confirmou
vídeo/áudio/ponte suspensos e incrementos >24000 ms. A primeira janela de 35 s
incluía a cauda ativa do contexto e não cumpria 20 samples finais suspensos;
conservada sem lhe atribuir o gate da confirmação seguinte. Jogos, monitores
externos, hibernação e inferência R0 não foram qualificados por estes testes.

O observador CPUFreq acompanhou o despertar/CUDA durante 180,213 s: 78 escritas,
39 aplicações, zero overruns/unparsed/dropped/truncação e cleaned=true. Exemplo:
nvidia-powerd escreveu 5023000 kHz a +746,185310 s; aceitação deixou ainda
policy.max=5157000, e o worker aplicou 5023000 a +746,185646 s. Máximo pedido,
máximo efetivo e frequência executada continuam grandezas distintas. Não há
atribuição retroativa do episódio histórico de 2 GHz.

## Adoção restrita e atualizações

`load-qualified.py` e a unidade `sysworkspace-nvidia-initfs-qualified.service`
aplicam a correção apenas ao kernel/build e módulos/índices/options qualificados.
São instalados por `adopt-initfs.py --evidence /caminho/privado/qualification.json`
com autenticação nativa e paths absolutos. O instalador exige o recibo físico,
identidades/hashes e gates, recusa outputs existentes e guarda recibo root.
As unidades experimentais deixam de estar habilitadas; não há captura de dez
minutos nem inibidor no arranque diário.

O boot normal continua a usar a entrada oficial e o default existente. Não se
edita o módulo stock, índices, initramfs, política DNF/akmods ou ficheiros de
configuração NVIDIA. Se mudar o kernel, Build ID, módulo stock, dependências ou
opções, o loader **não carrega o candidato** e deixa o autoload oficial seguir;
o recibo por boot explica porquê. Não se congela uma atualização para conservar
o RTD3. Só requalificar um novo par depois de rever se upstream já resolveu.

Recuperação temporária: selecionar `Sysworkspace NVIDIA official recovery` no
GRUB, ou acrescentar `sysworkspace.nvidia_initfs_disable=1` à entrada normal.
A entrada própria de recuperação tem as mesmas imagens stock e só muda título/
argumento. Para retirar a adoção, desabilitar apenas a unidade qualified com
autenticação nativa e reiniciar normalmente; não descarregar um driver ativo.
Preservar manifesto, recibos e payload até confirmar o stock real. Depois remover
somente unidade/script/entrada próprios com hashes iguais ao recibo, restaurar
apenas o que esse recibo documenta e fazer daemon-reload. Manter raw e backups
do observador. A limpeza de recursos de captura não elimina as provas.

O recibo de instalação não prova arranque normal ou recuperação. Esses dois
resultados físicos são registados separadamente após execução.

Ambos concluídos: recuperação 11b224e0 carregou o stock e1b9fe1d, skipped da
unidade por disable, CUDA retorno explícito 0, GL NVIDIA e ausência de Xid.
Normal 27532872, sem argumentos Sysworkspace: loaded_qualified/b0580187/modo 3,
25 samples suspensos e +24011 ms nos três contadores; CUDA/GL retornos 0,
smoke 8,332565 TFLOP/s. Default oficial preservado. Recibos root de recuperação,
loader normal e verificação final separados do recibo de instalação.

## Comandos de reprodução e recuperação

O diagnóstico adicional `compare-wake.py`, executado com pkexec e caminho
absoluto, fez A/B/A pela interface nativa d3cold_allowed da função vídeo: 1,9007 s
D3cold / 0,7298 s D3hot / 1,9099 s D3cold até retorno da consulta UUID NVML.
Restaurou 1 e D3cold; raw privado JSONL com estados e retornos. O consumo D3hot
não foi medido e o candidato foi rejeitado como default. A duração inclui CLI e
driver, sem atribuição a uma função específica nem ganho em aplicações.

Usar caminhos absolutos nos pedidos pkexec; este muda o cwd para /root. Antes
de qualquer nova execução, rever gates, AC/perfil/cargas e guardar a identidade
do binário. O build não instala. Uma recompilação CUDA requer novo hash antes
de uma campanha, sem substituir a identidade das medições já feitas.

```sh
python3 scripts/benchmarks/rtd3-boot/build-initfs.py
# Fixture de preservação, num output local próprio revisto:
nvcc -ccbin /usr/bin/g++-15 -arch=sm_89 -O2 \
  scripts/benchmarks/rtd3-boot/vram-resume.cu -o local/vram-resume
sha256sum local/vram-resume
# Mesmo benchmark congelado; guardar stdout/telemetria e retorno separados:
python3 scripts/benchmarks/run-cuda-baseline.py --power-limit -- \
  local/px13-20261201/sgemm-wait --blocking-sync
# Adoção depois da qualificação, com paths absolutos revistos:
pkexec /usr/bin/python3 -I -B /caminho/sysworkspace/scripts/benchmarks/rtd3-boot/adopt-initfs.py \
  --evidence /caminho/privado/qualification.json
systemctl status sysworkspace-nvidia-initfs-qualified.service
# Desativação persistente seletiva, depois de conservar os recibos:
pkexec /usr/bin/systemctl disable sysworkspace-nvidia-initfs-qualified.service
# O módulo ativo só muda no reinício normal; não usar unload/reset.
```

Para recuperação só de um boot, escolher a entrada própria stock no GRUB. Não
desabilitar a unidade como parte da utilização diária qualificada. O manifesto
root contém hashes e o preview de modprobe exatos; recibos privados conservam
os comandos de preparação/seleção e raw. Não copiar chaves ou BLS com UUIDs para
o Git. A limpeza de recursos experimentais confere hashes contra esses recibos,
conserva os ficheiros usados pelo loader diário e não remove provas/backups.
