# DBeaver Community

Cliente de bases de dados instalado como RPM. A observação publicada regista
@commandline; o RPM nativo identifica DBeaver Corp e a versão observada. Esses
metadados não identificam o ficheiro original. A receita em recipes/dbeaver-rpm.json
regista um candidato oficial da mesma versão, sem declarar intenção de o reinstalar.

`sysworkspace inspect app:dbeaver` localiza a receita; `inspect observed-package:dbeaver-ce`
conserva a observação e a revisão pendente. O DNF/RPM mantém a gestão do pacote.
O sysworkspace não gere ligações, drivers descarregados pela aplicação, credenciais,
workspaces, bases de dados ou dados dos projetos. Não abrir a aplicação durante a auditoria.

Para rever outro candidato, alterar a receita e repetir o [procedimento RPM](../packages/MANUAL-RPM.md).
`prepare dbeaver --rpm FILE` só verifica bytes/cabeçalho; --json só mostra o comando.
Uma atualização precisa de plano DNF e revisão da migração do workspace; conservar
backup privado e o RPM anterior antes de a autorizar. Esta receita não demonstra
recuperação dos dados ou reconstrução da aplicação a partir da fonte.

Fontes primárias: [distribuição e requisitos](https://dbeaver.io/download/),
[release selecionada](https://github.com/dbeaver/dbeaver/releases/tag/26.1.4).
Os valores de versão, hash, URL e tamanho são autoritativos na receita.
