# Fecho da auditoria geral do ASUS ProArt PX13

21 de novembro de 2026 · Fedora 44 · kernel 7.3.4-200.fc44.x86_64

A auditoria geral fica encerrada na branch `integration/px13-20261121`. Compilar os 12 programas demorou menos 0,517 s de mediana. O Coucou .63 consumiu menos 73,7% de CPU com o Hub visível no ensaio com a Radeon. O cálculo CUDA passou duas vezes no Podman rootless com seleção explícita do domínio SELinux. As condições e os controlos estão na tabela.

| Componente e causa | Antes | Depois e dispersão | Impacto, regressão e decisão |
|---|---|---|---|
| CPU, teto efetivo num núcleo Zen 5 | Em AC/performance, CPU 0 a 2 GHz. Doze programas libxml2 compilados em 0,936 s [0,922–0,944], três passagens. | Mesma entrada, kernel, RPMs, afinidade e perfil. Teto observado de 5,157 GHz. Mediana 0,419 s [0,415–0,419], três passagens após aquecimento. Tctl até 68,625 °C. | Menos 55,3% de tempo nesta tarefa. Os 12 ELF tiveram o mesmo hash agregado e a consulta XPath devolveu dois nós. **Manter os perfis atuais.** O autor do antigo limite em AC continua por identificar. A comparação entre boots não isola todas as variáveis. |
| Coucou, animação do cabeçalho com o Hub visível | Versão .62, aplicação e filhos a 0,277 CPU-s/s [0,264–0,424]. | Versão .63 a 0,073 [0,070–0,076], três janelas por versão. Par adicional invertido, 0,2984 contra 0,0714. | Menos 73,7% de CPU na série principal e 76,1% no par de controlo. Hub funcional e atividade da Radeon confirmados nas oito janelas. **Manter .63.** Restauro do seletor anterior e validação das sessões descritos no seguimento. [Teste e rollback](coucou-radeon.md) |
| Proton no login e na retoma | Houve login que exigiu abertura manual. O helper anterior podia aguardar o prazo de 120 s por sincronização NTP. | No login verificado, 5,237 s entre o início do launcher e a ativação do túnel. Na retoma capturada, DNS aos +20,265 s e primeiro TCP aos +20,287 s. | **Manter o launcher e a sonda de 180 s.** Um login e uma retoma completos. Quinze sondas de aplicação bem-sucedidas após o regresso do DNS. O rollback repõe o launcher pelo backup da transação. [Sequência e recibos](verificacao-pos-reinicio.md) |
| RTX em repouso, decisão do driver durante a inicialização | O driver já indicava RTD3 desativado por omissão aos +9,625 s do arranque de referência, antes de nvidia-powerd e dos dois compositores. | No presente boot, a função de vídeo continuou ativa durante 300,51 s de observação em AC. Na VM, a captura ficou pronta aos +0,131467 s, antes da carga do módulo aos +0,683687 s. | **Manter RTD3.** A causa interna no hardware exige um recibo do boot físico. Para atribuir watts, é preciso repetir a mesma tarefa em bateria com suspensão real confirmada. [Ativação de uma só utilização e remoção](../../../scripts/benchmarks/boot-power-observer/rtx/README.md) |
| CUDA no Podman rootless, recusa SELinux sobre `nvidiactl` | Host com 1 024/1 024 corretos. No contentor normal, o mesmo CDI devolveu erro 100 em `cuInit`. | Duas execuções físicas deram 1 024/1 024 no domínio dedicado. A primeira removeu o módulo. A segunda conservou-o com autorização do proprietário. | **Adotado para seleção explícita por contentor.** Domínio normal recusado, dispositivo ausente quando omitido, MCS e Enforcing verificados. O teste mede correção funcional. [Resultados, utilização e rollback](cuda-containers.md) · [Issue #48](https://github.com/PedroMglo/sysworkspace/issues/48#issuecomment-7068611603) |

No ensaio de arranque anterior, PID 1 recebeu o marcador de prontidão do observador de sessão aos +9,675078 s. O processo de nvidia-powerd iniciou 1,669 ms depois. O coletor contou 80 eventos estáticos de limite de CPU. A versão então instalada perdeu a atribuição de pedidos dinâmicos. A nova captura precoce em VM cobre a RTX. A observação conjunta no portátil exige também a revisão do coletor CPU validada na sessão. [Ordem e limitações do arranque observado](arranque-observado.md)

### Política de energia e reprodução

A mudança manual de poupança para equilibrado em bateria repôs o boost local nas 24 políticas. No perfil de poupança desse boot, as 24 mostraram 2 GHz com boost local desligado. A assinatura histórica sob corrente era diferente, com boost local ligado. Atribuir essa segunda ocorrência exige observar o pedido de máximo e a alteração efetiva da política enquanto se reproduz. O trabalho de compilação atual mede o efeito no tempo de conclusão entre as duas condições documentadas. A frequência indicada na tabela é o máximo exposto pela política.

As seis preferências revistas do asusd e da sessão corresponderam à escolha do proprietário. Em bateria a 23% foi observado o perfil equilibrado. Em AC a 22% foi observado o perfil performance. A política configurada admite poupança em bateria a 20% ou menos. A passagem física por esse limiar continua por observar. Para consultar as preferências e os máximos na instalação atual:

```sh
SYSWORKSPACE_REPO="$HOME/sysworkspace-px13-integrado-20261121" sysworkspace power-status
```

A branch local `integration/px13-20261121` reúne as fontes do Coucou, da Proton, do REA e dos perfis. O checkout global e o índice da auditoria anterior foram preservados. O comando acima seleciona a integração apenas nessa execução. Os planos de instalação dos dois launchers devolveram zero alterações. Passaram 105 testes selecionados de perfis, Coucou, Proton, DMS e energia NVIDIA. Na suíte de disposição global das fontes, três verificações passaram e duas continuam pendentes por uma divergência preexistente fora do âmbito. O REA identificou anteriormente pelo MCP o Build ID do executável instalado, confirmado com readelf. [Verificação no login](verificacao-pos-reinicio.md)

O recibo temporário `trial-nhrxf237` confirmou a remoção. A repetição `trial-vyldqr3s` confirmou a adoção a prioridade 400. Foi verificada a correspondência de ambos os hashes com `run.json`. A leitura direta da política ativa confirmou o domínio `px13_cuda.process` sujeito a MCS e os booleanos habituais. Para testar o estado já instalado, em AC, executar como utilizador na raiz da worktree integrada. [Procedimento e rollback](../../../scripts/benchmarks/cuda-container-check/TRANSACTION.md)

```sh
python3 -IB scripts/benchmarks/cuda-container-check/run.py --opt-in
```

O preflight físico inicial confirmou BLS ativo e encontrou dois argumentos initrd. A versão revista conserva ambos e verifica se a variável adicional está vazia, juntamente com o hash da imagem base. O GRUB Fedora 2.12 carregou a imagem base e o suplemento de 1 720 bytes na ordem prevista em KVM. A comprovação final da entrada física aguarda leitura autenticada. A captura conjunta está preparada nos procedimentos e exige decisão própria antes de escrever em `/boot`, rearmar a unidade ou reiniciar. [Parte CPU e rollback](../../../scripts/benchmarks/boot-power-observer/rtx/cpu.md)

A medição de descarga anterior registou 24,48 e 29,47 W em janelas pessoais com carga e tempo desde login diferentes. A discriminação do efeito da aplicação exige quatro janelas em ordem .62/.63/.63/.62 com o mesmo brilho, saída, perfil e estado da RTX. O instrumento passou os testes simulados para consumo conhecido, ruído, contador parado e regresso a AC.

### Cobertura física e recuperação

A NPU respondeu a consultas de firmware, topologia e relógios e regressou a suspensão. O NVMe reportou 6% de desgaste e zero erros de media. Os cinco contadores de erro do Btrfs estavam a zero. O proprietário adiou o scrub integral e confirmou a indisponibilidade de destino independente de backup. A integridade integral e a recuperação após perda do disco ficam por demonstrar. O kernel continua a indicar `Vulnerable: No microcode` para TSA. Uma decisão de firmware exige confirmar a mitigação com a ASUS para este modelo. [Inventário, riscos e testes por dispositivo](cobertura-componentes.md)

A dock e o AOC, o SSD de modelos e um segundo peer da rede estavam indisponíveis no fecho. Os resultados de apresentação pertencem ao painel interno.

### Validação de CUDA no próximo arranque normal

Os dois recibos físicos são do arranque `6d9f2ae9`, iniciado às 18:59 UTC. O recibo de adoção foi gravado às 20:13 UTC. Ao fechar a auditoria, `AC0/online` indicava 0 e o identificador de arranque continuava igual. A persistência fica pendente até haver um resultado de outro boot.

A unidade de utilizador ficou habilitada para o primeiro arranque posterior com AC0 ligado ao iniciar a sessão. Nesse momento desarma-se e executa o verificador existente. Um novo login no mesmo boot ou em bateria conserva a verificação para a próxima oportunidade. A validação do systemd passou. Os três cenários simulados distinguiram o mesmo boot, um boot novo em bateria e um boot novo em AC.

O JSON privado fica em `local/cuda-container-check/pos-arranque-<boot>.json` nesta worktree. Confirmar código de saída 0, `passed=true`, `checked=1024 errors=0` no host e no contentor opt-in, os controlos negativos de domínio e dispositivo, Enforcing, categorias MCS e limpeza. Uma falha fica no journal da unidade e requer revisão. O ensaio usa uma imagem local descartável. [Unidade de verificação](../../../scripts/benchmarks/cuda-container-check/sysworkspace-px13-cuda-postboot.service)

Para cancelar antes da execução, usar `systemctl --root=/ --user --no-reload disable sysworkspace-px13-cuda-postboot.service`. Esta remoção atua nas duas ligações da unidade de ensaio. O rollback da política CUDA adotada é uma operação separada descrita no [procedimento da transação](../../../scripts/benchmarks/cuda-container-check/TRANSACTION.md).

### Seguimento condicionado

| Questão | Quando retomar e que evidência guardar |
|---|---|
| Teto histórico da CPU | Reabrir **só por recorrência** dos 2 GHz em AC/performance com boost local ligado. Nesse instante guardar perfil, máximos das políticas, instante monotónico e, se capturável, o pedido sysfs/QoS e a mudança efetiva. O caso em poupança com boost desligado tem outra assinatura. Manter CPUFreq e os perfis. |
| Restauro independente | Quando houver um destino de backup independente do NVMe, copiar uma amostra com hashes conhecidos e restaurá-la desse destino para uma pasta descartável. Confirmar a correspondência de todos os hashes. A recuperação após perda do disco continua por demonstrar. |
| Scrub Btrfs | Adiado pelo proprietário para uma janela própria em AC. Guardar o estado final, bytes verificados, duração e erros não corrigíveis. Os cinco contadores previamente a zero descrevem apenas o histórico disponível. |
| Autonomia da RTX | Os 24,48 e 29,47 W são descargas do portátil inteiro em condições diferentes. Falta comparar em bateria a RTX ativa e efetivamente suspensa, com a mesma tarefa, ecrã, brilho, perfil e carga concorrente. Confirmar os estados por runtime PM passivo e medir energia por tempo em janelas estáveis. O efeito da RTX em watts e na autonomia continua por medir. |
| TSA no HN7306WV | A BIOS 316 e a indicação do kernel `Vulnerable: No microcode` constam do inventário. A confirmação da ASUS está pendente. Guardar a resposta ou nota oficial específica do SKU que identifique a primeira BIOS com a revisão PI de mitigação aplicável. [Evidência de firmware](cobertura-componentes.md) |
| Inferência do Tesy | Quando estiver disponível o SSD de modelos, usar o mesmo modelo e quantização (identificação ou hash), revisão do backend, parâmetros de execução, prompt fixo, contexto, amostragem e limite de saída do perfil de referência. Com o cliente em streaming, medir do envio do pedido ao primeiro token de conteúdo. Para o decode, dividir os tokens seguintes pelo tempo entre o primeiro e o último token, usando as contagens do backend. Separar carga fria de modelo residente. Guardar tempos monotónicos, contagens e mediana [mín.–máx.] de pelo menos três pedidos comparáveis por condição. Até lá, tempo até ao primeiro token e tokens/s ficam sem medição. |
