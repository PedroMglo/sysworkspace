# Continuação UX — revisão de operações RPM incertas

Implementado o percurso de escolher um registo RPM, rever a evidência atual,
confirmar a revisão manual e registar essa decisão. Não é uma reinstalação,
remoção ou rollback. O resultado conserva `verified=false` para o funcionamento
da aplicação e distingue a confirmação dos metadados (`record_verified=true`).
[Decisão e contrato](../adr/0035-native-operation-review.md).

O token fixa journal, marcador, inventário RPM e código atual. O lado root usa o
lock legado, a API de exclusão DNF e o lock de leitura RPM. Um filho que sobrevive
ao gestor continua a impedir a revisão. A identidade do motor também é conferida;
uma atualização exige confirmação manual do protocolo anterior. Não se removem
locks, marcadores ou provas para forçar acesso.

Cada revisão conserva snapshots privados e um recibo por token. Falhas entre
journal, marcador e recibo ficam visíveis como finalização incompleta e permitem
reler/confirmar. O marcador de outra operação permanece intacto. Repetir uma
revisão concluída verifica a prova e não repete DNF ou altera outro marcador.

A TUI mostra o registo escolhido, condições, efeitos e limites. A confirmação
manual é obrigatória; efeitos críticos precisam do seu ACK específico. Depois
da decisão, voltar atualiza página e histórico. A mesma API está na CLI
`package-review`, sem carregar catálogo ou Textual. Registos legados sem os novos
metadados continuam legíveis, com encerramento manual explicitamente indicado.

Validação executada:

- **1989 testes em 289,798 s**, sem falhas, 20 dispensas relativas à UI opcional.
- **104 testes da experiência em 136,507 s**, sem dispensas. A alteração final
  de classificação crítica de containers tem ainda cobertura na suite completa.
- Os dez testes de revisão cobrem concorrência, ACK, provas ausentes, repetição,
  falhas de finalização e preservação de outro marcador. Quatro testes de locks
  usam a API libdnf5 real, processos distintos, RPM isolado e atualização do motor.
- O ensaio de filho sobrevivente usa um supervisor descartável que recolhe esse
  processo. As raízes de escrita e locks explícitos são temporários; consultas
  às identidades dos pacotes do motor no anfitrião são apenas de leitura.
- Os 19 testes do adaptador de execução incluem replay de RPM assinados numa
  raiz descartável e confirmação crítica para o domínio containers.
- Cinco testes novos de CLI/TUI demonstram escolha, confirmação e resultado a
  80×24, recusa por concorrência e consulta indisponível/legada.
- Ruff, Bandit, verificação estrutural e `git diff --check` passaram; a revisão
  de conteúdo/segredos inclui os novos ficheiros, sem exportar estado privado.

O requisito `python3-libdnf5` passou a ser declarado no grupo `gestao`. Já está
instalado nesta estação; não houve instalação/remoção de pacotes nem alteração
de serviços, rede, autenticação, SELinux ou outras políticas para demonstrar isto.
O checkout global, os seis ficheiros da outra sessão e o índice da migração foram
preservados. Não houve commit ou push desta continuação.

## Incidente no isolamento de um teste

Um teste de protocolo inicial capturava `subprocess.run` no argumento por omissão
e acabou por chamar `sudo` real. A autenticação foi recusada; o helper privilegiado
não executou a operação. O runner passou a ser resolvido na chamada, os ensaios
usam executores explícitos e uma regressão cobre o caso do runner por omissão.

Houve tentativas de autenticação: não declarar logs/contadores inalterados. A
consulta não privilegiada de contadores foi recusada por permissões. Não se
alteraram ou limparam políticas/contadores. As fontes PAM selecionadas foram lidas
sem exportar conteúdos; não referenciam `pam_faillock`, o que não constitui uma
auditoria completa de todos os mecanismos de autenticação. Não foi criado qualquer
registo ou marcador RPM deste gestor no anfitrião.

## Limites e continuação

Igualdade de versões não prova recuperação de dados ou ausência de efeitos dos
programas de instalação. O ACK humano não cria backups nem executa testes externos.
Registos legados, motor atualizado ou exclusão indisponível exigem procedimento
manual. Não fornecer um botão que finja resolver esses casos por remoção do estado.

A continuação automática da adoção ainda exige a intenção privada original.
O arquivo root é preservado; recuperá-lo na interface quando essa preparação
desaparece continua um limite conhecido. Pode preparar-se uma adoção explícita
do pacote instalado com uma intenção novamente revista, sem inventar a anterior.

Seguem análise guiada por domínios/triagem, auditoria dos percursos completos e
adoção global conforme autorização. A missão não está concluída e os commits
continuam suspensos.
