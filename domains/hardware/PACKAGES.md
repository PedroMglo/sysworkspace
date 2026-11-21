# RPMs NVIDIA, CUDA e integração de containers

A decisão em manifests/capture-policy.json preserva os cinco RPMs observados
sob DNF/RPM, com instalador histórico não atribuído por esta política. Não os
acrescenta a grupos, fixa kernels antigos ou aplica mudanças de driver/boot.
`inspect observed-package:NOME --json` expõe lifecycle, a revisão administrativa,
versões da captura e os âmbitos não verificados. A data da captura não muda.

## Finalidade, fontes e responsáveis

| Recurso | Finalidade / autoridade | Reconstrução e fronteira |
| --- | --- | --- |
| Grupo hardware-nvidia | Requisitos opt-in em packages.json, repos RPM Fusion já declarados; packages coordena DNF | Selecionar só para hardware compatível; não é um perfil universal. |
| kmod-nvidia específico de kernel | Payload de módulos registado no RPM; akmods é o mecanismo nativo de reconstrução a partir dos akmods declarados | Gerar para o kernel/driver escolhidos e compatíveis, sem reinstalar todos os nomes da captura. Isso não identifica quem construiu cada RPM histórico. |
| cuda-toolkit-13-3 | Metapacote SDK CUDA observado, gerido por DNF/RPM | Sem requisito pessoal novo. Uma necessidade futura exige escolher SDK, compilador e fonte compatíveis; não confundir SDK com driver ou dependências de um projeto. |
| nvidia-container-toolkit | Integração GPU do runtime de containers do anfitrião | Sem requisito novo ou configuração automática. Runtime/configuração e workloads continuam com os seus responsáveis. |

O [domínio de pacotes](../packages/OBSERVED.md) define as decisões e recuperação
administrativa. O [contrato do anfitrião](../containers/HOST.md#defaults-delegados-às-ferramentas-nativas)
separa o payload RPM, o input externo /etc/nvidia-container-runtime/config.toml e
os ficheiros globais Docker/containerd. A fonte opt-in
[nvidia-cdi](README.md) só controla a condição de presença de hardware; não instala
o toolkit ou prova geração CDI/GPU.

As localizações convencionais observadas dos repositórios SDK/toolkit são
/etc/yum.repos.d/cuda-fedora44.repo e
/etc/yum.repos.d/nvidia-container-toolkit.repo. Esta revisão não os copia nem
declara como novas fontes de bootstrap. A política de exclusões DNF existente em
/etc/dnf/repos.override.d/99-config_manager.repo tem fonte própria e
[verificação selecionada](../packages/POLICY.md): o repo CUDA não deve substituir
o fluxo de driver RPM Fusion revisto. Outros inputs e a precedência efetiva não
são certificados por este inventário de pacotes.

## Consultar e preparar uma alteração

```sh
sysworkspace inspect app:hardware-nvidia --json
sysworkspace inspect observed-package:cuda-toolkit-13-3 --json
sysworkspace inspect observed-package:nvidia-container-toolkit --json
sysworkspace inspect dnf-policy --json
sysworkspace plan --layer packages --grupo hardware-nvidia --json
```

O plano JSON só mostra os comandos previstos; não compila, testa o hardware,
resolve a transação ou garante disponibilidade. O comando packages plan sem
JSON detalha o bootstrap e os pré-requisitos manuais. Rever primeiro hardware,
Fedora/kernel/GCC, origem dos RPMs, política de exclusões e a operação concreta.
Conservar o gestor RPM Fusion do driver; não executar instaladores runfile em
paralelo ou adotar automaticamente uma receita destinada a outra distribuição.

Uma reconstrução do driver exige o akmod e os inputs de desenvolvimento compatíveis
com o kernel escolhido. O manual instalado de akmods 0.6.2 documenta a seleção
por kernel e por akmod e avisa, pela própria operação, que constrói **e instala**.
Não é uma consulta/dry-run. Preparar o plano e autorizar essa operação antes de
a executar. Secure Boot/inscrições/chaves de assinatura conservam o procedimento
local de [boot e segurança](../system/BOOT.md); nunca os extrair para o Git.

SDK e toolkit de containers continuam manuais: escolher uma necessidade global
real, rever o guia da versão e os artefactos, preparar a fonte/requisito e o plano
antes de instalar. As preferências internas, imagens, modelos e dependências
dos projetos não passam para sysworkspace. Comandos nvidia-ctk que escrevem
daemon.json/config.toml requerem contrato com o writer desse ficheiro e backup;
não executar configuração in-place como diagnóstico.
O guia Container Toolkit 1.20.1 também documenta perda de acesso GPU dos containers
após daemon-reload em configurações com cgroups systemd. Coordenar consumidores
e recuperação antes dessa ação; a simples publicação de ficheiros não prova a
segurança do reload para workloads ativos.

## Validar e recuperar

Validar primeiro a transação proposta e os inputs, depois o módulo do kernel
selecionado, assinatura e consumidor. Uma versão RPM instalada ou modinfo não
prova que a GPU funciona. Testes de offload, GPU em containers e suspensão
exigem hardware/workloads apropriados e âmbito autorizado; ver
[diagnóstico e recuperação](../../docs/HARDWARE.md). Não iniciar workloads de
outros projetos para completar este inventário.

Guardar antes da mudança os RPMs/inputs necessários, o plano, versões compatíveis
e uma entrada de kernel funcional, além do meio de recuperação apropriado.
Rollback DNF tem de ser planeado para o conjunto driver/kernel/integração;
disponibilidade de RPMs antigos e efeitos de scriptlets não estão garantidos.
Repor apenas um ficheiro sysworkspace não desfaz compilação, initramfs, inscrições
ou configuração gerada. Não remover o kernel funcional para simular recuperação.

A leitura de 24-10 confirmou os cabeçalhos dos cinco nomes: CUDA 13.3.1-1,
toolkit 1.20.1-1 e módulos 615.78.08-1 para três kernels. O source RPM dos três
módulos é nvidia-kmod; isso não prova o builder histórico. O
[registo anterior](../../docs/HARDWARE.md#alteração-aplicada-durante-a-preparação-de-um-teste-comparativo)
documenta uma intervenção akmods concreta, sem a generalizar a todos os módulos.
Não houve compilação, leitura de chaves, importação de confiança, sondagem GPU,
transação DNF, alteração de boot ou de consumidores nesta revisão.

Fontes primárias: [CUDA 13.3 Update 1](https://docs.nvidia.com/cuda/archive/13.3.1/cuda-installation-guide-linux/index.html),
[Container Toolkit 1.20.1](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/1.20.1/install-guide.html)
e manual akmods(1) 0.6.2 distribuído pelo RPM instalado. Os guias são referências
de procedimento, sem prova de disponibilidade futura ou compatibilidade da
combinação exata instalada. Relatório privado em
local/hardware-package-responsibility-current.json.

## CUDA em Podman rootless no PX13

Nesta estação foi adotado o módulo SELinux `px13_cuda` a prioridade 400. Cada contentor que precise da RTX seleciona explicitamente `--device nvidia.com/gpu=0` e `--security-opt label=type:px13_cuda.process`. A invocação validada usa `podman --cdi-spec-dir /run/cdi run` com a imagem do respetivo workload. A configuração normal de Podman conserva o domínio habitual. O descritor estático antigo em `/etc/cdi` ainda aponta para bibliotecas ausentes.

Com a estação em corrente, validar a política instalada através de `python3 -IB scripts/benchmarks/cuda-container-check/run.py --opt-in`. A fonte CIL e o supervisor de instalação com verificação de identidade estão no repositório. Antes de remover, confirmar nome, prioridade e checksum do módulo conforme o procedimento. [Transação e rollback](../../scripts/benchmarks/cuda-container-check/TRANSACTION.md) · [Prova física e controlos](../../docs/reports/2026-11-21-fedora/cuda-containers.md)
