> **Correção do proprietário, 30-11-2026:** a observação histórica dos 2 GHz ocorreu em poupança de energia e com bateria quase esgotada. Os registos desta auditoria descrevem AC/performance; a discrepância temporal permanece sem reconciliação causal. Não usar os 2 GHz como prova de bloqueio artificial, nem atribuí-los às campanhas TESY. Ver [seguimento medido de 01-12](../2026-12-01-px13.md).

# 05 · Engenharia reversa com REA

O servidor MCP respondeu a chamadas de `inspect_gpu_code_objects` sobre três ficheiros locais. A inspeção foi estática. O executável de teste foi também executado e observado por CUDA e Nsight Systems. Ver [04 · GPU](04-gpu-performance.md).

## Instalação e integridade

O cliente local `codex-cli 0.171.0` tem um registo `mcp_servers.rea` por stdio que executa Node 24.22.3 com o launcher npm e o argumento `mcp`. O pacote instalado é `rea-agents@6.10.1`. O campo `engines.node` admite `^22.23.4 || ^24.22.1 || >=26.12.1`. A skill `reverse-engineer-anything` apresenta versão de instruções 63. O comando do registo, executado com `doctor --client codex --skill --json`, saiu com código 0. As verificações de runtime, registo Codex e identidade da skill passaram. O diagnóstico global assinala providers adicionais ausentes. O provider GPU usado nesta investigação funciona sem os instalar. [Instalação oficial](https://rea.tools/get-started/) · [Código de origem](https://github.com/morluto/rea)

O package-lock do diretório npx identificou o tarball em registry.npmjs.org. Uma consulta HTTPS aos metadados da mesma versão devolveu o mesmo SRI SHA-512 que o lock e o arquivo local em `~/.npm/_cacache/content-v2/sha512`. Compararam-se os bytes de **10 490 ficheiros regulares** declarados nesse tar com os instalados no diretório do pacote. Houve **zero diferenças**. Esta verificação cobre o conteúdo declarado pelo fornecedor. Ficheiros acrescentados, dependências externas, metadados de permissões e assinatura de autor ficam fora dessa comparação. [Metadados da versão](https://registry.npmjs.org/rea-agents/6.10.1)

```text
sha512-3AWrfFEXppvC98FWhZR2Tzulnqs5xJQrSKmAub6+QME/I58Pr3h8pHqqwM30z2DvlnIx/8Hsu8woMngfi4SNyg==
```

Para reproduzir, ler apenas os campos `command` e `args` de `mcp_servers.rea` com um parser TOML. Usar esse Node e o primeiro argumento como CLI. No package-lock do diretório npx verificar `packages["node_modules/rea-agents"].integrity`. Descodificar a parte base64 para hexadecimal. Os dois primeiros pares identificam os dois subdiretórios do cache content-v2/sha512 e o resto identifica o ficheiro. Verificar o SHA-512 desse ficheiro e comparar cada membro regular do tar em memória com o caminho relativo instalado. Nenhum setup ou reinício foi necessário.

**REA-01 · Disponibilidade entre sessões, risco baixo de manutenção.** O campo `command` aponta para um link de fnm em `/run/user/<uid>/fnm_multishells` e o launcher está no cache npx. Nesta sessão ambos existem. Um novo login/boot ou limpeza do cache pode invalidar o registo. **POSSÍVEL** para uma falha futura, confiança alta nos caminhos, impacto num reinício por verificar. Próxima verificação sem escrita após novo login: existência de ambos os destinos, doctor e chamada real. Uma eventual correção persistente (classe B) deve salvaguardar o registo e usar um runtime estável e uma instalação versionada com aprovação. Repor o fragmento guardado permite rollback.

## REA-02 · Existe código utilizável na GPU instalada?

**Artefacto.** `/usr/local/cuda/targets/x86_64-linux/lib/libcublas.so.13.6.0.2`, RPM `libcublas-13-3-13.6.0.2-1.x86_64`. SHA-256 `01dd70979e68625846e9a5edcba531d3798498b866aa1c925cc25d60f63fe680`. Comando MCP com `analysis=inventory` e `view.collection=targets`. Vista `ev_71359bbb0f9c5f87b4454afe1c95a6fee9bfeafefae815967ac77e7193b8f3ec`.

**Evidência.** O REA examinou 35 secções. Os alvos reconhecidos incluem 191 CUBIN sm_80 e 114 sm_86. Ambos são binariamente compatíveis com compute capability 8.9. Os restantes são sm_75, sm_90, sm_100 e sm_120. A consulta mostrou 189 PTX no último grupo. Nesta biblioteca, a falta de uma etiqueta explícita sm_89 seria um critério incorreto de incompatibilidade. No caminho real, SGEMM da cuBLAS terminou com resultado sentinela correto e o Nsight Systems viu 192 instâncias de `ampere_sgemm_64x64_nn`. [Compatibilidade binária de Ada](https://docs.nvidia.com/cuda/ada-compatibility-guide/index.html)

**Decisão.** **CONFIRMADO** funcionamento da operação FP32 medida, sem indicação para reinstalar a stack. O nome de kernel no traço identifica o trabalho executado. A correspondência com um objeto específico deste ELF e a cobertura de outras rotinas cuBLAS/Lt ficam em aberto. A reprodução usa o caminho real do RPM e o primeiro comando MCP acima.

## REA-03 · Recursos e ABI do kernel medido

**Artefacto.** ELF `baseline` construído de `scripts/benchmarks/cuda-baseline.cu` com o comando do relatório 04. SHA-256 do executável examinado `b77fb9b55d1dba63ed684bd0a8dc49db8cae7fc53a673cb8b8702bf95cc45836`. Chamada MCP `analysis=kernels`, `view.collection=kernels`, campos nome, representação, parâmetros, registos e memória partilhada. Vista `ev_fb6535ba0c6fdb1baa09ce55033e4f0169271174d8ef7062a322a59cdf0bc112`.

**Hipótese.** Consumo elevado de registos ou de memória partilhada poderia limitar este kernel mesmo com uma grelha grande. O inventário encontrou dois CUBIN e um PTX para sm_89, PTX ISA 9.3 confirmado por cuobjdump. O CUBIN expõe `scale_values` com 10 registos físicos, três argumentos, 20 bytes de parâmetros e zero bytes de shared estática. O PTX confirma três argumentos e 20 bytes. O kernel vazio expõe quatro registos físicos e zero shared. O PTX confirma zero argumentos no kernel vazio. A descoberta percorreu 44 secções e a ferramenta classificou a descodificação de payloads como parcial.

**Decisão.** **PROVÁVEL** limitação por tráfego para o vetor de 64 MiB, à luz dos bytes lógicos movidos por operação e da taxa medida. A grelha tem 65 536 blocos de 256 threads. O resultado estático por si só não mede ocupação, divergência ou latência. O cuobjdump do Toolkit confirma REG:10 e REG:4. O Nsight Systems reportou 16 registos/thread no lançamento de ambos. A diferença de contabilidade ou alocação não foi determinada. O traço fornece duração, os contadores SM/DRAM deram `ERR_NVGPUCTRPERM`. Verificar a hipótese com esses contadores apenas numa sessão aprovada para profiling. Nenhuma desassemblagem SASS foi necessária.

## REA-04 · Biblioteca de processamento JPEG

**Artefacto.** `/usr/local/cuda/targets/x86_64-linux/lib/libnvjpeg.so.13.2.1.68`, RPM `libnvjpeg-13-3-13.2.1.68-1.x86_64`, SHA-256 `40f36d76a38f1811ad60435dfbea926f398515c98c38bf1a595c5ef9a0e0576e`. Mesma chamada de inventário que REA-02. Vista `ev_8ee292c783158818c352c181316c8aefe52757aa6dc10aefcb9dbd5155892c1c`. O RPM e o de cuBLAS passaram por `rpm -V` sem desvios apresentados.

**Hipótese e decisão.** Uma distribuição que omitisse variantes compatíveis poderia exigir outra via de execução. O REA percorreu 33 secções e identificou 11 CUBIN especificamente para sm_89, entre dez alvos. **CONFIRMADA** presença desses objetos, compatíveis com a placa observada. A utilização de nvJPEG por uma aplicação específica e o débito de descodificação JPEG continuam por medir. O resultado também é independente da aceleração VA-API do desktop.

## REA-05 · O gestor de energia NVIDIA pode interagir com os limites da CPU?

A investigação de CPU encontrou a política cpufreq limitada a 2 GHz. No ELF local `/usr/bin/nvidia-powerd`, SHA-256 `f9110152eb0b8bd80e4a736e552c463545690c0fe5b3b051ebefd609f940ab20`, o REA `inspect_elf_dependencies` (provider rea-elf-dependencies v1, evidência `ev_6bd33f6a6377b2add3c771ecd2d3265ed4965add9cf59e754630c8831ec2f1a9`) encontrou imports de abertura e escrita. GNU strings 2.46.1 localizou referências a `scaling_max_freq` e `nominal_freq`. O daemon estava ativo. Isto identifica um candidato para uma medição do escritor e do momento de alteração. A autoria da escrita em sysfs permanece **POSSÍVEL**. O resultado, o contexto do firmware e os passos experimentais estão em [03 · CPU e memória](03-cpu-memory-analysis.md).

## Tesy

O caminho de projeto encontrado é um symlink para o SSD externo ausente. A abertura do destino devolveu ENOENT. Não havia binário nesse caminho para identificar ou correlacionar. As medições de cuBLAS e da aplicação de teste são independentes do Tesy. Para uma investigação específica futura, identificar por hash o backend que o processo real carregar e confrontar as variantes, a dimensão dos lotes e a residência dos tensores com um traço dessa execução.

## REA-06 · Simbolização da falha de Coucou

O crash mais recente (21/11 às 00:19) referia o ELF x86-64 de QA da release 0.5.1-mochi.58. A questão era saber se o próprio artefacto indicava como resolver os endereços seguintes a libc abort. O REA MCP 6.10.1, ferramenta inspect_elf_debug_link e provider rea-elf-debug-link v1, encontrou 60 850 640 bytes, SHA-256 `0f549314b9ba2c5dec01a2c473b30b9ed864a87243f627b53c2319c9c178288a` e GNU build-id `f1033c7b51e95adf69457d8f957a5c40b1ee89bd`. A vista devolveu ausência de debuglink, debugaltlink e MiniDebugInfo. Evidence `ev_fbc0e4a6cb0ca187fb5e2a893b62dd67f28b93c6350c33d1d8b825cd42c79d0a`.

A consulta local do caminho convencional do debuginfo por build-id devolveu ENOENT. O journal forneceu o primeiro offset de aplicação 0x211018a, sem símbolo. A averiguação liga a ocorrência a um executável de qualificação específico. O próximo passo é obter no ambiente de build o ficheiro de símbolos com esse build-id e verificar a correspondência antes de simbolizar a pilha. A causa do abort e a intenção do teste continuam em aberto. Nenhum core ou conteúdo de memória foi exportado.
