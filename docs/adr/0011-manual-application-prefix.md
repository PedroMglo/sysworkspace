# ADR 0011 — Preparação de aplicações manuais e ativação HOME

Estado: aceite para implementação; sem aplicação nativa nesta etapa.

## Contexto

Coucou tem um RPM de sistema preservado e versões independentes em prefixos da
conta. A receita antiga descrevia o RPM, mas o launcher ativo já selecionava outro
artefacto. Instalar a aplicação e substituir os lançadores na mesma operação cria
dois escritores para ficheiros que o gestor HOME sabe guardar e recuperar.
O código/build do projeto e os dados privados não pertencem ao sysworkspace.

## Decisão

Reutilizar o instalador restrito já existente, com preparação por omissão. A CLI
delega `prepare coucou --rpm FILE`; o catálogo projeta versão, prefixo, hash e
estado do registo da fonte a partir da receita autoritativa. Não criar um gestor
genérico de pacotes nem adotar uma observação como requisito.

O instalador só publica uma árvore de ficheiros públicos permitidos e um recibo
num prefixo novo, com publicação atómica sem substituição. Repetição verifica
o conteúdo existente; diferenças e destinos concorrentes são conservados e
reportados. A validação usa o artefacto explicitamente fornecido e fixado por hash,
sem executar scriptlets, hooks, app ou serviços. O gestor HOME é o único escritor
dos launchers/helpers declarados e conserva os seus backups/locks/journals.

## Alternativas

- Continuar apenas com instruções manuais deixa o artefacto fora da CLI e mantém
  a ambiguidade entre RPM e prefixo ativo.
- Reinstalar o RPM global sobre o fallback não respeita a instalação independente.
- Fazer o instalador escrever também os launchers duplica o gestor HOME.
- Ansible/chezmoi não trazem vantagem para estes dois alvos já cobertos e não
  devem competir pelo mesmo recurso. Um package manager maduro continua a ser
  preferível para aplicações suportadas pelo respetivo formato/repositório.

## Migração e recuperação

As fontes de launcher/helper entram fisicamente no domínio desktop, com mapeamento
explícito em files.json. Os destinos Linux/XDG, prefixos, RPM e estado privado
permanecem nos caminhos existentes. A migração no Git não aplica nem reinicia a
aplicação. O primeiro plano deteta diferenças e o gestor HOME recupera ativação;
não muda históricos, locks ou backups legados. Prefixos anteriores permanecem
disponíveis; compatibilidade de dados entre versões exige validação separada.

O SHA-256 e recibo permitem verificar os bytes, mas não autenticam uma assinatura
ou provam reconstrução da fonte. Uma revisão de origem em falta permanece pendente,
sem promover o commit base a fonte completa. Uma falha abrupta pode deixar staging
para inspeção; não há limpeza recursiva de prefixos ou dados externos.

## Validação

### Candidatos RPM sem instalação

O contrato rpm-artifact-review acrescenta verificação para RPMs manuais sem usar
o instalador de prefixos. recipes nos domínios development/containers fixam fonte
pública, tamanho/hash e identidade do candidato. prepare delega num verificador
restrito que copia só o RPM explícito para um temporário privado, valida os mesmos
bytes e consulta o cabeçalho com RPM/plugins desativados e configuração da
distribuição. Recusa --write; não cria outro escritor de pacotes, launchers ou dados.

O catálogo relaciona o candidato com a observação do pacote, sem adotar instalação,
fechar origem histórica ou expandir seleção de deployment. APIs de release e
HTTPS/checksum publicados não são uma prova de assinatura RPM ou reconstrução da
fonte. Procedimentos de instalação/downgrade seguem DNF e revisão separada; dados
das aplicações/workloads mantêm backups próprios. [Contrato e exemplos](../../domains/packages/MANUAL-RPM.md).

### Prefixo Coucou

Fixtures verificam extração restrita, plano sem escrita, idempotência, conflito de
destino, falhas antes da publicação e ausência de execução da aplicação. A fixture
VM exercita publicação Linux e apply/rollback de um launcher literal com o gestor
HOME real. Não comprova a integração gráfica ou os dados do Coucou.
