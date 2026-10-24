# Revisão final da coerência entre sysworkspace e Fedora

> **Critério obrigatório de qualidade no final da missão principal da PR #18**, antes de a declarar pronta. Pedido explicitado em 24-10-2026. Complementa [DELIVERY](DELIVERY.md), [POST-DELIVERY-OPTIMIZATION](POST-DELIVERY-OPTIMIZATION.md) e [DAILY-WORKFLOW](DAILY-WORKFLOW.md). **Não é um projeto de tuning de performance**, nem autorização para limpar ou modificar o PC antecipadamente.

## Finalidade e alcance

Validar e, quando possível e autorizado, corrigir a **higiene da configuração persistente gerida** para que a máquina não acumule conflitos, efeitos de arranque incorretos, fontes duplicadas, symlinks mal resolvidos e resíduos de migrações. O sucesso mede-se pela coerência das responsabilidades e pela ausência de defeitos **comprovados** nos recursos abrangidos; não por percentagens de CPU, RAM, bateria ou pontuações de benchmark.

A estrutura do checkout está organizada por domínios, mas os destinos do Linux continuam nos caminhos exigidos pelas aplicações. **Uma organização bonita no Git não prova que o sistema real esteja correto.** A avaliação cruza:

- **Estado declarado:** `manifests/files.json`, `system.json`, packages/flatpak/tooling, catálogos, perfis e fontes `domains/*`, incluindo fontes seed/fragmentos e contratos `create-only`.
- **Estado observado:** `inspect --live`, `drift`, `audit`, `coverage --live`, `owners`, `generated`, systemd, DNF, NetworkManager e verificações limitadas do sistema, com data, contexto e disponibilidade.
- **Estado efetivo:** apenas onde exista sonda adequada que realmente valide aplicação/precedência (ex.: unidade carregada, ligação de systemd, prioridade de rota, zona permanent/runtime). Uma fonte não é prova de efetividade.
- **Limites:** ficheiros pessoais, contas/segredos, dados persistentes, workloads, repositórios de projetos e políticas privadas/dinâmicas permanecem com os seus responsáveis e fora de captura/limpeza indiscriminada.

## Sequência obrigatória — apenas depois de P1

1. Confirmar que a entrega principal de [DELIVERY](DELIVERY.md) atingiu os seus critérios no âmbito suportado e que não há trabalho concorrente por conciliar. Sem antecipar esta etapa por conveniência.
2. Fazer **baseline só de leitura** na máquina real quando o ambiente e as permissões o permitirem. Usar os coletores já existentes; se alguma observação exigir autenticação, pedir autorização e limitar estritamente as leituras. Preservar ficheiros sensíveis em `local/`, fora do Git.
3. Comparar fontes versionadas, destinos e relações observadas; registar **evidência e limites** antes de propor qualquer remoção ou mudança. Reavaliar no sistema real sinais de `unknown`, `external` e `generated`.
4. Para cada defeito confirmado, definir o **único gestor**, uma correção mínima, o âmbito da escrita, preflight/plan, efeito esperado, backup/rollback/recover e teste seguro. Para mudanças de rede, autenticação, boot, drivers, hardware ou remoções, exigir aprovação específica.
5. Validar propostas com testes isolados, segundo apply/idempotência, falha, recovery e comparação de comportamento; só aplicar alterações autorizadas ao anfitrião. Nunca fazer apply global para “normalizar” a máquina.
6. Gerar um relatório **sanitizado e datado** de conclusão, distinguindo o que foi inspecionado, corrigido, preservado intencionalmente, adiado e não comprovado. Voltar a verificar drift/doctor e o funcionamento normal **após** cada alteração autorizada.

## Checklist de consistência (com provas)

| Tema | Verificação obrigatória | Prova / cuidado |
| --- | --- | --- |
| **Fontes únicas e propriedade** | Um destino gerido não tem dois writers; manifestos e perfis sem colisões; ausência de cópias divergentes que tentem impor o mesmo valor; seeds e fragmentos não se confundem com outputs da aplicação. | Cruzar manifestos, catálogo, managers, modos e hashes. Dois ficheiros com o mesmo conteúdo não são automaticamente uma duplicação. |
| **Symlinks e aliases** | Links geridos com destinos existentes/esperados, sem ciclos ou escaping; avaliar links relativos/absolutos, armazenamento externo, `.wants`, `.requires`, máscaras `/dev/null`, compatibilidade de caminhos, permissões e SELinux. | Preservar intencionais; não substituir symlinks válidos por cópias nem usar symlinks privilegiados para o checkout Git mutável. Não seguir links em árvores privadas. |
| **Arranque, sessão e ativação** | Comparar `enabled`/`disabled`/`masked`, execução efetiva, `NeedDaemonReload`, dependências, drop-ins/vendor, timers, user/system, XDG autostart e serviços gerados. Identificar processos lançados duas vezes, serviços esquecidos, ordem de arranque incorreta e caminhos de execução inválidos. | Não assumir que duas entradas implicam dois processos nem desativar serviços externos por heurística. Verificar especialmente Hyprland/UWSM/DMS, VPN, KeyPassXC e serviços de periféricos. |
| **Configurações sobrepostas** | Precedência efetiva de systemd, NetworkManager, firewalld, nftables, resolved, sysctl/modprobe/udev, DMS/Hyprland, portais, MIME e perfis de hardware; defaults vendor versus overrides locais. | Identificar qual configuração é carregada; validar diferenças semanticamente, não apenas nomes semelhantes. |
| **Rede e segurança** | Integração Proton VPN + Tailscale, policy routing/firewalld/zona/IPv4/IPv6/DNS, kill switch, Cockpit localhost, permissões, PAM, sudo/YubiKey, Polkit, SSH e SELinux nos recursos autorizados. | Sem experiências destrutivas na rede/login ativos. Uma sonda de DNS ou routing não prova ausência de fugas, nem uma política presente garante comportamento. |
| **Resíduos de migrações** | Scripts, wrappers, serviços, links, autostarts e ficheiros obsoletos por migrações; configurações duplicadas em namespaces antigos; entradas de pacote abandonadas; paths errados após reorganização. | Distinguir histórico/backup necessário, compatibilidade legada, cache gerada e ficheiros pessoais. Sem eliminação automática; propor backup/quarentena e aprovação. |
| **Permissões e integridade** | UID/GID, modes, ACL, xattrs, contexto SELinux, labels, segurança de diretórios, política de captura, ownership de aplicação e proteção contra symlink attacks. | Validar com gestores e sondas existentes, sem copiar valores privados de runtime para estado desejado. |
| **Coerência do ciclo de vida** | Simular restauro, reaplicação idempotente, recuperação após interrupções e estado após reboot **em VM**, dentro do âmbito testado; verificar que nenhuma regra/config externa é tomada como própria. | CI verde valida código, mas não prova todos os efeitos no anfitrião. Backups e journals legados não devem ser eliminados. |

A lista é um **checklist de riscos e verificações**, não uma afirmação de que algum defeito concreto já foi encontrado.

## Como classificar cada achado

| Estado | Significado e tratamento |
| --- | --- |
| **Defeito confirmado** | Evidência reproduzível de duplicação indevida, link partido, conflito, inicialização errada ou configuração incoerente. Propor correção mínima e teste. |
| **Esperado / legítimo** | Link de ativação, máscara, alias vendor, perfis distintos, output gerado, dependência RPM, backup/compatibilidade. Preservar e documentar. |
| **Suspeita** | Indício sem prova de efeito; aprofundar leitura, sem desativar/remover. |
| **Desconhecido / indisponível** | Falha de leitura, falta de permissões, runtime volátil ou proprietário externo. Não converter em “limpo”. |
| **Externo / pessoal** | Fora do âmbito de sysworkspace. Documentar só referência/owner permitido; não inspecionar dados privados ou intervir. |
| **Ação autorizada pendente** | Correção comprovada mas que exige manutenção, autenticação, reboot, desinstalação ou decisão do utilizador. Manter não aplicada, com plano e recuperação. |

Usar no relatório por achado: ID, componente/owner, caminhos lógicos e destino, contexto (host/versão/data), observação atual, declaração Git, evidência, causa, gravidade, consequência para utilização, ação/decisão, risco, autorização, testes e resultado.

## O que significa “otimizar” nesta revisão

**Otimizar = reduzir complexidade e inconsistência**: retirar sobreposições comprovadas, esclarecer o gestor de cada recurso, preservar apenas um arranque intencional por função, reparar links inválidos, eliminar referências órfãs com segurança e garantir que configuração declarada e configuração efetiva são compreensíveis. Não alterar arbitrariamente `vm.swappiness`, schedulers, clocks de GPU, número de processos ou serviços para produzir estatísticas melhores.

Verificar CPU/latência/energia **apenas se for necessário para demonstrar que uma correção concreta não criou regressão funcional**; não transformar benchmarks de performance num critério novo de encerramento. Os benchmarks já exigidos ao próprio gestor em [DELIVERY](DELIVERY.md) mantêm-se.

## Critérios de aceitação P2

- Existe uma **matriz datada de auditoria real** cobrindo os domínios geridos e as leituras efetivas autorizadas, com indisponibilidades explícitas. Não prometer cobertura integral do Fedora.
- Cada caminho/link/ativação selecionado tem um **gestor identificado** ou uma classificação justificada. Falsas duplicações (vendor/overlay/alias/seed) não são corrigidas como erro.
- **Nenhum defeito crítico confirmado fica silenciosamente por tratar** no âmbito auditado. Se a mudança exigir autorização indisponível, fica com diagnóstico, impacto, plano, mitigação e estado pendente; não declarar resolução.
- Configurações, fontes e serviços corrigidos têm testes que comprovam ausência de conflito e regressão. Alterações na máquina são seletivas e recuperáveis no âmbito suportado.
- A integração de rede e a sessão de utilização normal não sofrem alterações não autorizadas. Não tocar nos componentes Coucou/Mochi excluídos, projetos, credenciais ou dados.
- O relatório final indica **quantos** defeitos foram confirmados, resolvidos, mantidos intencionalmente e ficaram pendentes, **sem inventar ganhos de desempenho**.
- O relatório, as referências na PR e a documentação permitem repetir a análise e perceber o motivo de cada decisão. Checkpoints opcionais, TUI e outros itens P3 não bloqueiam esta aceitação.

## Entrega para o Codex

Quando P1 estiver concluída, executar esta revisão P2 **antes** de marcar a PR pronta. A decisão sobre alterações no Fedora real requer a aprovação pertinente, inclusive quando o objetivo pareça ser apenas “limpeza”. Se não houver autorização/acesso suficiente, concluir apenas a parte reproduzível/offline e **reportar explicitamente** a parte real ainda não validada; não afirmar que foi otimizada.

Após P2, regressar às propostas opcionais P3 em [DAILY-WORKFLOW](DAILY-WORKFLOW.md) e [POST-DELIVERY-OPTIMIZATION](POST-DELIVERY-OPTIMIZATION.md), sem atrasar a missão principal.
