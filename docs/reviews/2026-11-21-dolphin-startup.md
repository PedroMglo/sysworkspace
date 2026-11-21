# Dolphin: navegação em ciclo no primeiro arranque

## Diagnóstico na estação

Em 21-11-2026, o primeiro arranque do Dolphin 26.08.3-1.fc44 reproduziu
dezenas de alternâncias entre a pasta restaurada e a pasta pessoal, durante
cerca de quatro segundos. O painel Terminal estava guardado como visível.
Uma captura privada mostrou comandos `cd` alternados no terminal integrado.
Não houve mudança de workspace durante o ciclo observado.

A recolha foi limitada aos eventos de título/janela do socket Hyprland e à
janela exata do Dolphin, com `pet-desktop`. Registos completos, capturas,
histórico e nomes de ficheiros pessoais não pertencem a este documento.

O mecanismo é compatível com realimentação da sincronização entre a vista e o
KonsolePart durante o restauro inicial. O [relato KDE 500614](https://mail.kde.org/pipermail/kfm-devel/2025-March/055603.html)
descreve navegação em ciclo com o terminal integrado, mas não demonstra que esta
ocorrência tenha exatamente a mesma causa interna. Na
[implementação 26.08.3](https://github.com/KDE/dolphin/blob/v26.08.3/src/panels/terminal/terminalpanel.cpp),
as mudanças da vista enviam `cd` ao terminal e os sinais do terminal podem mudar
a vista. A ordem dos sinais do arranque não foi instrumentada dentro do processo.

## Mitigação aplicada e reprodução

Deixar o painel Terminal fechado no estado guardado do Dolphin. Preservar o
restauro de pastas/separadores e as preferências normais. Não desativar o
restauro da sessão, apagar caches, editar o estado binário Qt ou substituir RPMs.
Esta intervenção é uma mitigação de configuração, não uma correção do código KDE.

1. Usar `pet-desktop status` e `pet-desktop windows`; escolher a janela exata.
2. Guardar cópias privadas de `.config/dolphinrc`,
   `.local/state/dolphinstaterc` e `.config/session/dolphin_dolphin_dolphin`.
   A cópia desta intervenção fica em `local/dolphin-startup-20261121T120548/`,
   com diretório 0700 e ficheiros 0600, ignorados pelo Git.
3. Se o painel estiver visível, fechá-lo em Ver → Painéis → Terminal (`F4`).
   A API nativa também permite `org.kde.KMainWindow.activateAction` com
   `show_terminal_panel` no objeto `/dolphin/Dolphin_1`; descobrir o serviço
   `org.kde.dolphin-PID` atual, não reutilizar um PID antigo. A ação alterna o
   estado: observar antes e depois, não a executar cegamente.
4. Encerrar a janela normalmente e esperar que todas as instâncias terminem,
   para o Dolphin gravar o estado. Respeitar qualquer aviso de tarefas em curso.
5. Abrir `dolphin` sem URL, com a sessão gráfica disponível, e observar pelo
   menos dez segundos. Não usar uma abertura com URL como prova do restauro:
   esse modo [ignora a sessão anterior](https://docs.kde.org/stable_kf6/en/dolphin/dolphin/configuring-dolphin.html).
6. Confirmar que a pasta restaurada permanece estável e o painel está fechado.
   O terminal continua disponível com `F4`; fechá-lo antes de sair evita voltar
   a guardar a condição que desencadeou o problema.

O Dolphin grava a visibilidade no estado Qt de `.local/state/dolphinstaterc`,
juntamente com geometria e outros painéis. Não há uma preferência escalar
declarada para esta visibilidade no fragmento `dolphinrc`. Por isso, versiona-se
este procedimento revisto, sem promover o estado privado da aplicação a uma
fonte integral ou alterar o manifesto HOME.

## Validação realizada

Depois de ocultar o painel pela ação nativa e encerrar normalmente a aplicação,
dois arranques consecutivos sem URL permaneceram estáveis durante dez segundos
cada. Nos dois, houve apenas a inicialização do título e a seleção da pasta
restaurada em cerca de 0,3 segundos, sem alternâncias posteriores. Uma nova
captura confirmou o painel fechado. O estado foi guardado pelo próprio Dolphin,
sem editar os bytes de geometria ou os dados dos separadores.

`python3 scripts/check.py` passou; a alteração versionada contém apenas este
procedimento e a referência no domínio storage. Não se alterou código Python.

## Recuperação e limites

Para voltar ao painel aberto, usar `F4`. Para recuperar o estado completo anterior,
encerrar todas as instâncias e repor apenas o ficheiro desejado do backup privado,
conservando os atributos; isso pode reintroduzir a oscilação. Não repor a sessão
antiga sobre separadores novos sem rever essa perda de estado.

A comparação antes/depois é uma verificação funcional da mitigação nesta conta;
não prova uma correção upstream nem cobre outros motivos de navegação automática.
