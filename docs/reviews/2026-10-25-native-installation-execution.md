# Continuação UX — execução RPM e adoção da intenção

O percurso da TUI/CLI já permite preparar origem/versão/dependências, rever as
condições, confirmar execução seletiva e continuar para adoção/versionamento de
um requisito permanente. O gestor usa DNF, o lado root existente e o lock legado.
[Contrato](../adr/0034-native-package-execution.md).

O executor verifica identidade do utilizador, HOME/UUID privados, código do
gestor, fonte/ref/índice, plataforma, base RPM, receitas protegidas e estado offline.
Congela os RPM em root, exige assinatura/digests confiáveis e faz replay estrito.
Não importa chaves, executa grupos adicionais ou usa ignore/skip para forçar sucesso.
O registo RPM conserva intenção, referências, efeitos/ACK críticos e logs privados.
Não altera os caminhos ou journals de rollback HOME/ficheiros existentes.

Validação executada nesta etapa:

- Suite final nativa: **1960 testes em 292,142 s**, sem falhas, 16 dispensas
  relativas à UI opcional.
- Suite final de experiência em Textual: **93 testes em 126,784 s**, sem dispensas.
- Os 18 testes do novo adaptador incluem instalação real de dois RPM assinados
  num installroot descartável, dentro de user namespace e com o anfitrião em
  leitura. Repetir reconhece a operação sem executar DNF novamente.
- Casos de índice/fonte/código alterados, versões divergentes, receita protegida,
  assinatura não confiável, atualização offline, falta de permissões, metadados
  ilegíveis, lock legado e falha nativa. Falha com inventário RPM igual não é
  declarada como máquina inalterada: scriptlets podem ter produzido efeitos.
- Interação 80×24: instalar → intenção preservada na adoção → patch → assinatura
  simulada recusada, mostrando máquina alterada/Git pendente. Protocolo sudo e
  resultado nativo estruturado testados sem abrir autenticação na máquina real.
- Os 76 testes de sistema passaram após a extensão do helper. Ruff, Bandit,
  verificações estruturais e `git diff --check` passaram.

A assinatura de RPM usa chaves descartáveis, importadas apenas na raiz de teste.
A assinatura de Git conserva os hooks/controlo nativo existentes; não houve commit
real desta tarefa, alteração de chave/YubiKey ou bypass de controlos.

Na máquina real só foi lido o estado offline. Continua `download-complete`,
mesmo sem `/system-update`; a instalação seria bloqueada para preservar essa
atualização. Nenhum pacote, serviço ou configuração crítica do anfitrião foi alterado.

Verificar transação/identidades RPM não certifica runtime da aplicação nem todos
os efeitos de scriptlets. Backups/testes externos para ações críticas são uma
responsabilidade explícita do operador; o ACK não os cria ou verifica por si.
Um inventário de hashes não é backup e não há rollback universal de DNF.

Antes da adoção global faltam consulta/encerramento assistido de revisões RPM,
invalidação da consulta após adotar novos requisitos e análise guiada por domínios.
O catálogo é atualmente construído uma vez por instância; a atualização de resumo
relê Git, mas não reconstrói esse catálogo. A finalidade de um requisito novo deve
também integrar a pesquisa gerada, em vez de apresentar só a descrição do grupo.
Estes pontos permanecem trabalho da missão; não apagar registos para os contornar.

O launcher global mantém o checkout canónico. Commits e push continuam suspensos,
e a missão integral permanece ativa.

Atualização posterior: consulta/navegação RPM e invalidação do catálogo foram
implementadas na continuação. O encerramento de revisões RPM e a análise por
domínios permanecem pendentes; ver o estado corrente em [UX-DELIVERY](../UX-DELIVERY.md).
