# Ensaio de CUDA com remoção automática

No terminal da sessão habitual do PX13, com o carregador ligado, executar a partir da raiz da worktree integrada. O modo por omissão instala a candidata para o ensaio e remove-a no fim, mesmo que a GPU passe todos os controlos.

```sh
python3 -IB scripts/benchmarks/cuda-container-check/transaction.py
```

Quando o proprietário quiser **adotar o módulo caso todos os controlos passem**, escolher expressamente esse modo ao iniciar.

```sh
python3 -IB scripts/benchmarks/cuda-container-check/transaction.py --keep-on-success
```

O primeiro passo verifica as fontes por SHA-256, liga o CIL offline e confirma a ausência do domínio no kernel. O proprietário autentica-se no pedido local do sudo. A sessão de utilizador executa o Podman rootless e o teste de 1 024 elementos, com os controlos negativos de domínio, dispositivo e MCS. O supervisor privilegiado recebe por argumentos o código revisto com hash fixado e a candidata `12be64ce043aaa0f6924bb79472b5ed51c7d535b7f78bbeb7c2a8a516708d3ee`. Os executáveis privilegiados usam caminhos absolutos e o interpretador do sistema em modo isolado.

Antes de instalar, o supervisor cria um diretório exclusivo de root em `/run`, verifica os booleanos e todas as prioridades do catálogo de módulos e recusa colisões. Instala só `px13_cuda` na prioridade 400. Em caso de falha do filho, perda do pipe, cancelamento ou expiração do prazo de 150 s após instalação, o mesmo processo autenticado remove o módulo e verifica a ausência. O modo de adoção exige ainda a confirmação do hash do resultado funcional antes de conservar o módulo.

O supervisor repete o controlo de colisão já dentro da transação de escrita da libsemanage. No rollback, compara prioridade, formato CIL, SHA-256 da fonte que consta do catálogo e estado habilitado. A verificação e a remoção decorrem sob o mesmo bloqueio do catálogo. Se outra operação privilegiada substituiu o módulo, o recibo assinala `rollback_conflict` e preserva a entrada encontrada. Foi ensaiada uma substituição real num catálogo de teste privado com a libsemanage da distribuição. [API de módulos da libsemanage](https://github.com/SELinuxProject/selinux/blob/main/libsemanage/include/semanage/modules.h)

O caminho do recibo privado é impresso antes do primeiro ensaio. O diretório em `local/cuda-container-check/trial-*/` reúne `offline.json`, `run.json`, `run.stderr` e `transaction.json` conforme as fases alcançadas. O resultado final do supervisor fica também no journal do boot atual.

```sh
journalctl -b -t px13-cuda-transaction --no-pager -o cat
```

Os estados finais são `removed`, `kept`, `aborted_before_install`, `rollback_conflict` e `rollback_unverified`. Conferir em conjunto `verified`, `reason`, quando presente, e a saída do verificador. Um corte de energia, o encerramento forçado do próprio supervisor com SIGKILL ou uma falha no armazenamento da política podem exigir recuperação manual. Nessa situação, consultar o journal e as prioridades efetivamente instaladas. A decisão de remover posteriormente um módulo adotado, ou de recuperar um rollback incompleto, aplica-se apenas ao `px13_cuda` de prioridade 400 criado por este ensaio. Confirmar o SHA-256 indicado acima na consulta seguinte e preservar a entrada se o nome, a prioridade, o conteúdo ou o estado forem diferentes.

```sh
sudo semodule -lfull -m
sudo semodule -X 400 -r px13_cuda
python3 -IB scripts/benchmarks/cuda-container-check/verify-policy.py
```

Para repetir os testes simulados do protocolo e da recuperação, usar o seguinte comando no repositório.

```sh
pytest -q tests/test_cuda_policy_transaction.py
```
