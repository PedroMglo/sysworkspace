# Serviços

Unidades e drop-ins existem para sessão, hardware e rede. `list services` mostra
apenas enable/disable declarados no gestor privilegiado; `inventory` observa todas
as unidades instaladas e `audit` observa execução/timers, incluindo o utilizador.
Não se promove uma unidade observada a serviço desejado.

`system.json` é dono das ações de enable/disable. O conteúdo vem da fonte mapeada;
HOME fornece unidades do utilizador sem inferir automaticamente ativação.
`inspect routing` e `inspect cockpit` explicam as principais integrações; os
ficheiros de unidade comprovam ordenação e requisitos, sem inferência pelo nome.
Cockpit mantém o bind localhost existente e serve para diagnóstico/operações
interativas; mudanças feitas nele devem ser revistas/capturadas pelo gestor dono.

Alterar a fonte ou ação declarada, rever `plan --layer system --system-group G` e
os testes. Restarts usam watches dos destinos; não dependem da pasta de origem no
Git. [SYSTEM](../SYSTEM.md) descreve o journal, as falhas e [RECOVERY](../RECOVERY.md).
O catálogo não contém ainda toda a árvore efetiva de dependências systemd.
