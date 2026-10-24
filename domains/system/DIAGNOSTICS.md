# ABRT e alertas SELinux: configuração e dados locais

`app:diagnostic-local-state` preserva os namespaces abrt e sealert.conf na
aplicação/utilizador. A decisão administrativa vive em applications.json; não
instala aplicações nem adiciona fontes/targets. RPM/DNF conserva os pacotes.
Esta revisão não atribui instalador histórico ou comprova valores/configurações
efetivos. Uma classificação OBSERVED não certifica conteúdo público.

```sh
sysworkspace inspect observed-config:abrt --json
sysworkspace inspect observed-config:sealert.conf --json
sysworkspace paths diagnostic-local-state --json
```

Paths expõe apenas convenções, sem abrir a conta. O plano HOME recusa esta vista
sem targets. Não há apply, captura ou reconciliação novos.

## Configuração e consumidores

[ABRT/libreport](https://abrt.readthedocs.io/en/latest/conf.html) separam inputs
globais, preferências locais, filtros e reporting de dados de problemas. Eventos
podem executar programas, e reporting pode precisar de credenciais. A documentação
consultada é anterior ao ABRT 2.17.9-1.fc44 associado por RPM nesta leitura; não
confirma todos os campos ou o formato atualmente utilizado na conta.

No setroubleshoot 3.3.36-3.fc44, o browser.py público instalado resolve
GLib.get_user_config_dir()/sealert.conf, lê checkonlogin e grava uma referência
last. A leitura também pode migrar o ficheiro legado para esse destino. O
[projeto upstream](https://gitlab.com/setroubleshoot/setroubleshoot) é a referência
do pacote; a revisão do código instalado não prova assinatura, bytes dos outros
módulos, configuração da conta ou ativação do daemon/GUI.

Preferências da interface, dados AVC e política SELinux são responsabilidades
distintas. Não iniciar/importar a aplicação para descobrir o path, recolher
logs/bases, provocar crashes, executar sugestões/audit2allow, mudar SELinux ou
enviar relatórios. Não seguir links para dados de projetos ou capturar dumps.

## Alterar, validar e recuperar

Confirmar privadamente versão, input, consumidor e efeitos antes de alterar uma
preferência. Fazer backup privado adequado; uma seleção pública futura exige
campos explícitos, teste de preservação dos restantes e recuperação própria.
Relatórios, identidades e credenciais ficam separados. Repor preferências não
recupera relatórios apagados, desfaz uploads ou reverte módulos/políticas SELinux.
Não há restauro declarativo desse estado local nesta revisão.

Alterar a política administrativa em applications.json e verificar inspect,
paths, check.py e testes de application-state/catálogo. Retirar a política só
reabre a revisão; não altera ficheiros, inicia serviços ou elimina dados.
