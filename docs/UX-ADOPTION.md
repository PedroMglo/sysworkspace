# Adoção da experiência diária — plano revisto

Em 25-10-2026, o utilizador retomou a entrega final junto da YubiKey, autorizando
commits assinados, publicação e adoção do código. Este plano não autoriza contornar
assinatura, hooks, histórico ou trabalho concorrente. O launcher continua
registado para `/home/pmglo/sysworkspace`.
Experimentar a continuação sem alterar o registo:

```sh
SYSWORKSPACE_REPO="$HOME/sysworkspace/local/worktrees/daily-management-ux" sysworkspace ui
```

## Destino e invariantes

Manter o checkout canónico como destino global. Não registar uma worktree de
desenvolvimento como se fosse a instalação final. Adoção significa disponibilizar
o código/interface e o ambiente opcional nesse checkout; **não** aplicar grupos
HOME/system, instalar pacotes Fedora, recarregar serviços ou reconciliar diferenças.

Permanecem os destinos Linux, fontes por domínio, transações/locks legados,
backups, exclusões e dados de projetos. Não remover nenhuma worktree ou cache
para limpar contadores. As seis alterações da sessão preservada permanecem nessa
branch, com os mesmos bytes, modos, índice e HEAD.

## Sequência de publicação e transição

1. **Com a retoma autorizada**, rever o diff completo e preparar commits
   focados/assinados na worktree UX. O overlay staged da migração tem dez caminhos
   e uma árvore conhecida; guardar essa migração num commit próprio antes das
   mudanças da interface. Preservar as propostas unstaged nos mesmos documentos.
   Se hooks modificarem fontes, rever e repetir a validação normal.
2. Executar os gates exigidos, incluindo o gate de push/benchmark e o ambiente
   UI. Publicar a branch/PR conforme a autorização vigente; sem merge automático.
   Os controlos de commit focado precisam de estar efetivamente em HEAD para
   habilitar o versionamento pela interface. Não basta haver ficheiros locais.
3. Renovar o inventário Git/registro do canónico e de todas as worktrees afetadas.
   Verificar bytes/índice/HEAD contra os guardados. Qualquer edição nova exige
   conciliação; não usar reset/clean/force/stash indiscriminados.
4. Confirmar que o índice canónico coincide **exatamente** com a árvore do commit
   que registou o overlay da migração. Usar comparação de entradas/blobs/modos,
   sem criar uma árvore no índice real como diagnóstico. Havendo diferença,
   parar antes da transição.
5. Fazer checkout nativo, sem force, desse commit de migração em detached HEAD.
   O Git reconhece o conteúdo staged já registado. Confirmar que o checkout ficou
   limpo nos caminhos versionados. Uma edição unstaged concorrente é preservada
   pelo Git e bloqueia o passo seguinte; não a descartar.
6. Criar no canónico uma branch de utilização diferente de `ux/daily-management`,
   apontando ao commit final revisto. A branch UX continua ocupada pela sua
   worktree e não deve ser arrancada de lá. Checkout normal, sem sobrescrever
   ficheiros pessoais/untracked. Guardar commit/branch anterior para recuperação.
7. Preparar/verificar `ui --setup` **nesse checkout**, com os locks/hashes das
   dependências. Só ambientes `.venv`/scanners do projeto; sem pip global/user,
   alterações de serviços ou troca do registo global.
8. Validar de `/tmp`: resumo identifica checkout, branch/ref e registo corretos;
   TUI abre e pesquisa; doctor e análise selecionada apenas de leitura mostram
   cobertura/indisponibilidades. Verificar prontidão dos controlos Git sem criar
   um commit de demonstração. Rever novamente o trabalho preservado.

Os identificadores reais dos commits finais só existem após os commits
autorizados. Não executar placeholders, copiar hashes de fixtures nem apontar
para uma revisão presumida. Preparações DNF antigas continuam sujeitas à guarda
de código/estado; uma mudança do motor pode exigir preparação/revisão nova.

## Recuperação e evidência

Se o setup/smoke falhar, preservar a worktree e diagnóstico. Voltar por checkout
nativo ao commit da migração validada, depois de guardar/rever qualquer nova
proposta. O registo global mantém-se canónico durante toda a operação. A CLI
técnica dessa versão continua disponível; não remover os ambientes anteriores
nem alterar configurações instaladas para «desfazer» uma atualização de código.

`test_experience_checkout_adoption.py` ensaia a transição com Git real em
repositórios/worktrees temporários. Confirma que o overlay exatamente registado
passa a limpo, a release pode usar outra branch, ficheiros pessoais e worktree UX
são preservados, o checkout anterior é recuperável e uma edição concorrente não
é apagada. São objetos Git sintéticos; não commits reais desta tarefa. O ensaio
prova comportamento Git, não que a adoção canónica já aconteceu.

## Execução nesta estação — 25-10-2026

O procedimento foi executado: migração assinada `468c767`, publicação inicial
`862cb61` na [PR #23](https://github.com/PedroMglo/sysworkspace/pull/23), checkout
normal para `delivery/daily-management-20261025` no canónico e setup local.
O registo global permaneceu canónico. A navegação, consultas e diagnósticos
selecionados foram validados de `/tmp`, sem aplicar grupos do Fedora.

O [registo de execução](reviews/2026-10-25-ux-adoption.md) contém evidência,
limites e recuperação. Para repetir a transição noutra revisão, renovar todo o
preflight; esta execução não autoriza substituir alterações futuras.
