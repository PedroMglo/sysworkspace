# ADR 0012 — Destinos lógicos e alias local do Fedora

Estado: aceite para implementação e ensaio; sem aplicação nativa.

## Contexto

A instalação observada tem /usr/local/sbin como symlink root para bin, com
ancestrais e destino root sem escrita de grupo/outros. A
[unificação Fedora](https://fedoraproject.org/wiki/Changes/Unify_bin_and_sbin)
prevê esse alias. Quatro helpers declarados usam esse prefixo: configuração
do greeter, restore-gdm, routing Proton/Tailscale e exportador netmap.
A recusa indiscriminada de pais symlink impedia o plano e a comparação destes
ficheiros. O fallback de drift conservava esse limite como unknown por alvo.

## Alternativas e decisão

1. Manter a recusa deixa destinos válidos da instalação sem gestão utilizável.
2. Mover todos os destinos declarados e consumidores para bin implica migração
   dos IDs/contratos e ainda exige recuperar journals antigos com caminhos sbin.
   Não traz melhor isolamento ou organização das fontes, já físicas por domínio.
3. Seguir genericamente symlinks perde a fronteira com caminhos externos/privados.
4. Reconhecer exclusivamente o alias Fedora, verificando a sua confiança e
   convertendo-o para um destino sem pais symlink, preserva os contratos Linux.

Escolhe-se a quarta alternativa. O repositório continua a ser fonte dos ficheiros
e mapeamentos; o SO continua responsável pela sua própria organização. Não criar,
remover, substituir ou mover diretórios nativos como parte desta adaptação.

## Contrato de resolução

system_root.managed_target é a única política de resolução, partilhada pelo
frontend e pelo helper root, que continua a usar apenas stdlib. O leitor root
isolado carrega explicitamente esse helper por runpy, sem o executar como CLI;
repete a validação com a sua própria autoridade antes de ler os alvos declarados.
Mantém -I, regular-file/O_NOFOLLOW e não devolve resultados parciais após erro.

Só um pai exatamente /usr/local/sbin pode mapear para /usr/local/bin. O link
deve pertencer a UID 0 e apontar literalmente para bin ou /usr/local/bin. Raiz,
/usr, /usr/local e bin devem ser diretórios reais root sem escrita de grupo/outros.
Um ancestral symlink é recusado antes de inspecionar o alias. Os restantes
diretórios intermédios existentes sob bin exigem a mesma confiança root e são
inspecionados por ordem, sem descer por um pai não confiável. Pais ausentes são
criados pelo gestor e novamente validados antes da escrita. Os restantes
symlinks em pais continuam recusados pelo guarda original. Links folha mantêm
o tratamento anterior: metadados/link, sem seguir o seu conteúdo.
Um diretório sbin real conserva o seu destino próprio, incluindo em sistemas
sem a unificação. Não usar resolve(), PATH ou uma lista arbitrária de aliases.

## Transações e recuperação

Novos snapshots conservam path lógico e acrescentam resolved_path. O preflight
recusa colisões entre dois nomes que chegam ao mesmo destino físico. Antes de
criar o journal, begin confirma a resolução do preflight. Apply/rollback/recover
revalidam o destino registado; uma mudança de resolução bloqueia antes da escrita
ou undo das ações. --force não contorna essa fronteira. O pin é de caminho físico,
não de inode, mount ou identidade histórica completa do filesystem.
As primitivas de escrita revalidam também o pin após a preparação das pastas,
antes de criar o ficheiro temporário; não escolhem outro destino silenciosamente.

Journals versão 2 antigos sem resolved_path continuam legíveis. Quando o alias
é necessário, a recuperação emite recovery_warnings sobre a falta da resolução
histórica, valida o alias atual e conserva as proteções de conteúdo/modo/dono e
conflitos. Não se inventa o estado anterior da topologia. Usar o gestor atualizado
para estes journals/transações; versões antigas não conhecem esta resolução nem
o novo pin. Não fazer downgrade do gestor durante uma operação pendente.

Os backups continuam em files/ com o path lógico antigo. Não mover nem reescrever
snapshots existentes. /var/backups/fedora-hyprland, /var/lib/fedora-hyprland e
/run/lock/fedora-hyprland-system.lock conservam formatos/caminhos de localização
e exclusão mútua. O campo adicional não exige migrar os backups. A recuperação
de dados/atributos não capturados pelos journals antigos mantém os seus limites.

## Migração e validação

1. Atualizar o helper, frontend, leitor isolado e documentação em conjunto.
2. Confirmar contratos/fontes antigos com a fixture de layout; nenhum payload,
   destino lógico, consumidor de rede/greeter ou configuração ativa é movido.
3. Rever o plano: mostra o alvo físico quando existe o alias validado. A resolução
   do plano não é uma garantia de topologia futura; o apply faz preflight próprio.
4. Ensaiar alias relativo/absoluto, diretório real, confiança, links externos,
   colisões, novo journal, journal legado, interrupção e mudança de topologia.
5. Usar root real apenas em VM descartável: transações em árvore privada de /run
   e uma fixture de leitura no alias real do guest. Nunca executar os helpers
   de rede/greeter ou aplicar os respetivos grupos como teste desta política.

As fontes de configuração e mecanismos de backup/rollback permanecem nos seus
gestores. A aplicação posterior de grupos críticos à estação exige autorização
explícita e revisão dos seus efeitos, independentemente deste suporte de paths.
