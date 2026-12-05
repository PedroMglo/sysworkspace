# Leituras reais de experts no Micron 2400

O TESY tem uma cópia local de 63 387 346 208 B do GGUF 120B e um ficheiro preparado de 330 489 856 B no Btrfs interno, sob `/var/tmp`. A raiz habitual dos modelos e o arquivo da campanha estão no EXT4 externo. A preparação e a localização dos ficheiros de trabalho explicam como uma sessão com resultados arquivados no SanDisk pode ler intensamente o Micron.

No ensaio físico do TESY de 4 de dezembro, duas séries pediram 5 287 837 696 B por O_DIRECT. O namespace interno contou exatamente 10 327 808 setores de 512 B. A fonte reproduzível é `PedroMglo/Tesy`, commit `02430add`, documento `research/ready-experts/layer/prefix/wave/host_capacity/shared-storage-result.md` e respetivos recursos. A atribuição é àquela campanha. Numa nova janela de observação de 30 s, a classificação pelo nome do executável e pelo diretório de trabalho não encontrou um leitor TESY ativo. Contadores globais desde o boot incluem as outras aplicações.

## Limites do controlador

Micron MTFDKBK1T0QFM-1BD1AABGB, firmware V3MA101, PCI 1344:5413, kernel 7.3.6-200.fc44.x86_64, AC, Gen4 ×4. A fila anuncia 128 KiB para `max_sectors_kb` e `max_hw_sectors_kb`. O REA desmontou `nvme_set_ctrl_limits` no módulo com o mesmo Build ID da nota carregada. As instruções em 0x3f5 e 0x408 copiam o campo no offset 1240 de `nvme_ctrl` para o offset 24 de `queue_limits`. O BTF identifica ambos como `max_hw_sectors`. A mediana do replay foi 2 523 leituras de bloco para quatro pedidos da aplicação. Uma transferência grande já é dividida pela camada de bloco.

O controlador anuncia dois patamares térmicos programados, 81 e 83 °C. Na consulta antecedente, SMART indicava zero transições e zero tempo acumulado nesses patamares. A função NVMe 0x02 devolveu PS0 e WH2 (preferência por escritas sequenciais pesadas) como valores atual, guardado e predefinido. A hipótese testada foi que mudar WH2 para WH0 em PS0 melhoraria a leitura dos experts.

| Hint, em ordem de execução | WH2 | WH0 | WH2 | WH0 | WH2 |
|---|---:|---:|---:|---:|---:|
| Quatro grupos com buffer partilhado já preparado, mediana em ms | 67,887 | 67,454 | 67,890 | 67,984 | 68,129 |
| Amostras totais | 3 | 3 | 3 | 3 | 3 |
| Mediana isolada em ms (n) | 67,676 (2) | 67,454 (3) | 67,614 (2) | 67,916 (2) | 67,729 (2) |

O limiar prévio era ganhar 5% face aos dois controlos adjacentes em ambos os ciclos. WH0 foi rejeitado. Get Features confirmou cada mudança e reposição, WH2 guardado durante toda a série, e a tabela APST original. A temperatura composta ficou entre 32,85 e 38,85 °C nesta série. O custo energético específico do SSD continua desconhecido.

Uma tentativa anterior expirou ainda na autenticação. Noutra, o nvme-cli devolveu zero como `00000000`, formato que o primeiro supervisor recusou. Houve reposição separada de WH0 para WH2, com `save:0` e verificação dos valores atual e guardado. O supervisor passou a aceitar ambas as representações e a repor o original mesmo se a leitura do seu candidato for ilegível. Os testes cobrem essa falha. A tabela acima usa a série completa posterior à correção.

## Do NVMe até ao primeiro buffer entregue

O Sysworkspace abriu o ficheiro fechado do TESY com O_DIRECT, O_NOATIME e acesso só de leitura. Validou o recibo, a identidade do ficheiro e os hashes das 75 matrizes, incluindo padding, numa passagem de paridade por tipo de buffer. As quatro visitas medem 26 439 680, 26 439 680, 39 661 568 e 237 948 928 B. Cada passagem lê os quatro grupos na mesma ordem e verifica os marcadores. O ensaio usa um leitor integral. O TESY também tem ensaios com quatro leitores e entrega à GPU.

Com o buffer pronto e a política diária, as nove passagens deram 67,997 ms de mediana para o buffer partilhado e 67,714 ms para o privado com páginas grandes. Entre as isoladas, 67,694 ms (5) e 67,701 ms (6). O CPU do processo caiu de 9,361 para 3,354 ms. As páginas grandes ajudaram especialmente na criação do destino.

| Desde a criação do buffer até aos quatro grupos prontos | Partilhado habitual | Privado, páginas pequenas | Privado, páginas de 2 MiB |
|---|---:|---:|---:|
| Processo 1, ms, todas (6 por opção) | 113,203 | 103,952 | 76,731 |
| Processo 2, ms, todas (6 por opção) | 113,892 | 104,029 | 76,541 |
| Processo 1, ms, isoladas (n) | 113,203 (6) | 103,889 (5) | 76,731 (6) |
| Processo 2, ms, isoladas (n) | 113,892 (6) | 103,933 (4) | 76,479 (4) |
| Energia do pacote CPU, J, processos 1 / 2 | 2,260 / 2,368 | 2,039 / 2,086 | 1,398 / 1,408 |

Cada processo experimentou as seis permutações em ordem oposta ao outro. Foram lidos exatamente 330 489 856 B por tentativa. O processo confirmou em smaps a atribuição de páginas de 2 MiB. A temperatura NVMe ficou entre 33,85 e 36,85 °C. O ganho de 32–33% é do percurso que inclui alocação e primeiro toque. O contador energético abrange o pacote do processador, incluindo atividade concorrente. Estes dados não medem tempo até ao primeiro token nem tokens/s.

## Reprodução

Na worktree do Sysworkspace, com o ficheiro preparado original disponível, usar um novo diretório de saída por execução. Os dados privados estão em `local/nvme-px13-tesy-20261204/`. A prova do WH está em `r3`, o controlo do buffer pronto em `default-r1` e a primeira entrega em `first-forward` e `first-reverse`. Estas medidas precederam a adoção diária de páginas de 8 KiB para shmem.

```sh
python3 -B scripts/benchmarks/px13_expert_reads.py "$fixture" local/experts-hint-novo
python3 -B scripts/benchmarks/px13_expert_reads.py "$fixture" local/experts-stock-novo --baseline-only
python3 -B scripts/benchmarks/px13_expert_reads.py "$fixture" local/experts-direto-novo --first-delivery forward
python3 -B scripts/benchmarks/px13_expert_reads.py "$fixture" local/experts-inverso-novo --first-delivery reverse
```
