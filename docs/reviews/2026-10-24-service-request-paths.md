# Paths de serviços: links e chamadores declarados — 24-10-2026

paths passa a mostrar os links próprios em declared_links e os ficheiros/links
geridos dos chamadores diretos em request_sources. A projeção usa contratos e
relações já confirmados; não cria outro catálogo, gestor, observador ou fonte
de configuração. [Operações](../OPERATIONS.md) e o
[guia de serviços](../../domains/services/README.md#quem-pode-ativar-um-serviço-por-timer)
explicam como localizar as fontes e os limites dos pedidos.

## Resultado funcional

paths service:user:rede-vigiar.service mostra a fonte própria em resources e,
em request_sources, a fonte do timer e o link declarativo que o referencia.
paths service:system:netmap-dump.service mostra o lançador rede que pode pedir
o arranque. As referências identificam requester, selected_service, tipo de
pedido, roles, gestor, manifesto, source/target e eventual link_target.
deployment=false/effective=false descrevem o papel de consulta; selected_member
indica se o recurso já pertencia à seleção original do componente.

Os links, incluindo máscaras /dev/null, são apresentados como intenção Git,
sem resolver ou ler os targets Linux. source=null e manifest distinguem a entrada
autoritativa de um ficheiro-fonte; @HOME@ conserva a representação simbólica.
Não se seguiu o link de ativação nem se executou o lançador ou serviço para
produzir estes campos.

Só entram fontes/links geridos de um chamador direto com rota declarada confirmada.
Não se percorrem os seus outros pedidos, inputs privados, repositórios externos,
rotas inferidas ou relações de runtime. O filtro de domínio e a variante de fonte
seguem os mecanismos anteriores. Um conjunto vazio não prova ausência de outros
chamadores ou configurações efetivas.

## Separação de consulta e aplicação

resources, relações do grafo, catalog.members, fontes desejadas, classificações
e decisões de ativação conservam o comportamento anterior. A consulta pode
mostrar o ficheiro do timer sem o acrescentar ao plano do serviço. Quando o
componente netmap já inclui esses recursos, selected_member=true torna isso
explícito; a referência não aumenta ou reduz a seleção existente.

Os testes confirmam que o plano HOME de rede-vigiar.service seleciona só a sua
fonte e que o serviço de sistema netmap-dump não adquire alvos HOME por mostrar
o lançador. Os contratos continuam sem uma nova ativação declarada. A revisão
dos dois casos não é encerrada por mostrar quem pode pedir o arranque:
intenção, autorização, conteúdo carregado e execução continuam separados.

O catálogo mantém 2471 recursos/2209 relações, 245 referências/242 fontes em onze
domínios e 38 revisões reportadas/37 após excluir Coucou. Não houve captura nova
de observações ou alteração de pacotes, ficheiros, links, serviços ou workloads.

## Validação e compatibilidade

A árvore e7d52cdb2c7321b63fc716509f3106043192fcb6 passou:

- Sete testes novos de paths, mais os testes existentes de contratos de serviços
  e capacidades por domínio: consulta sem backend nativo, planos/membership
  preservados, máscaras/links sem leitura de targets, domínios, rotas não
  confirmadas, chamadores desconhecidos, limite de um salto e contexto de componente.
- Suite nativa: 1678 testes em 155,705 s, sem dispensas; Fedora isolado:
  1678 testes em 112,174 s, com as mesmas 30 dispensas desse ambiente.
- check.py, Ruff, política de segurança, Gitleaks do índice/histórico, Bandit,
  Actionlint, Zizmor e ShellCheck, pelos validadores existentes.
- Benchmark: restauro mediano 2,3855 s e diff mediano 0,0638 s, dentro do contrato.
- 1142 caminhos locais em links Markdown antes deste relatório, sem faltas;
  não é validação de anchors/URLs externas. A CLI global foi verificada de /tmp
  com SYSWORKSPACE_REPO explícito para esta worktree, nos dois casos documentados.

Os campos JSON são aditivos e os comandos/argumentos anteriores mantêm-se.
Não mudou o schema de observações, os formatos de planos, journals, locks ou
caminhos de recuperação. Reverter código/documentação reverte a apresentação,
sem ação nativa a desfazer. Os relatórios service-request-paths-* ficam em local/.
Depois da árvore testada acrescentaram-se apenas este relatório e a entrada
de validação. P1/P2, decisão PAM, LinuxToys adiado e entrega Git continuam abertos.
HEAD permanece 9d9808c e commits/publicação continuam suspensos.
