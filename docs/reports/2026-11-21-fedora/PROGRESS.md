# Auditoria Fedora · 21 de novembro de 2026

**Prioridades.** Recuperabilidade da segunda cópia PostgreSQL e do backup Knowledge, mitigação TSA do Ryzen e disponibilidade dos serviços PIF. A CPU atingiu o teto de política de 2 GHz em dois tipos de núcleo. A RTX executou os testes FP32 e passou para PCIe Gen4 ×8 sob carga. A única otimização A/B aplicada foi a reutilização de memória pinned dentro do benchmark.

| Percurso de leitura | Evidência |
|---|---|
| [01 · Inventário](01-system-inventory.md) | Máquina, kernel, drivers, seleção do renderer, apresentação medida e descodificação H.264 |
| [02 · Saúde e estabilidade](02-health-and-stability.md) | Cópias, timers, loops de restart, arranque, crash e suspensão |
| [03 · CPU e memória](03-cpu-memory-analysis.md) | Clocks efetivos, TSA, perf, memória, scheduler e IRQ |
| [04 · Desempenho GPU](04-gpu-performance.md) | CUDA, Nsight, telemetria sob carga, série contínua e controlo A/B |
| [05 · Investigação REA](05-rea-investigation.md) | Runtime e integridade npm, cuBLAS, kernels, nvJPEG, nvidia-powerd e ELF de Coucou |
| [06 · Armazenamento e rede](06-storage-network.md) | NVMe/Btrfs, fio, Wi-Fi, DNS, Proton e Tailscale |
| [07 · Análise causal](07-bottleneck-analysis.md) | Hipóteses distinguidas por testes e limites de inferência |
| [08 · Otimizações](08-optimizations.md) | Prioridade, classe de risco, dependências e rollback |
| [09 · Antes/depois](09-before-after.md) | Comparações realmente executadas e condição final |
| [10 · Investigações seguintes](10-next-investigations.md) | Teste que falta e critério para fechar cada investigação |

## Execução e retoma

Worktree dedicada em `~/sysworkspace-audit-20261121`, branch `audit/fedora-20261121`, base `1462828`. O checkout principal tinha alterações preparadas e por preparar de outra sessão. A worktree está no mesmo repositório Git. Não foi pedido merge nem push.

Inventário, ensaios em série, investigação REA e relatórios concluídos. Os instrumentos estão no commit 5b005be. Os dez relatórios e este índice constituem o segundo commit. Para confirmar a assinatura, verificar se HEAD já ultrapassou 5b005be e executar git verify-commit HEAD. Se HEAD ainda for 5b005be e os 11 ficheiros constarem do índice, falta a assinatura local do commit de documentação. Manter os hooks e a confirmação física da chave. Os executáveis temporários e ficheiros de teste são dispensáveis para repetir a medição. As seis séries CSV sanitizadas de GPU estão sob `~/sysworkspace/local/audit-20261121/gpu/`, com acesso privado e exclusão Git. As secções 03, 04 e 06 indicam comandos, dimensão, temperatura, repetições e dispersão. A secção 01 descreve o teste de apresentação e vídeo.

**Decisões do operador.** Manter os limites atuais da CPU. A leitura SMART privilegiada foi autorizada apenas se UDisks fosse insuficiente. UDisks forneceu os indicadores e dispensou sudo. A alteração de firmware continua condicionada à identificação de uma solução para o SKU. O REA existente foi efetivamente chamado e não precisou de instalação. As issues PIF 16 e 17 receberam evidência sanitizada de recorrência nos termos da instrução permanente da estação.

**Validação.** `ruff check scripts/benchmarks`, compilação e execução dos instrumentos, comparações de sentinelas e `scripts/check.py` passaram. A suíte descobriu 2083 testes em 282,322 s, com 3 falhas e 28 skips. Duas asserções de test_source_layout esperavam o digest 8ae51c3a do launcher Coucou onde o Git da base já guarda 213c28c7. Um teste de commit nativo volta a executar essas asserções num clone de prova e reproduz o mesmo erro. A causa é independente dos ficheiros entregues. O desvio já pode ser confirmado sem o conjunto de mudanças desta auditoria.

```sh
git show 1462828:domains/desktop/home/.local/bin/coucou | sha256sum
git show 1462828:tests/fixtures/reviewed-home-policy-changes.json | jq '.additions[".local/bin/coucou"].sha256'
git log -3 --oneline
git status --short --branch
```

**Verificação final no host.** SELinux Enforcing, firewalld ativo, Secure Boot desativado, 24 políticas ainda a 2000000 kHz, ambas as interfaces de túnel presentes. Zero unidades de sistema e quatro unidades de utilizador em failed. A API PIF continuava em auto-restart. O SMART e a carga amostral não certificam os dados nem o período entre medições.

Para retomar após novo login, começar pelo estado Git e pelas prioridades em 10. Para uma nova baseline registar boot, AC, política, carga, drivers e temperatura antes de executar um único instrumento de cada vez. Comparar apenas condições emparelhadas e conservar os registos privados no diretório ignorado. Não repetir a bateria para resolver uma questão de backup, autorização ou disponibilidade de símbolos.

**Retoma da assinatura.** Os hooks de documentação passaram. Em três tentativas o OpenSSH terminou sem criar o segundo commit e devolveu “incorrect passphrase supplied to decrypt private key?”. O primeiro commit tem assinatura ED25519-SK verificada. A mensagem por si só não distingue o motivo. Os relatórios ficaram no índice. A retoma pode usar o terminal local interativo do operador, com os hooks e a configuração Git habituais.

```sh
cd ~/sysworkspace-audit-20261121
git status --short --branch
PRE_COMMIT_HOME="$HOME/sysworkspace/.cache/pre-commit" git commit -m 'docs: registar auditoria experimental do Fedora e prioridades de recuperação'
git verify-commit HEAD
```
