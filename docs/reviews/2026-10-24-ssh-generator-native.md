# SSH gerado: implementação upstream e reprodução nativa — 24-10-2026

A [consulta SSH local](../../domains/security/SSH-LOCAL.md) mostra agora a
autoridade da implementação através dos contratos externos já existentes. Não
foi criado outro gestor, coletor de inventário ou fonte desejada. A prova nativa
usa o próprio systemd numa VM descartável, com inputs sintéticos, sem mudar
listeners, autenticação, bootargs ou credenciais da estação.

## Responsabilidades e fontes

Duas relações unit-implementation-authority ligam o socket local e o alias ao
componente ssh-local. O componente identifica systemd/systemd; código e manual
upstream v259 foram obtidos e fixados por commit/hash em manifests/catalog.json.
O contrato externo tem effective=false. Não atribui fragmento base, enablement,
política de ativação, origem histórica ou inputs privados. O snapshot continua
com SourcePath não reportado; não se inventou uma relação generated-from.

A consulta offline e a CLI a partir de /tmp confirmam essa separação. A revisão
de declaração continua incompleta e os mesmos casos permanecem na triagem. O
alias mantém a relação de link datada sem receber automaticamente o provider
RPM do target como seu proprietário. Nenhum alargamento de alvos HOME/system,
requisito de instalação na estação ou importação de workload resultou das arestas.

## Prova VM

O run 96709fefbeb84527a89222a691580141 passou um boot Fedora 44 com SELinux
Enforcing. A árvore VM b61ddfb543b9447b25aa68151d1cc2d1f8949705 mantém os mesmos
helpers, fixture, contratos e fontes relevantes na árvore final testada. O boot
normal criou o socket AF_UNIX local e o alias para o template vendor esperado.
Apenas o programa e o template públicos selecionados foram comparados aos
digests dos cabeçalhos RPM; isso não é verificação de assinatura histórica.

O gerador correu em Bubblewrap dentro da VM com /usr read-only, sem HOME, rede,
manager ou credenciais da estação. Foram contrastados quatro casos:

| Input sintético | Resultado verificado, sem ativar o fixture |
| --- | --- |
| ssh_auto=1 e credenciais vazias | socket local e alias vendor |
| ssh_auto=0 e credenciais vazias | nenhuma saída de socket/alias |
| ssh_auto=0 e ssh_listen adicional na cmdline | apenas o socket adicional e alias vendor |
| ssh_auto=0 e ssh.listen no diretório fixture | apenas o socket adicional e alias vendor |

Logo, desligar a geração automática não é uma garantia de ausência de pedidos
adicionais. O ensaio não recolheu esses pedidos na estação, abriu uma ligação
ao socket fixture, autenticou por esse canal ou provou toda a exposição efetiva.
O ficheiro gerado pelo boot da VM conservou os mesmos bytes no fim.

O primeiro ensaio falhou por sandbox indisponível: faltava declarar Bubblewrap
para este cenário. Reutilizou-se o pin Fedora do ensaio firewall, sem nova fonte
do RPM, fallback no anfitrião ou redução de isolamento. O pacote foi verificado
por identidade/assinatura, instalado offline só no convidado e depois removido;
a baseline de pacotes do cenário foi reposta. Temporários do fixture foram
removidos. As credenciais de teste do run concluído e do primeiro run já parado
foram removidas, preservando os respetivos relatórios/overlay privados.

## Outras verificações desta etapa

A leitura RPM confirmou o mesmo EVRA ChatGPT instalado. As consultas públicas
locais exatas do RPM e repomd continuam com HTTP 403; o leitor web reconheceu o
tipo RPM, mas não forneceu bytes. Isso não prova ausência do canal nem permite
fixar uma receita verificada. A lacuna de artefacto/reconstrução permanece aberta.
Não houve acesso a perfis, login, alteração de confiança ou transação desse pacote.

As referências atuais a LinuxToys no índice e no guia RPM manual foram corrigidas
para a decisão do utilizador: remoção cancelada, instalação preservada, sem
espera offline pendente. As entradas históricas datadas conservam os seus âmbitos.
A PR 18 foi relida: mantém o mesmo head remoto, sem comentários de revisão novos;
a adenda P1 primeiro/P2 obrigatório continua aplicável. Nenhuma resposta ou escrita
foi enviada à PR, e os dois commits documentais do utilizador permanecem preservados.

## Validação e limites de entrega

A árvore 121fb812872b3b5096f7ddddffcc162b3b2da44d passou:

- 57 testes dirigidos de VM SSH, autoridades, geração e catálogo. Sete testes novos
  cobrem guardas, preview sem execução, isolamento/temporários, inputs limitados,
  digests e separação entre implementação e configuração/ativação.
- 1783 testes nativos em 184,631 s, sem dispensas; Fedora isolado: 1783 em
  139,306 s, com as 30 dispensas próprias do ambiente. HOME, idempotência,
  rollback, launcher/checkout arbitrário e 35 payloads mantêm a prova anterior.
- check.py, Ruff dos seis Python alterados, política, Gitleaks índice/histórico,
  Bandit, Actionlint, Zizmor e ShellCheck pelos gates existentes.
- Benchmark: restauro mediano 2,4363 s/diff 0,0637 s, dentro do contrato atual.

O teste inicial das relações também detetou uma âncora textual de evidência que
não existia no documento. A referência foi corrigida e os testes repetidos,
conservando o validador de evidências. Não se desativou um gate ou teste.

São 2486 recursos/2243 relações, 250 referências/247 fontes em onze domínios e
17 revisões reportadas/16 sem Coucou: oito nomes, sete unidades e um pacote.
Os 13 grupos/35 destinos declarados e as suas provas mantêm os respetivos hashes
/âmbitos; esta VM não é um novo ensaio de todos os gestores ou do Fedora físico.
Depois da árvore testada só mudaram este relatório, VALIDATION e o rótulo LinuxToys
no índice. P1/P2, escolhas de política/âmbito e entrega Git continuam pendentes.
Os relatórios ssh-generator-* e a consulta ChatGPT ficam privados em local/.
HEAD continua 9d9808c, com commits e publicação suspensos e sem mudanças críticas
no anfitrião.
