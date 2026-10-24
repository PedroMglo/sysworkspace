# Preservação dos inputs autostart vendor — 24-10-2026

Etapa P1 de [DELIVERY](../DELIVERY.md). A decisão generated_inputs em
capture-policy.json preserva inputs públicos associados a RPMs; os nomes, paths,
providers e datas continuam na observação existente. O
[contrato do domínio](../../domains/services/PROVENANCE.md#preservação-dos-inputs-vendor--24-10-2026)
explica consulta, alteração, validação, recuperação e limites.

## Resultado

Onze outputs autostart têm agora generated_input_preservation_review consultável.
A projeção exige política explícita, metadados completos/sem reload assinalado na
captura, input público e associação RPM, um único generator XDG documentado e
associado a RPM. Target declarativo lexical sobreposto bloqueia esta projeção;
links/aliases físicos atuais continuam não verificados. Não se inventou uma
segunda lista de aplicações ou um writer para os outputs.

As unidades mantêm DYNAMIC, manager=none, declarative=false e ausência de desired.
As suas listas activation.declared continuam vazias; não se acrescentam requisitos
ou pedidos de ativação a partir da captura. Overrides/condições/estado atual e
aplicações conservam o seu âmbito. Políticas literais HOME, seed privado,
fstab/zram/SSH e autoridades de outras unidades não são transferidos para esta regra.

Restam **48 registos reportados/47 para triagem**: quatro pacotes, 19 unidades,
24 nomes executáveis e Coucou excluído. O catálogo mantém 2467 recursos/2204
relações, 62 decisões RPM, 28 associações de executáveis e 11 revisões de
autoridades declaradas. As contagens não provam configuração integral do Fedora.

## Validação e compatibilidade

A árvore **07dc3060c819a0c5ab1a38b9a1b59a69eef81110** passou 1652 testes nativos
em 152,633 s, sem skips, e 1652 no Fedora isolado em 108,107 s, com 30 skips
previstos. Passaram check.py, Ruff, Gitleaks índice/histórico, Bandit, Actionlint,
Zizmor e ShellCheck. Benchmark de três amostras: restauro 2,3952 s; diff 0,0643 s.
Não foram alterados limites ou controlos CI. Foram verificados 1110 paths Markdown
inline existentes, sem validar anchors/links externos.

Os seis testes novos cobrem ausência/perda da decisão/evidência, inputs privados,
metadados incompletos, generator desconhecido, writer declarativo sobreposto,
policy inválida antes do inventário nativo e preservação das outras políticas.
Sem decisão, a fila reabre sem mudar IDs/relações ou instalações desejadas.
Constantes/aliases públicos de paths preservam a API do adaptador anterior;
o novo bloco é opcional em schema=1. Não mudou o schema das observações, a data
da captura ou o formato de journals/locks e não se iniciou generator/aplicação.

A consulta documentada de Geoclue confirmou a projeção da observação de 21-10,
com desired_activation=not-declared e effective=false; não foi apresentada como
uma leitura atual do input. As leituras nativas anteriores permanecem com os seus
âmbitos e datas. Relatórios privados vendor-autostart-preservation-* em local/.
Depois da árvore testada acrescentou-se apenas documentação. P1/P2, política PAM,
remoção LinuxToys adiada e entrega continuam pendentes. Commits/push continuam
suspensos e HEAD permanece 9d9808c. Não houve alterações persistentes no anfitrião.
