# Triagem de responsabilidades — 24-10-2026

Esta é uma etapa P1 de [DELIVERY](../DELIVERY.md), anterior à auditoria final P2.
O âmbito é a distinção entre decisão administrativa, writer declarado e evidência
de instalação/estado efetivo. Nenhum pacote, serviço ou ficheiro ativo foi alterado.

## Decisões e resultado

| Antes | Decisão sustentada | Resultado atual |
| --- | --- | --- |
| 53 pacotes com lifecycle nativo mas triagem aberta | Preservar payloads RPM, aceitar instalador histórico desconhecido, não pedir versões antigas; base Fedora compatível e recuperação manual explícita | responsibility_review nas seis regras existentes, sem novos requisitos/ficheiros desejados |
| 28 nomes de scripts próprios sem provider conhecido | Associar apenas ficheiros literais já declarados aos mesmos locais da observação; um único writer por entrada | declared_entry_ownership_review, separado de provenance_review_complete; sem afirmar origem dos bytes |
| 159 registos reportados, 155 após quatro exclusões | Separar decisões revistas de lacunas efetivas de responsabilidade | 78 registos: 13 pacotes, 40 unidades, 24 executáveis e Coucou; 77 para triagem após excluir Coucou |

Três executáveis da exclusão DMS anterior têm agora associação aos seus ficheiros
já declarados, sem reconciliação de versões, preferências ou componentes ativos.
O catálogo mantém 2467 recursos/2204 relações; não se criaram providers, relações
provided-by, novos writers ou instalações desejadas a partir destas observações.

As fontes autoritativas e procedimentos estão em
[pacotes observados](../../domains/packages/OBSERVED.md#revisão-de-responsabilidades--24-10-2026)
e [ficheiros próprios](../../domains/packages/README.md#ficheiros-próprios-e-fornecedor-observado--24-10-2026).
A consulta metadata dos 14 nomes base/installer e a comparação limitada de sete
inputs vendor estão documentadas no primeiro. Os relatórios nativos permanecem
privados em local/. A atualização dirigida dos 24 executáveis pendentes confirmou
a continuidade das entradas da conta sem provider confirmado; não foi publicada
como nova baseline nem executou esses programas ou abriu alvos externos.

## Validação e limites

A árvore preparada **790f9e8388c30721c769b414c8df0327ef34774f** passou:

- 1640 testes nativos em 147,004 s, sem skips;
- 1640 testes no contentor Fedora 44 em 102,678 s, com 30 skips explícitos;
- check.py, Ruff, Gitleaks de índice/histórico, Bandit, Actionlint, Zizmor e ShellCheck;
- benchmark de três amostras: restauro 2,3750 s; diff 0,0638 s, dentro dos limites existentes;
- 1083 destinos Markdown locais existentes; verificação limitada a paths inline, sem anchors ou links externos.

Os testes exercitam perda da decisão/evidência, classe antiga incompatível,
metadados contraditórios, outros locais não declarados, links/seeds, providers
ambíguos, aliases inconsistentes e múltiplos writers. Lifecycle isolado mantém a
triagem aberta. Remover snapshots não é interpretado como ausência do recurso.

O resumo de triagem não certifica integridade atual, configuração completa,
consumidores, origem histórica ou recuperação das transações RPM. O relatório de
coverage mantém live_observations_unverified=true. A política PAM pretendida,
as restantes revisões P1 e P2 continuam pendentes. A remoção LinuxToys continua
adiada pela decisão de preservar a atualização offline. Commits e publicação
continuam suspensos; HEAD permanece 9d9808c. Os registos de validação posteriores
a esta árvore acrescentam documentação, sem mudar o código/manifestos ensaiados.
