# ADR 0006 — Criar outputs iniciais sem reconciliar a geração da aplicação

Estado: implementado e preparado no Git; 21-10-2026. Não aplicado à sessão ativa.

O HOME geria cursor.lua/colors.lua como cópias completas, mas o DMS/Matugen
também os escreve. Um snapshot de output não deve concorrer permanentemente com
o gerador nem converter cada mudança legítima de tema em drift persistente.
hyprland.lua exige os módulos no arranque, pelo que simplesmente retirar os
ficheiros da reprodução quebraria esse contrato.

Escolhemos uma extensão pequena do gestor existente: install_policy=create-only.
As duas fontes movem-se sem alteração de bytes para domains/desktop/seeds/hypr/dms/.
files.json continua a ser a única autoridade do mapeamento; capture=false e
application_writer são obrigatórios. A política aceita apenas fontes completas;
não combina com links, fragmentos, templates do checkout ou preserve_external.

Num destino ausente o gestor publica o seed atomicamente sem substituição:
uma criação concorrente falha e conserva o ficheiro que apareceu entretanto.
Ficheiros regulares existentes mantêm conteúdo e modo; links e tipos especiais
são recusados antes de qualquer escrita. O catálogo distingue output DYNAMIC,
gestor da criação inicial e aplicação responsável; o drift verifica apenas
presença/tipo, com scope bootstrap-file. Hash/modo do seed não são estado
permanente desejado do output.

Não se escolheu um segundo gerador, um serviço de descoberta ou Ansible para
escrever os mesmos destinos. Também não se adotou esta política para todo dms/:
layout.lua conserva estados xray e os outros ficheiros têm edição persistente
por rever. A evidência e os limites estão no domínio desktop/GENERATED.md.

## Compatibilidade e recuperação

Os comandos, destinos, locks e diretório de backups mantêm-se. A ausência da
política conserva replace. Os estados antes/depois nos journals são os mesmos
ficheiros/links normais; rollback histórico não precisa de localizar os seeds.
Não há alteração do protocolo de recuperação privilegiado.

O comportamento da escrita mudou intencionalmente para estes dois recursos.
Usar gestores e manifesto do mesmo checkout atualizado: um escritor antigo que
ignora campos desconhecidos não implementa create-only. Um schema adicional não
o impediria de ignorar a política. Para reverter, conciliar código, manifesto,
fontes e desktop-doctor em conjunto e rever o plano; não aplicar para testar uma
mudança física. A fixture reviewed-home-policy-changes.json preserva contratos e
hashes anteriores, sem reescrever a baseline da migração original.

A regeneração posterior bloqueia rollback antes de qualquer reposição.
--force continua explícito e pode apagar um output posterior. A implementação
inicial conservava apenas escritas concluídas, com apply_failed/status=applied.
O [ADR 0009](0009-durable-home-recovery.md) substitui esse protocolo por progresso
durável de todos os records e recovery-required se a compensação for bloqueada;
acrescenta recover HOME sem alterar a política dos outputs. Não declarar sucesso
num apply cuja reposição ficou bloqueada.

Testes temporários cobrem criação, preservação, captura, tipos inseguros,
concorrência, falhas e recuperação; um sandbox sem rede e sem HOME/sessão do host
comprovou ainda geração real de cores, reaplicação e proteção de rollback.
