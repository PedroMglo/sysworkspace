# ADR 0010 — Preservar metadados HOME antes da publicação atómica

Estado: implementado e provado com SELinux enforcing e dois cortes em VM em
21-10-2026. [Resultados datados](../AUDIT-2026-10-21.md#metadados-home-e-recuperação-com-selinux).
Sem aplicação à conta ativa nesta etapa.

## Contexto e decisão

A validação de rede encontrou um executável HOME cujo contexto diferia da
política. O journal anterior não guardava o contexto original, pelo que não se
atribuiu a causa à substituição. Conteúdo/modo/links e progresso durável não
provam recuperação de atributos do inode. Um restorecon posterior não recupera
automaticamente uma label personalizada nem uma ACL histórica.

Mantém-se o motor HOME e os caminhos/locks do [ADR 0009](0009-durable-home-recovery.md).
O módulo scripts/workstation_core/home_metadata.py trata metadados; manage.py
continua a fornecer planos/formatos/IO e home_transactions.py o journal e progresso.
Usa o kernel para xattrs/ACL e libselinux para política, sem parser próprio de ACLs
ou políticas e sem segundo gestor a escrever os mesmos destinos.

## Propriedade e política

Uma substituição do mesmo tipo preserva UID/GID, contexto SELinux, ACL de acesso
e user.*. O gestor continua sem mudar a conta proprietária; uma mudança de grupo
que o utilizador não possa reproduzir falha antes da publicação. O modo declarado
controla os bits e a máscara ACL pelo chmod do kernel; as entradas nomeadas ficam
preservadas. [Relação entre ACL e modo](https://man7.org/linux/man-pages/man5/acl.5.html).

Para novo inode/tipo, consulta o contexto do destino e tipo finais. A API
selabel_lookup_raw é lexical, sem seguir o link final. Evita a antiga função C
matchpathcon, que podia resolver symlinks. Python Fedora usa python3-libselinux;
em Python isolado sem esse binding, o CLI fixo /usr/sbin/matchpathcon -n -N -m
usa o mesmo lookup lexical. Isso foi revisto no [código upstream 3.11](https://github.com/SELinuxProject/selinux/blob/3.11/libselinux/utils/matchpathcon.c).
Não usa -V nesse lookup nem chama restorecon sobre um destino ainda por instalar.
Uma falha de política/formato bloqueia; ENOENT/<<none>> explícito ou política não
visível conserva o contexto de criação, com basis=creation-context-only, sem
afirmar que o default foi validado. [Contrato de lookup](https://man7.org/linux/man-pages/man3/selabel_lookup.3.html).

python3-libselinux passa a dependência intencional do perfil desktop-base, com
versão RPM observada separadamente em 21-10. Já estava instalado no anfitrião;
esta etapa não instala software. O fallback CLI permite usar venvs isolados sem
carregar módulos ou .pth do Python pessoal.

Preservar atributos existentes não os promove a configuração desejada no Git.
As labels e a política mantêm o seu proprietário. Uma label divergente existente
não é corrigida automaticamente; a reposição ao default continua uma intervenção
explícita e revista. Inventário, captura de fontes e catálogo não exportam os valores.

## Snapshot privado e protocolo schema=3

Só alvos selecionados do manifesto são lidos, sem recursão. O snapshot usa lstat,
fd O_NOFOLLOW para ficheiros e operações no link para symlinks. Guarda UID/GID e
xattrs codificados no journal privado 0600, sob o diretório 0700. user.* pode
conter dados privados: faz parte apenas do backup local desse ficheiro explícito,
nunca da saída do plano, inventário, captura ou fontes Git. Não publicar journals.
Valores não suportados/inacessíveis não são tratados como uma lista vazia.

Schema=3 guarda metadata.before/after, a política escolhida e checksum dos
metadados. Limita atributos a 64, valores agregados a 64 KiB por inode, preparação
a 1 MiB e journal a 4 MiB. Recusa security.capability, assinaturas IMA/EVM,
trusted.* e outros namespaces que precisam de proprietário/procedimento próprio,
antes de ler os seus valores ou substituir ficheiros. Mudanças de tipo que
perdessem atributos de aplicação também exigem revisão manual.

Instala os atributos no inode temporário antes da publicação. Só depois regista
writing com a identidade/progresso e metadata.after. Sincroniza atributos/dados
do ficheiro e diretórios; erros deixam o destino anterior ou o journal retomável.
As regras de identidade de publicação, pending/restored e force mantêm-se.
Preflight e recuperações comparam também os metadados: uma edição só de label,
ACL, ownership ou user.* bloqueia por defeito antes de repor qualquer alvo.
Force continua explícito e não contorna formatos de segurança não suportados.

O rollback repõe os atributos capturados no inode temporário e verifica-os antes
de publicar; recover distingue o estado antes/depois completo e retoma checkpoints.
Dry-run só lê: não testa permissões reais de transição/setxattr/chown, que podem
falhar na execução. [Operações de xattrs](https://docs.python.org/3/library/os.html#linux-extended-attributes)
e [semântica no link/fd](https://man7.org/linux/man-pages/man2/setxattr.2.html).

## Compatibilidade e limites

Lê journals sem schema e versões 1/2 sem os converter em provas de metadados que
não tinham. A recuperação antiga restaura bytes/modo/links e conserva os atributos
atuais quando o tipo coincide, ou a política atual para um tipo recriado; mostra
metadata_warnings e historical-metadata-not-recorded. Não inventa contexto
histórico. Prepared antigo continua a exigir revisão explícita de propriedade.

Versões anteriores ao schema=3 devem recusar esses journals; usar o gestor
atualizado até concluir a recuperação. Mantêm-se nomes de backups/lock e a exclusão
entre escritores atualizados. Escritores pré-lock/aplicações exigem coordenação.
Não migra os journals da conta ativa nem reconcilia automaticamente contextos.

Não inclui diretórios, timestamps, flags imutáveis, capabilities ou assinaturas
de integridade. Xattrs sem suporte ficam explicitamente indisponíveis e uma
mudança de suporte durante restauro bloqueia. A prova de durabilidade depende do
filesystem/dispositivo e abrange os fixtures e atributos reportados, incluindo
symlinks; não é garantia contra corrupção física ou uma aplicação maliciosa.
Os requisitos restantes da estação conservam o [contrato integral](../DELIVERY.md).

## Validação

test_home_metadata.py cobre atributos privados, ACL real gerada por setfacl,
mask/chmod e recuperação, edição posterior, falhas antes de publicar, checksums,
legacy, privacidade na captura e lookup lexical/fallback limitado. Os testes
existentes de subprocessos continuam a interromper publicação e restauro reais.
O [cenário VM home-metadata](../../automation/testing/VM.md#cenário-home-metadata)
usa SELinux enforcing, default de executável novo, contextos personalizados de
ficheiro/link, ACL/user.* e dois cortes abruptos antes dos checkpoints. A versão
do binding e os resultados datados ficam no relatório/auditoria.
