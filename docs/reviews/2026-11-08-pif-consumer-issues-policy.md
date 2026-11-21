# PIF — consumidores reportam issues; desenvolvimento é do proprietário

Pedido explícito08-11-2026, posterior à política4254588. Corrigir a autorização
permanente dos agentes consumidores: usam a PIF e abrem issues técnicas detalhadas
em PedroMglo/PIF; não desenvolvem/corrigem o framework nem fazem forks/PRs,
alargamento de limites, aprovação/publicação/deployment como contorno de extração.
O proprietário decide e desenvolve as features. Não alarga autoridade de dados.

Fontes: domains/automation/home/.codex/AGENTS.md e context/pif.md. Preservar todas
as outras regras e o manifesto existente. Aplicar somente .codex/AGENTS.md e
.codex/context/pif.md com manage.py plan/apply --target, backup/journal nativos.
Sem config.toml/override, credenciais ou novos serviços. Sessões já abertas devem
ler o contexto revisto. Não aplicar os aliases de outros assistentes nesta tarefa.

Issue: consultar duplicados; objetivo/impacto, versões/hashes ativos, passos e
contrato mínimos sintéticos, esperado/observado, estados/códigos/contagens,
evidência sanitizada, testes feitos/NOT_RUN e critérios de aceitação. Não publicar
OCR/documentos/prompts/outputs privados/segredos/ownerIDs/logs integrais, nem
executar testes novos em produção para produzir prova. Se GitHub indisponível,
rascunho no workspace consumidor e bloqueio claro, sem URL inventada. A tarefa
não cria issues sem um defeito/necessidade concreta nem autoriza patches automáticos.

Pipelines e processors do próprio domínio usam contratos existentes quando a
tarefa os autoriza; distinguir isso de alterar o núcleo PIF. Desenvolvimento PIF
já especificamente atribuído nesta sessão não vira permissão global para outros
agentes consumidores. A suspensão de commits/tags/push PIF permanece. Este commit
regista apenas a preferência global e mantém hooks/assinatura YubiKey ativos.
Preservar fontes e reviews PDKP concorrentes, workstation.py/network.py/rede/GPU.
Rollback pelo journal dos dois targets; não capturar .codex recursivamente.

## Clarificação posterior do proprietário

Agentes podem criar/versionar/executar pipelines e preparar processors do próprio
projeto quando a tarefa e os contratos os autorizam, usando conexões existentes
aprovadas. Usar o ciclo oficial do registry não é alterar o seu código/políticas.
Novas connections/conexões, inclusive configuração de driver existente, ou novos
conectores devem ser pedidos por issue ao proprietário, sem auto-registo/ativação/
mounts como contorno de extração. Operar a plataforma não é desenvolver o núcleo.
Só os mesmos dois targets globais são atualizados; nenhum serviço ou credencial.
