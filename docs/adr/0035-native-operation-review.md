# ADR 0035 — Revisão explícita de uma operação RPM incerta

Estado: implementada na continuação UX; validação nativa e de interação isolada.

## Decisão e fronteira

Acrescentar `package-review JOURNAL`, acessível no histórico RPM da TUI. É uma
decisão humana de aceitar o estado atual depois de rever os efeitos. Não instala,
remove ou repete pacotes, executa scriptlets, muda serviços ou certifica recuperação
de dados. Não converter igualdade de versões numa alegada ausência de efeitos.

`package_records.py` centraliza caminhos e autoridade dos registos; apresentação,
consulta e execução partilham o mesmo seletor exato. O lado root continua a usar
`system_root.py` e o lock legado. A UI usa `packages.close_review`; não escreve
registos privilegiados diretamente. CLI básica não depende de Textual.

A consulta lê apenas o journal escolhido, marcador, estado de revisão, identidades
RPM e código atual. O token fixa esses dados e a decisão. Antes de escrever, o lado
root repete a avaliação sob o lock legado e a exclusão nativa. Não há seleção da
última operação, `--force`, limpeza automática de marcadores ou escrita no Git.

## Exclusão nativa e processo sobrevivente

Um PID do gestor não demonstra que o DNF filho terminou. Usar a API
`Base.lock_system_repo()` com exclusão WRITE/NON_BLOCKING, que a biblioteca mantém
até terminar as transações. Resolver `persistdir` pela configuração nativa, sem
carregar repositórios/plugins ou executar um solver adicional. O replay conserva
explicitamente esse `persistdir` para a operação.
[Contrato da API](https://github.com/rpm-software-management/dnf5/blob/5.4.6.0/include/libdnf5/base/base.hpp),
[implementação do lock persistente](https://github.com/rpm-software-management/dnf5/blob/5.4.6.0/libdnf5/base/base.cpp).

O localizador e a identidade dos RPM do motor ficam no journal. A preparação do
lock persistente ocorre apenas na execução privilegiada confirmada, antes de
iniciar DNF. A consulta não o cria. O runtime `python3-libdnf5` é um requisito
declarado do grupo `gestao`, também necessário à consulta nativa de opções DNF.
Não foi instalado nesta sessão; já existe na estação. Os comandos antigos do
helper continuam independentes desta biblioteca.

Na revisão, a API exclui DNF e um lock de leitura POSIX sobre o localizador RPM
exclui escritores RPM, permitindo consultas. Validar ownership, ancestrais,
regularidade e identidade dos ficheiros; não seguir links, apagar ou substituir
locks para obter acesso. Não usar `flock` como substituto do protocolo `fcntl`.
[Implementação RPM](https://github.com/rpm-software-management/rpm/blob/rpm-6.0.2-release/lib/rpmlock.cc).

Uma atualização do motor pode mudar o contrato usado por um processo antigo.
Comparar as identidades DNF/libdnf5/bindings/RPM antes e durante a exclusão. Se
divergirem, exigir procedimento manual; não presumir que um lock da nova versão
exclui um processo antigo. Falta de biblioteca, permissão ou localizador também
recusa o encerramento e preserva a evidência.

## Decisão, falhas e recuperação

Exigir `--ack-review` após rever serviços, configurações e dados afetados. Efeitos
críticos declarados exigem ainda `--ack-critical`. Ambos são declarações do
operador, não testes ou backups produzidos pelo comando.

Cada token tem snapshots privados dos metadados anteriores e do inventário RPM em
`package-operations/ID/reviews/`, com modo 0600, e um recibo público sem conteúdos
privados. O ponteiro de finalização distingue `prepared` e `complete`. A gravação
é durável: recibo/provas, ponteiro preparado, journal, marcador da própria operação,
recibo e ponteiro concluídos. Se o marcador já for de outra operação, preservá-lo.

O journal passa a `reviewed` e conserva o resultado/certeza anteriores. A resposta
separa `record_verified=true` de `verified=false`: o registo foi confirmado, não o
funcionamento da aplicação. Não chamar a esta ação rollback ou instalação verificada.

Uma falha a meio mantém as provas e apresenta revisão incompleta. Reler e confirmar
uma nova avaliação retoma a finalização; os snapshots anteriores são preservados.
Repetição de uma revisão já concluída só reconhece a prova existente, sem repetir
DNF ou alterar o marcador de outra operação. Provas removidas ou contraditórias
não são anunciadas como verificadas.

Registos anteriores sem localizadores/identidades nativas continuam consultáveis,
mas exigem procedimento manual para encerramento. Não reescrever transações
HOME, `last.json`, backups ou locks legados para adaptar este protocolo.

## Validação e limites

Fixtures exercitam o lock nativo em processos distintos, incluindo um filho que
conserva o lock depois de o gestor morrer; o supervisor descartável recolhe esse
filho. A base RPM vazia e os ficheiros de lock de teste ficam numa raiz isolada,
com anfitrião em leitura. Os locks explícitos desta implementação foram exercitados
apenas nas raízes descartáveis; as consultas RPM normais do anfitrião são de leitura.

Também se testam alterações concorrentes, ACK crítico, ausência de provas,
finalização parcial e a mesma sequência de decisão na TUI 80×24. O protocolo sudo
é substituído por um executor explícito nos ensaios; a produção mantém autenticação
nativa fora dos widgets. Ver [resultados e incidente de isolamento](../reviews/2026-10-25-native-operation-review.md).

A intenção privada da instalação continua a ser necessária para a continuação
automática da adoção. O arquivo root é conservado, mas recuperá-lo pela interface
quando a preparação privada desaparece permanece trabalho posterior. A alternativa
atual é rever uma adoção explícita do RPM instalado; não inventar a intenção perdida.

## Finalização interrompida depois de uma instalação verificada

O journal `applied` é persistido antes do marcador ativo. Se uma interrupção
deixar apenas o marcador em `running`/`needs-review`, o histórico identifica a
finalização pendente. Não apagar o marcador nem repetir a transação DNF.

Uma repetição explícita da execução original pode finalizar apenas esse marcador,
com preparação/fontes/índice ainda iguais, journal privilegiado verificado,
inventário RPM esperado e exclusão nativa DNF/RPM. Revalida tudo sob os locks e
preserva marcadores ausentes ou pertencentes a outra operação.

Sem a preparação privada, escolher o journal no histórico e rever `package-review`
oferece a finalização dos registos. Exige token fresco, confirmação humana, ACK
crítico aplicável, inventário correspondente e exclusão nativa. Preserva o estado
`applied` e a prova original; snapshots/recibos conservam cada tentativa. Também
recupera uma interrupção na gravação do marcador ou do recibo final. Não certifica
runtime/scriptlets nem instala, remove ou reexecuta pacotes.
