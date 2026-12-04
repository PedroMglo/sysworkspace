# 09 · Comparações e verificação de regressões

## Única comparação de otimização aplicada

Foi alternada a implementação da memória host **dentro do mesmo processo CUDA**. Para cada sentido, ambas as condições copiaram oito vezes 64 MiB por lote. Os seis pares de lotes medidos alternaram a ordem após aquecimento. A versão do software, a placa, a API bloqueante e a sincronização final foram iguais. Ambas as variantes verificaram o byte sentinela após a cópia.

| Direção | Controlo pageable, GB/s | Variante pinned reutilizada, GB/s | Variação das medianas |
|---|---:|---:|---:|
| Host → GPU | 12,540 [12,362–12,777] | 13,405 [13,385–13,424] | +6,90% |
| GPU → host | 12,595 [12,472–12,856] | 13,494 [13,468–13,509] | +7,13% |

O relógio das cópias exclui as alocações e o primeiro toque. Uma única alocação pinned de 64 MiB levou 20,60 ms. Isto impede interpretar o ganho de débito como redução igual do tempo de uma cópia única ou de uma aplicação. O resultado reaparece nos dois sentidos; o valor absoluto representa esta dimensão e esta máquina. [Metodologia e reprodução](04-gpu-performance.md)

## Estado do anfitrião

| Indicador | Antes | Depois da medição |
|---|---|---|
| Frequência máxima configurada | 2 GHz nas 24 políticas | Mesmos 24 tetos. A decisão do utilizador foi conservar a política. |
| GPU | P8, Gen1 ×8 e 2 MiB NVML antes da primeira bateria | Retorno observado a P8, Gen1 e 2 MiB. O SGEMM e os kernels CUDA de teste devolveram valores sentinela corretos. |
| Armazenamento | ficheiros de teste ausentes, verificação de espaço livre | 80 MiB de dados de teste escritos em dois ensaios, removidos no encerramento das pastas temporárias. Sem alteração nas montagens. |
| Descodificação | 60 frames H.264 por software | VA-API produziu 60 frames com as mesmas somas. Comparação de correção funcional. |
| Segurança e rede | SELinux enforcing, Secure Boot desligado, conexões VPN ativas | Sem alteração de perfis, firewall, PAM ou boot. As verificações finais disponíveis estão no progresso. |
| Cópia independente / rotação PIF | MISSING / exit 1 | A recuperação exige ação dos proprietários. Nenhum restauro ou rotação ocorreu na auditoria. |

A comparação de manutenção com 17/11 usa o registo Git 3dc7697 de outra branch do sysworkspace, consultável com `git show 3dc7697:docs/reviews/2026-11-17-auditoria-defensiva-fedora.md`. Confirma recorrência de condições de falha após novo boot. Aquele registo não tem a mesma bateria experimental e não serve de baseline de desempenho. A auditoria atual fornece a primeira das duas medições necessárias para avaliar qualquer alteração futura de driver, kernel ou política.
