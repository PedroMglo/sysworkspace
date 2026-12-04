# Fase 3 · ASUS ProArt PX13 HN7306WV

21 de novembro de 2026 · Fedora 44 · kernel 7.3.4-200.fc44.x86_64 · BIOS 316. Sessão habitual no painel interno a 2880 × 1800 e 60 Hz, sem AOC. As provas ligadas abaixo ficam na worktree.

## 1. O teto de 2 GHz está confirmado. A autoria continua em aberto (c)

| Instante monotónico desde o arranque | Evidência |
| --- | --- |
| +2,273 s | O kernel regista AC desligado. O valor inicial de CPUFreq é desconhecido. |
| +9,679 a +14,818 s | Arrancam nvidia-powerd, asusd e power-profiles-daemon. A NVIDIA regista um pedido, presumivelmente do SBIOS, para desativar Dynamic Boost em bateria. O asusd pede Quiet e EPP Power. Nenhum destes eventos contém uma escrita de 2 GHz. |
| +67,180 a +67,487 s | O helper de sessão executa `perfil arrancar`. Aos +4358,456 s, o asusd deteta AC e pede Performance. |
| +7936,654 s | Primeiro registo recuperado com instante monotónico exato e valor do teto. Em AC, CPU 0 e CPU 4 já estavam limitadas a 2 GHz com boost ativo. A primeira ronda já descrevia este resultado por volta das 11h28 UTC. |
| +10132,835 s | Em bateria e perfil balanced, as **24 políticas** continuavam a 2 GHz com boost local ativo. O máximo anunciado era 5,158 GHz no núcleo Zen 5 observado e 3,289 GHz no Zen 5c. O nvidia-powerd estava parado. |

O kernel agrega pedidos distintos de boost e de máximo por sysfs. O gestor de perfis ajusta boost, governor, mínimo e EPP. O teto persistiu após mudar o boost. Os helpers e a unidade de sessão coincidem com Git. Os quatro executáveis verificados em disco coincidem com os RPM, incluindo o ELF NVIDIA identificado pelo REA. O inode em execução dos daemons root ficou por verificar. [Cronologia, configuração carregada e comparação com Git](../../../local/fase3-20261121/cpu/observacao.md) · [Identificação ELF pelo REA](../../../local/fase3-20261121/cpu/rea-nvidia-powerd.json)

**Medição em falta.** Captura privilegiada desde a criação das políticas 0 e 4 no próximo arranque autorizado. Associar a primeira escrita sysfs ou alteração QoS interna ao requisitante, valor, retorno e instante. Correlacionar com o máximo publicado pelo kernel, que pode ser recalculado mais tarde por outro processo.

## 2. A política NVIDIA mantém a RTX fora da suspensão em runtime

A função de vídeo e o porto PCIe upstream estavam ativos antes das consultas ao driver. A função de áudio estava suspensa e o HDMI da NVIDIA desligado. O driver 620.70.06 reportou **Disabled by default**, modo que impede RTD3. O Hyprland renderizava na Radeon 890M e mantinha seis descritores NVIDIA abertos. Em outubro, a mesma GPU e BIOS conseguiram suspender com driver 615.78.08 e kernel 7.2.11. O compositor e a pilha gráfica também mudaram entre as observações. [Clientes, política, conectores e comparação com outubro](../../../local/fase3-20261121/gpu/metodo-e-interpretacao.md)

Em **168,63 s** contínuos de descarga estável, a bateria passou de 45,856 a 44,501 Wh, **28,93 W para o portátil inteiro**. O perfil era balanced, a luminosidade 64,0% da escala do controlador e a ocupação global da CPU 22,19%. A RTX acumulou zero ms de suspensão. Para identificar a origem da política, falta lê-la antes e depois de iniciar o compositor num próximo arranque. Para atribuir watts à RTX, falta uma janela equivalente com a função de vídeo efetivamente suspensa. [Amostras e cálculo de energia](../../../local/fase3-20261121/fundo/metodo.md)

## 3. Coucou e WebKit consumiram perto de um núcleo. A penalização na compilação continua por atribuir

Os dados antigos permitem recuperar a utilização global nas três janelas, sem atribuição histórica por processo. Nas **três novas janelas**, a CPU global ocupada foi 12,40%, 12,28% e 12,05%. Em 30,88 s, o cgroup Coucou usou **29,14 CPU-s**. Por executável, WebKit somou 18,51 CPU-s, Coucou 10,44, WezTerm 6,62, Hyprland 5,80 e Codex 5,67. O consumo Coucou/WebKit repetiu-se em cada janela. O coletor usou aproximadamente 4,54 CPU-s em 61,84 s, 0,31% da capacidade total. [Threads, grupos, I/O, PSI e método](../../../local/fase3-20261121/fundo/metodo.md)

As 24 compilações de 12 programas libxml2 na CPU 0 produziram os mesmos executáveis e passaram a verificação XPath. **Mediana 0,963 s, p95 1,036 s**, em bateria. Numa série instrumentada separada de 12 pares, a espera acumulada na fila de execução dos processos GCC observados teve mediana de 52,7 ms na CPU 0 e 50,0 ms na CPU 1. Estes tempos incluem efeitos da própria instrumentação. Para atribuir uma parcela a uma aplicação, falta identificar quem estava a executar **no mesmo CPU nos intervalos em que o compilador estava pronto**, ou comparar condições controladas de atividade dessa aplicação. [Compilação de controlo](../../../local/fase3-20261121/fundo/resumo-carga-1.json) · [Ensaio emparelhado](../../../local/fase3-20261121/fundo/resumo-espera-2.json)

## 4. O observador cobre agora os 116,681 s da ativação VPN histórica

A opção `--post-seconds` passou a dar **180 s por omissão** após o despertar. O teste com relógio simulado confirmou a janela completa no limite de `--wait-minutes`, uma janela personalizada de 13 s e a saída imediata de `--snapshot`. O snapshot também passou no host. Não ocorreu uma nova retoma. No último evento histórico, duas rejeições SetLinkDNS referiam o índice associado ao kill switch Proton. O efeito na aplicação exige uma tentativa DNS/TCP no mesmo intervalo. [Observador](../../../scripts/benchmarks/resume_snapshot.py) · [Validação, provas e rollback de referência](../../../local/fase3-20261121/retoma/RESULTADO.md)

Na próxima suspensão normal, executar na worktree:

```sh
cd /home/pmglo/sysworkspace-audit-20261121
umask 077
captura=$(mktemp local/fase3-20261121/retoma/normal-XXXXXXXXXX.jsonl)
python3 scripts/benchmarks/resume_snapshot.py --wait-minutes 120 --post-seconds 180 > "$captura"
```

Quando houver um destino autorizado, acrescentar `--host NOME --port PORTA` ao comando Python para medir a primeira ligação TCP. O teste de regressão é `python3 local/fase3-20261121/retoma/test_observador.py`. O rollback local consiste em repor a cópia anterior `local/fase3-20261121/retoma/resume_snapshot.before.py` sobre o observador após verificar os hashes em `retoma/validacao.json`.
