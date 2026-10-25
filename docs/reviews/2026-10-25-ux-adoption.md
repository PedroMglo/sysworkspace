# Experiência diária: publicação e adoção efetivas — 25-10-2026

A interface foi disponibilizada no checkout canónico desta estação. De qualquer
diretório, `sysworkspace` abre a TUI num terminal; sem TTY mostra um resumo e
termina. `sysworkspace search VPN` e `sysworkspace component tailscale` dão acesso
equivalente sem Textual. O setup é explícito: `sysworkspace ui --setup`.

## Publicação e transição executadas

O utilizador retomou a entrega junto da YubiKey, levantando a suspensão de
commits para publicar e adotar o código. A primeira publicação contém cinco
commits focados e assinados, com os hooks ativos:

| Revisão | Responsabilidade |
| --- | --- |
| `468c767` | Registar a migração local validada, cuja árvore coincide com o índice canónico preservado. |
| `0111e65` | Adaptadores HOME guardados, limites de leitura e consultas passivas. |
| `70ae017` | Preparação, execução seletiva, exclusão nativa e registos de revisão DNF. |
| `1f5c4d9` | Interface, CLI equivalente, percursos completos e análise guiada. |
| `862cb61` | Guias, contratos, aceitação e plano de adoção autorizado. |

O checkpoint anterior `4741247` foi preservado. A branch `ux/daily-management`
foi publicada e a [PR #23](https://github.com/PedroMglo/sysworkspace/pull/23)
aberta para `main`, sem merge ou reescrita de histórico. O hook de push executou
e aprovou scanners, suite completa e benchmark antes da publicação inicial.

No canónico `/home/pmglo/sysworkspace`, o preflight renovado confirmou que as
entradas/blobs/modos do índice coincidiam exatamente com a árvore assinada
`70e1f9c34a1dbe916dbde6797ba2f20446d9388a`, sem alterações unstaged. O checkout
nativo para `468c767` reconheceu a migração já staged e ficou limpo. Depois foi
criada a branch de utilização `delivery/daily-management-20261025` em `862cb61`.
Não se usou force, reset, clean ou stash manual, nem se removeu uma worktree.

O launcher e o registo global conservaram os mesmos bytes/modos; o destino
continua canónico, não uma worktree temporária. `ui --setup`, chamado de `/tmp`
sem override, preparou/verificou apenas ambientes e scanners do projeto, com
versões/hashes fixados. Não foi feito pip global/user ou instalação RPM.

## Validação depois da adoção

| Ensaio executado | Resultado |
| --- | --- |
| Comando global de `/tmp`, sem override | Resumo identifica o canónico, branch de utilização, revisão `862cb61` e zero propostas no checkout. |
| CLI de pesquisa/componente | VPN encontra Tailscale, Proton e integração; Tailscale apresenta cinco fontes e cinco relações. |
| TUI real em PTY, utilizador normal, 80×24 e sem cor | Entrada sem argumentos, pesquisa VPN, abertura de componente, voltar e sair com código 0; abertura observada em 0,994 s. O ensaio aguarda o estado pronto e drena a saída do terminal. |
| Interação no canónico com catálogo/Git reais | VPN → Tailscale → fontes → routing → relação Proton → voltar. Sondas do anfitrião foram proibidas durante esta navegação. Leitura inicial 0,378 s; pesquisa 0,027 s. |
| Dependência UI e controlos Git | Todos os pins correspondem ao lock; guard em HEAD, hook nativo e assinatura obrigatória prontos. Não foi criado commit de demonstração pela UI. |
| `doctor --json` | Catálogo válido, recuperação legível completa e nenhuma operação pendente nesse âmbito; não é uma certificação de saúde. |
| Análise rápida | Leitura concluída, resultado parcial: zero problemas confirmados, 21 diferenças preservadas, três leituras indisponíveis e quatro exclusões. Código de saída 2 explicita a cobertura parcial. |
| Análise networking limitada a Tailscale | Dez sondas concluídas, zero achados no âmbito selecionado, código de saída 0; não certifica toda a rede/firewall. |
| Preservação | Seis ficheiros da outra sessão com bytes/modos/blobs do índice e HEAD intactos; launcher/registo intactos e checkout canónico limpo. |

As medições são observações locais, não garantias em arranque frio. As análises
não pediram sudo/Polkit nem efetuaram escritas ou correções no Fedora. As 21
diferenças já conhecidas não foram reconciliadas para melhorar uma contagem.

## Testes e correção da matriz CI

A [aceitação técnica](2026-10-25-daily-ux-acceptance.md) contém 2029 testes gerais
(25 dispensas de UI opcional no Python base), 138 testes da experiência sem
dispensas, scanners, auditoria dos locks e benchmark com a referência aprovada.

Na primeira publicação, a CI aprovou segurança, performance, terminal e Python
3.14, mas revelou um mock não portável num teste de permissões em Python 3.12.
O teste interceptava `os.lstat`, uma chamada interna que não é igual em todas as
versões. Foi corrigido para interceptar `Path.lstat`, a API usada pelo gestor.
Os 19 testes de execução RPM passaram em Python 3.12 e 3.14 após a correção.
Não foi relaxada a política: estado offline inacessível continua desconhecido
e bloqueia execução. O código de produção não precisou de alteração.

As verificações remotas pertencem ao SHA concreto da PR; consultar os seus checks
para o estado atual. Os relatórios históricos não substituem a CI da revisão
publicada, e uma correção exige os hooks/gates normais novamente.

A revisão da PR identificou ainda a janela entre persistir o journal RPM
`applied` e finalizar o marcador. A correção conserva a prova de instalação e
finaliza apenas os metadados sob os locks existentes e nativos. O histórico e a
interface mostram a pendência, com revisão suportada mesmo sem a preparação
privada. Não há repetição DNF ou eliminação manual do marcador. Os ensaios incluem
falha na escrita final, repetição idempotente, lock ocupado, estado concorrente,
marcador alheio/ausente e nova interrupção na revisão. O contrato está na
[ADR 0035](../adr/0035-native-operation-review.md).
Depois desta correção, os 104 testes de pacotes passaram nas duas versões de
Python (quatro dispensas nativas em 3.12); os 139 testes da experiência passaram
sem dispensas, incluindo a seleção de uma finalização pendente no histórico TUI.

## O que mudou na máquina e como recuperar

Mudaram o checkout de código utilizado e os ambientes locais do projeto. A
organização por onze domínios e a instalação nos destinos exigidos pelo Linux
foram preservadas. Não houve aplicação de grupos HOME/system, alteração de
PAM/sudo/SELinux/rede/boot, reload/restart de serviços ou remoção de dados.

A recuperação do código segue [UX-ADOPTION](../UX-ADOPTION.md): rever/preservar
novas propostas e usar checkout nativo do commit de migração validado `468c767`.
Não implica rollback de pacotes/configurações do anfitrião. O registo global
continua canónico e a CLI técnica anterior mantém-se acessível nessa revisão.

## Cobertura e próximo âmbito

A nova experiência oferece os seis percursos no âmbito suportado. Antes eram
necessários IDs, JSON e coordenação manual dos scripts/Git; agora há pesquisa,
decisões explícitas, planos exatos, resultado e recuperação na mesma interface.
As escritas perigosas foram demonstradas apenas em fixtures/raízes temporárias;
disponibilizar a interface não aplica automaticamente o estado desejado.

Permanecem as exclusões Coucou/Mochi e AI Local/Symbiont, os inputs partilhados
sob hold, LinuxToys preservado e a dock como acompanhamento físico separado.
Recursos privados/dinâmicos/externos e leituras protegidas não viram ausência ou
saúde garantida. Não existe rollback universal de RPM, scriptlets ou dados.
O próximo âmbito delimitado é a revisão humana desta PR e, separadamente, os
acompanhamentos físicos ou novos recursos explicitamente escolhidos. Não há
reconciliação automática, remoção ou merge implícitos nesta entrega.
