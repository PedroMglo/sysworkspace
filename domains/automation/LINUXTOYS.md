# LinuxToys: instalação opcional e remoção pendente

## Decisão e estado observado — 23-10-2026

O utilizador confirmou que instalou o LinuxToys e nunca o usou; pediu a sua
desinstalação e prefere voltar a instalá-lo apenas se o decidir futuramente.
Essa informação está na aplicação em manifests/applications.json. O RPM local
reportou 0:7.7.1-1.x86_64 e vendor Fedora Copr - user psygreg; a captura anterior
continua datada, sem a reescrever como se observasse o presente.

O plano DNF abaixo remove apenas esse pacote, cerca de 37 MiB, mantendo as
dependências. Não há scriptlets próprios no cabeçalho consultado; isso não
exclui triggers ou outros efeitos nativos da transação. DNF avisou que invalidaria
uma atualização offline Quickshell já preparada. O plano terminou recusado,
sem transação RPM. O utilizador escolheu **adiar a remoção até concluir essa
atualização**. O pacote permanece instalado; não se cancelou a atualização,
alterou o COPR, limpou estado pessoal ou executou a aplicação.

## Consulta e responsabilidades

```sh
sysworkspace inspect linuxtoys --json
sysworkspace inspect observed-package:linuxtoys --json
sysworkspace paths linuxtoys --json
rpm -q linuxtoys
sudo dnf5 offline status
```

DNF/RPM gere o ciclo de vida do pacote; não existe requisito de instalação em
packages.json. A política local preserva .config/linuxtoys sem abrir o conteúdo,
adotar preferências ou afirmar o escritor histórico. A fonte pública lang_utils.py
usa esse namespace para idioma/settings; a versão/path efetivos da conta não
foram resolvidos. A presença do nome observado não prova uso ou ações realizadas.
Não ler o registo para tentar contrariar a declaração do utilizador.

## Concluir a remoção

Depois de o utilizador concluir a atualização offline, confirmar de novo o seu
estado e a versão instalada. Não reiniciar a estação nem executar a atualização
como parte deste procedimento. Repetir o plano e verificar que continua limitado
ao LinuxToys e não invalida outra operação pendente:

```sh
sudo dnf5 --no-plugins --cacheonly --disable-repo='*' --assumeno \
  remove --no-autoremove linuxtoys-7.7.1-1.x86_64
```

Se o plano corresponder ao pedido e não houver transação offline pendente,
executar o mesmo comando sem --assumeno, mantendo a confirmação DNF. Rever o
resultado e o histórico da transação; rpm -q linuxtoys deve confirmar ausência.
Não usar autoremove, rpm -e para contornar o aviso, flags de ignorar dependências,
limpeza de HOME ou remoção de repositórios. Atualizar aqui o resultado real,
sem transformar a captura antiga numa prova atual de ausência.

## Recuperação e reinstalação futura

A remoção ainda não aconteceu e não exige rollback. Depois dela, DNF history
info identifica a transação exata; history undo exige primeiro plano, fontes
disponíveis e revisão das ações. Não prometer a disponibilidade futura da versão
7.7.1 ou recuperação de preferências/dados por esse comando.

Uma reinstalação futura é opcional e exige nova decisão do utilizador. Seguir o
[projeto oficial](https://github.com/psygreg/linuxtoys), confirmar origem/COPR,
assinatura e plano DNF atuais; não executar um instalador remoto durante inventário.
Não importar manifestos de ações para o sysworkspace nem criar requisitos agora.

## Comparação da ferramenta

A leitura estática das fontes públicas instaladas e upstream encontrou Action
Registry e exportação de manifestos. O registry guarda transações reportadas pela
aplicação; não é inventário integral de todos os escritores. A exportação escreve
um manifesto de execução, pode resolver scripts pelo catálogo atual e não fixa
todos os artefactos históricos. Não substitui planos, journals, locks e rollback
do sysworkspace. Como a aplicação nunca foi usada, o registo não será explorado
como evidência de proveniência nesta revisão; não foi lido nem exportado.

Fontes primárias consultadas: [registry](https://github.com/psygreg/linuxtoys/blob/master/p3/app/registry_utils.py),
[manifestos](https://github.com/psygreg/linuxtoys/blob/master/p3/app/manifest_helper.py),
[settings](https://github.com/psygreg/linuxtoys/blob/master/p3/app/lang_utils.py),
[DNF remove](https://dnf5.readthedocs.io/en/latest/commands/remove.8.html) e
[DNF history](https://dnf5.readthedocs.io/en/latest/commands/history.8.html).
