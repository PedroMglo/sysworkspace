# Copilot global: programa, instruções e estado privado

O componente copilot-native reúne a entrada global e um candidato público para
revisão manual. O programa e as suas atualizações pertencem ao procedimento de
instalação escolhido; o gestor HOME conserva apenas as instruções já declaradas.
O código, ambientes e dados dos projetos mantêm a gestão própria. Esta revisão
não concilia Coucou, hooks ou preferências desse projeto.

```sh
sysworkspace inspect copilot-native --json
sysworkspace paths copilot-native --json
sysworkspace inspect binary:copilot --json
sysworkspace inspect copilot-cli --json
sysworkspace prepare copilot-cli --artifact ARQUIVO
```

inspect/paths usam observações datadas. A decisão de preservação revê a entrada
regular em account-local-bin, sem inventar provider ou instalação desejada.
O nome copilot conserva a consulta ao executável; copilot-cli conserva a aplicação
e o seu único alvo HOME. A vista copilot-native inclui só binary/recipe e não
acrescenta o alvo de instruções ao plano do programa.

## Identidade observada e candidato público

A leitura selecionada de 24-10 encontrou um ELF regular 0755 da conta com
185994048 bytes e hash estável. A versão 1.0.98 em registos anteriores é histórica;
não foi promovida a versão atual ou desejada. O arquivo standalone público dessa
release contém um membro de 186059584 bytes. Essa diferença prova que não são
o mesmo ficheiro, sem indicar quem instalou/alterou o programa ou se há defeito.

Os dois assets oficiais consultados, standalone e pacote, foram descarregados e
conferidos por tamanho/SHA256 publicados na API GitHub. A listagem do pacote
terminou com 234 cabeçalhos no tar nativo isolado, sem encontrar um ficheiro com
o tamanho do ELF selecionado. As tentativas anteriores do diagnóstico limitado
a 64 entradas ficaram incompletas; não provam ausência de um componente.

Dois diagnósticos de uma cópia do ELF, só com --version num contentor Fedora limpo,
terminaram com exit=1 e não confirmaram a versão. O segundo criou explicitamente
o HOME de teste. Ambos usaram rede desligada, root read-only, UID1000, 512 MiB,
um CPU, 64 PIDs e nenhum HOME/credencial da conta. Os contentores foram removidos;
não se conservaram outputs brutos. Isto não prova falha na estação: ambiente,
dependências e condições de execução diferem. A versão nativa continua desconhecida.
O coletor binary continua sem executar os programas; estes diagnósticos separados
não são uma nova sonda automática ou uma promessa de execução sem efeitos.

A [receita](recipes/copilot-cli-release.json) verifica o arquivo standalone completo
como ficheiro opaco, através do leitor existente. prepare não analisa membros,
extrai, executa, instala ou verifica assinaturas. O limite de 128 MiB do leitor de
arquivos mantém-se; não se alargou o parser para este executável. Um resultado
verified=true confirma só os bytes desse candidato, sem os equiparar ao nativo.

## Onde configurar e quem gere

| Recurso | Responsabilidade |
| --- | --- |
| ~/.local/bin/copilot | Entrada manual preservada; versão/origem atuais não confirmadas. Outras instalações e ordem PATH têm revisão própria. |
| Arquivo do candidato | Metadados autoritativos na receita; nenhuma instalação é solicitada por existir o candidato. |
| ~/.copilot/copilot-instructions.md | HOME instala a fonte partilhada já declarada em manifests/files.json. Alterar a fonte revista, consultar plano e rollback HOME. |
| Restante ~/.copilot | Aplicação/utilizador e backup privado: autenticação, sessões, hooks, extensões e histórico não são capturados. Overrides podem mudar os caminhos. |

A [instalação oficial](https://docs.github.com/en/copilot/how-tos/copilot-cli/set-up-copilot-cli/install-copilot-cli)
admite npm, Homebrew e script standalone com versão/prefixo selecionáveis. São
métodos alternativos; escolher um responsável antes de substituir o programa.
A consulta não lê npmrc, tokens ou ficheiros da aplicação para escolher por ti.
O [contrato de configuração](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference)
inclui estado privado e overrides. Não executar auth/env/inferência para validar
esta decisão. O [procedimento histórico de estado local](../../docs/COUCOU.md#estado-do-copilot-no-disco-interno)
conserva os seus backups e âmbito; não é reaplicado por esta revisão.

## Alterar, validar e recuperar

Para alterar instruções públicas, usar plano/aplicação seletiva e journals HOME.
Isso não reinstala o programa ou restaura autenticação. Alterar o programa exige
rever método, origem/versão pretendida, dependências, disponibilidade e efeitos
do instalador. A simulação do sysworkspace não executa nem simula esse script.

Guardar uma cópia privada revista dos componentes necessários da instalação e
dos seus atributos antes da alteração, respeitando os limites de projetos e dados.
Conferir artefactos e ensaiar a reconstrução num ambiente descartável compatível.
O diagnóstico de cópia acima não comprovou a execução atual nesse ambiente;
copiar apenas o ELF ou confirmar um arquivo não garante cliente utilizável.
Uma eventual recuperação pelo candidato histórico muda os bytes e exige decisão
explícita sobre a versão; nunca o aplicar como reconciliação automática.

Recuperar programa, instruções e conta são tarefas separadas. Os journals HOME/system
não recuperam a instalação, as sessões ou fatores privados. Reverter a receita/
decisão retira consultas e reabre a revisão, sem remover ou substituir o cliente.
Compatibilidade dos leitores e garantias do modo opaco no
[ADR 0026](../../docs/adr/0026-manual-file-and-gzip-review.md); código desse modo,
locks e caminhos de recuperação mantêm-se.
