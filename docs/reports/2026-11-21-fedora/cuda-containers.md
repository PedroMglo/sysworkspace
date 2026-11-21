# CUDA no Podman rootless do PX13

Em 21 de novembro, o mesmo kernel CUDA verificou **1 024/1 024 inteiros no host** e falhou na inicialização do driver num contentor Podman rootless. Os AVCs e o teste de abertura dos dispositivos identificaram uma recusa SELinux. Há também uma descrição CDI antiga cuja utilização isolada impede a execução do programa. Estes resultados afetam aplicações CUDA que usem este caminho de execução. O ensaio não mediu throughput, autonomia nem o funcionamento de uma aplicação de produção.

**Resultado no portátil.** O proprietário concluiu o ensaio temporário e autorizou em seguida a adoção condicionada a uma repetição integral. Nas duas execuções, tanto o host como o contentor rootless com CDI e `px13_cuda.process` devolveram **1 024/1 024 inteiros corretos**. Com o mesmo dispositivo, o domínio normal continuou a obter erro 100. No domínio dedicado sem CDI, a consulta a `/dev/nvidia0` devolveu ENOENT. As categorias MCS estavam presentes, os três booleanos conservaram os valores e a limpeza dos diretórios de teste passou.

| Execução física | Resultado da transação | SHA-256 de `run.json` |
|---|---|---|
| `trial-nhrxf237`, modo temporário | `verified=true`, `removed`. A consulta posterior à política do host confirmou a ausência do tipo. | `5e4bc960b596ee43ee2cdc504cfe0559deb32e153e7a0fda40d8bbcad0ad19c9` |
| `trial-vyldqr3s`, adoção expressa | `verified=true`, `kept`. A política carregada na estação contém o tipo com o atributo `mcs_constrained_type`. | `46379b11710893b4103c3c3bc2fdcf9a5fffd4d478db020f26acec39e6963aa2` |

Cada hash foi recalculado sobre os bytes do recibo privado em `local/cuda-container-check/` e coincide com a transação correspondente. A prioridade adotada é 400. A leitura posterior no host confirmou Enforcing e os booleanos de dispositivos gerais, X e DRI a 0, 0 e 1, respetivamente. A persistência depois de um futuro reinício ainda não foi observada. [Resultados na issue nº 48](https://github.com/PedroMglo/sysworkspace/issues/48#issuecomment-7068611603)

Fedora 44, RTX 4060 Laptop `sm_89`, driver NVIDIA 620.70.06, CUDA Toolkit 13.3.73, Podman 5.8.9, crun 1.30, NVIDIA Container Toolkit 1.20.2 e container-selinux 2.251.0. O programa usou a API Driver CUDA, que devolveu 13050. Correu em AC com SELinux Enforcing. Os booleanos `container_use_devices` e `container_use_xserver_devices` estavam desligados e `container_use_dri_devices` ligado antes e depois.

| Execução | Resultado |
| --- | --- |
| Host, entrada não uniforme de 4 KiB | Oito blocos de 128 threads incrementaram os elementos. Cópia de regresso verificada integralmente com zero diferenças. |
| Imagem descartável, sem GPU | `ldconfig --version` executou com sucesso. |
| Podman com CDI por omissão | `cuInit(0)` devolveu `CUDA_ERROR_NO_DEVICE (100)`. Domínio `container_t` com categorias MCS. |
| Podman apenas com `/run/cdi` | Mesmo erro e mesmo tipo de domínio. A descrição atual tinha os 61 caminhos de montagem presentes. |
| Podman apenas com `/etc/cdi` | crun falhou antes de iniciar o executável. Faltava `libEGL_nvidia.so.595.71.05`. Estavam ausentes 38 de 50 caminhos da descrição. |

No host, o utilizador abriu para leitura/escrita quatro dispositivos NVIDIA com modo 0666 e tipo `xserver_misc_device_t`. No contentor normal, `stat` e `open(O_RDWR)` devolveram `EACCES` em `/dev/nvidia0`, `nvidiactl`, `nvidia-uvm` e `nvidia-modeset`. No mesmo teste, o nó `/dev/dri/renderD129`, de tipo `dri_device_t`, abriu. O kernel registou a recusa `getattr` de `container_t` sobre `nvidiactl` para o próprio executável CUDA. A resolução normal e a restrita a `/run/cdi` repetiram a mesma assinatura de falha. O estado atual da descrição em `/etc/cdi` explica o erro exclusivo desse ensaio.

### Reproduzir o diagnóstico inicial

Na raiz da worktree integrada, o primeiro comando executa o controlo funcional com armazenamento, runtime, imagem e contentores de teste descartáveis. A imagem inclui o verificador, o cubin e bibliotecas da distribuição. O CDI injeta os dispositivos e o driver. O comando devolve 1 quando o cálculo no contentor normal falha, e escreve os resultados de cada condição em JSON. O segundo comando pressupõe que a candidata está ausente e serve de preflight de instalação. Com a política adotada, usar `run.py --opt-in` para voltar a verificar o funcionamento.

```sh
python3 -IB scripts/benchmarks/cuda-container-check/run.py
python3 -IB scripts/benchmarks/cuda-container-check/verify-policy.py
```

O teste usou `--pull never`, rede desativada, `--cap-drop all`, `no-new-privileges`, um dispositivo selecionado e diretórios exclusivos. A limpeza desses diretórios e os booleanos foram verificados no fim. A evidência sanitizada encontra-se na worktree de auditoria em `local/otimizacao-20261121/integracao/cdi/{validacao-final,politica-offline,avc}.json`.

**Domínio dedicado.** A política instalada não apresentava um domínio de contentor específico para NVIDIA/CUDA. O Podman aceita um tipo SELinux por contentor. A candidata `px13_cuda.cil` usa os atributos e a base do modelo `base_container.cil` instalado pela distribuição e acrescenta seis permissões sobre `xserver_misc_device_t:chr_file` apenas ao domínio `px13_cuda.process`. Este tipo de dispositivo é partilhado. A regra abrange os dispositivos desse tipo visíveis ao contentor escolhido. A necessidade individual de cada permissão e os comandos ioctl usados pelo driver requerem validação em execução.

| Verificação offline | Evidência |
| --- | --- |
| Política carregada de referência | SHA-256 `ad255b80af9b6cc561773cccc3fbb660b848dfb2dde5c4db7254d7c57f0a911f`. O domínio proposto estava ausente. |
| Fonte CIL candidata | SHA-256 `12be64ce043aaa0f6924bb79472b5ed51c7d535b7f78bbeb7c2a8a516708d3ee`. |
| `container_t` com os booleanos observados | Zero permissões TE sobre `xserver_misc_device_t:chr_file` antes e depois da ligação offline. |
| `px13_cuda.process` na cópia da política | `getattr ioctl map open read write`. Confirmados os atributos `domain`, `container_domain`, `svirt_sandbox_domain` e `mcs_constrained_type`. |

### Ensaio temporário no terminal do proprietário

A partir da worktree integrada, `python3 -IB scripts/benchmarks/cuda-container-check/transaction.py` executa os controlos e remove o módulo no fim, inclusive em caso de sucesso. O processo root verifica a identidade da fonte sob o bloqueio do catálogo antes de remover o módulo. O processo de utilizador verifica o CUDA no Podman rootless. A adoção persistente foi autorizada e verificada na segunda execução. Passaram 11 testes e 14 subcasos do supervisor, incluindo preservação de uma substituição concorrente num catálogo privado com a API instalada. [Autenticação, recibos e recuperação](../../../scripts/benchmarks/cuda-container-check/TRANSACTION.md) · [Seguimento no sysworkspace](https://github.com/PedroMglo/sysworkspace/issues/48)

### Operações individuais e remoção

Antes da instalação, executar o verificador offline, confirmar o hash acima, o sucesso do teste e `checked_domain_present_before=false`. Rever também a listagem de módulos em **todas** as prioridades. Interromper se a consulta falhar ou já existir `px13_cuda`. A instalação e a remoção abaixo requerem autorização e alteram a política carregada.

```sh
sha256sum scripts/benchmarks/cuda-container-check/px13_cuda.cil
python3 -IB scripts/benchmarks/cuda-container-check/verify-policy.py
sudo semodule -lfull
```

Para o ensaio, instalar exclusivamente a fonte revista a prioridade 400 e usar a sessão habitual, sem privilégios, para a verificação funcional.

```sh
sudo semodule -X 400 -i scripts/benchmarks/cuda-container-check/px13_cuda.cil
python3 -IB scripts/benchmarks/cuda-container-check/run.py --opt-in
```

O critério de aceitação exige **1 024/1 024 corretos** no domínio opt-in com categorias MCS, seleção explícita da GPU, Enforcing e booleanos intactos. Deverá continuar a haver recusa no domínio normal mesmo pedindo o mesmo CDI, e o contentor opt-in sem dispositivo deverá continuar sem `/dev/nvidia0`. A GPU nativa tem de passar o mesmo teste. Uma nova recusa exige diagnóstico do ponto exato e decisão antes de rever permissões. No fim de um ensaio temporário, remover apenas o módulo que se acabou de instalar e repetir os controlos.

```sh
sudo semodule -X 400 -r px13_cuda
python3 -IB scripts/benchmarks/cuda-container-check/verify-policy.py
python3 -IB scripts/benchmarks/cuda-container-check/run.py
```

**Decisão para a política.** Conservar o módulo adotado e selecionar o domínio apenas nos contentores que precisem de CUDA. Depois de atualizar o driver ou a política Fedora, repetir `run.py --opt-in` com o carregador ligado. **Decisão para o CDI estático.** Manter até identificar quem o gere e quais os consumidores que o selecionam. Uma futura remoção deve guardar o original e o seu hash, verificar que o CDI do runtime continua atualizado após arranque e atualização do driver e testar consumidores autorizados. O rollback é repor o ficheiro original com proprietário, modo e contexto. A retirada da descrição antiga, por si só, deixa a recusa SELinux observada por resolver.

O Podman documenta a rotulagem dos dispositivos montados no modo rootless e a NVIDIA descreve a geração das especificações CDI. [Podman run](https://docs.podman.io/en/latest/markdown/podman-run.1.html) · [NVIDIA CDI](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/cdi-support.html)
