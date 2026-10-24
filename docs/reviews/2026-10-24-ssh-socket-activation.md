# SSH local: criação e ativação por socket — 24-10-2026

O catálogo distingue agora os contratos de criação do socket/alias e de ativação,
com base no código e manuais systemd fixados. A relação may-instantiate é
condicional a Accept=yes e ao template padrão, sem overrides nativos. Não
representa Requires/Wants, enablement declarado ou autorização de autenticação.
[Contrato, referências e operação](../../domains/security/SSH-LOCAL.md).

As quatro relações de autoridade usam scope reviewed-project-contract e
effective=false. Reutilizam o mecanismo existente; não há outro gestor ou
ficheiro de configuração. O alias continua OBSERVED, sem manager declarativo,
desired ou origem RPM herdada do target. O fecho revê apenas fragmento e ativação
do contrato publicado. Origem histórica, conteúdo nativo/drop-ins, outros pedidos
e política efetiva continuam não verificados. O socket conserva a revisão de
inputs pendente e SourcePath não reportado.

## Prova nativa isolada

O run c5f56b7470284003852646592f2b634a passou um boot, sem reboot, em SELinux
enforcing, na árvore 2c644c4f8a6e6d57d0813ac071c4d245cd7c5131. Os quatro
fixtures de geração continuam sem ativação. Uma ligação AF_UNIX ao socket normal
do guest recebeu só a identificação SSH, verificou a nova instância e o fragmento
vendor através do alias, e fechou a ligação. Não enviou identificação de cliente,
utilizador, password ou chave; não tentou autenticar. A instância própria terminou;
a limpeza só pode selecionar a instância recém-criada, nunca serviços alheios.

O guard de guest precede a ligação; o host, o socket da estação e credenciais
pessoais não são consultados. O pré-requisito Bubblewrap foi instalado/verificado
por pin/assinatura na VM e retirado para repor o inventário. Os hashes de generator
e template foram comparados aos cabeçalhos RPM, sem prova de assinatura desses
dois providers. Imagem original intacta, processo QEMU terminado e credenciais
temporárias locais removidas. A prova não valida os inputs/listeners do anfitrião
nem autenticação ou login por fatores reais.

## Validação e recuperação

A árvore e01ed8f47b4bb1895eccfe77b7a01f9a02282558 passou:

- 67 testes dirigidos, incluindo quatro novos: diálogo sem envio, limpeza exata,
  rejeição de banner/metadata inválidos e guard antes de qualquer ligação.
- 1811 testes nativos em 218,947 s, sem dispensas; 1811 no Fedora 44 isolado
  em 156,847 s, com as mesmas 30 dispensas e 35 payloads system construídos.
- check.py, Ruff estrito dos quatro Python alterados, política/Gitleaks de
  índice/histórico e os scanners dos gates existentes. Benchmark restore
  mediano 3,3439 s/diff 0,0639 s, dentro do contrato.
- CLI global em /tmp: inspect/paths/dependencies mostram as autoridades e a
  relação condicional, conservando o alias não declarativo e o socket pendente.

Entre a árvore VM e a suite final só mudaram os metadados do catálogo, o respetivo
teste e dois documentos. Helpers, pré-requisitos e cenário executado são iguais;
não se apresenta isso como uma nova VM da árvore final. Depois da suite só muda
documentação de evidência. Resultados ssh-socket-activation-* ficam privados.

Retirar as quatro relações reabre a revisão do alias; a relação condicional pode
ser retirada sem deployment. Não há novos formatos de transação, locks, payloads
privilegiados ou migração local. Consultas não têm efeitos para reverter; alterações
nativas futuras seguem os procedimentos SSH existentes e autorização específica.

São 2492 recursos/2263 relações e 253 referências/250 fontes. Restam dez revisões
brutas/nove sem Coucou: quatro nomes e cinco unidades. Das dezasseis originais,
cinco decisões estão concluídas nos seus âmbitos, duas têm exclusão atual e nove
continuam pendentes. Condição Git e P1/P2 continuam abertos. Não houve alteração
ativa de autenticação/rede, commit, push ou merge; AI Local/Symbiont continuam
ignorados e LinuxToys instalado.
