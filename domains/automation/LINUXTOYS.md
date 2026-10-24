# LinuxToys: instalação preservada manualmente

## Decisão atual — 24-10-2026

O utilizador **cancelou a remoção** e mantém a instalação. Não há desinstalação
pendente nem é necessário esperar pela atualização offline para a executar.
A decisão autoritativa está em manifests/capture-policy.json e a aplicação em
manifests/applications.json. A consulta RPM de 24-10 confirmou 0:7.7.1-1.x86_64;
a captura publicada anterior mantém a sua data e os seus limites.

Em 23-10, o utilizador tinha declarado que instalou a aplicação e nunca a usou.
O pedido anterior de remoção foi inicialmente adiado para preservar uma atualização
offline Quickshell, sem transação RPM; em 24-10 foi cancelado. A fila offline não
foi alterada por esta decisão, e o seu estado atual não é inferido do cancelamento.
Não se executou a aplicação ou leu o registo de ações para investigar uso.

## Consulta e responsabilidades

```sh
sysworkspace inspect linuxtoys --json
sysworkspace inspect observed-package:linuxtoys --json
sysworkspace paths linuxtoys --json
rpm -q linuxtoys
```

DNF/RPM gere o ciclo de vida do pacote; não existe requisito de instalação em
packages.json. A revisão administrativa exige os registos RPM publicados com
motivo User; aceita histórico desconhecido, sem certificar payload/configuração
efetivos ou recuperação. A política local preserva .config/linuxtoys sem abrir o conteúdo,
adotar preferências ou afirmar o escritor histórico. A fonte pública lang_utils.py
usa esse namespace para idioma/settings; a versão/path efetivos da conta não
foram resolvidos. A presença do nome observado não prova uso ou ações realizadas.
Não ler o registo para tentar contrariar a declaração do utilizador.

## Utilização e alterações futuras

A instalação da ferramenta não lhe delega os recursos geridos pelo sysworkspace.
Antes de executar uma ação LinuxToys, rever os scripts, destinos, privilégios,
dependências e efeitos; definir um único writer e atualizar as fontes/procedimento
em Git quando a intervenção persistente for autorizada. Não executar manifestos
exportados como reconciliação automática da estação. Planos e backups são próprios
de cada ação; uma simulação não certifica ausência de efeitos.

## Recuperação

Nenhuma remoção aconteceu, pelo que esta decisão não exige rollback. Para uma
alteração futura do pacote, DNF history info identifica a transação; history undo
exige plano, fontes disponíveis e revisão dos efeitos. Não se promete a
disponibilidade futura da versão 7.7.1 ou recuperação de dados por esse comando.

Uma reinstalação futura não foi declarada por manter o pacote instalado. Seguir o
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
