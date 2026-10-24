# Entradas globais: Antigravity e link externo — 24-10-2026

Duas entradas recebem decisões de preservação manual através do contrato já
existente. Não se acrescenta código de produção, instalador ou versão desejada.
[Antigravity](../../domains/development/ANTIGRAVITY.md) tem candidato opcional;
[tesy-ssd](../../domains/storage/EXTERNAL-ENTRIES.md) conserva apenas o link.

## Evidência e fonte única

O instalador oficial Antigravity foi lido como texto; o seu endpoint público
selecionava 1.4.7. O arquivo de 65681429 bytes passou o SHA512 publicado e recebeu
SHA256 calculado sobre esses mesmos bytes. A revisão manual limitada encontrou
um membro regular de 227840232 bytes. O ELF nativo tem 221286656 bytes e difere
tanto do candidato como da referência histórica 1.4.1. Versão atual, instalador
histórico e causa da diferença continuam desconhecidos. Self-update documentado
não prova uma execução específica desse mecanismo.

O ELF nativo foi copiado privadamente por snapshot, com tamanho/hash verificados,
modo de backup 0600 e metadados selecionados registados separadamente. Nem esse
ficheiro nem o arquivo público entram no Git. Não se executou cliente/instalador,
abriu conta, importou confiança ou alterou hooks, shell, Coucou ou projetos.
A receita histórica permanece byte a byte igual. A nova receita contém os únicos
URL/tamanho/SHA256 autoritativos do candidato; a proveniência google-cli regista-a.

prepare google-cli real passou o arquivo pelo leitor opaco existente: tamanho e
SHA256, sem parsing, extração, execução ou instalação. signature_verified e
historical_origin_proven continuam false. Não se aumentaram limites de arquivos.
O primeiro harness de smoke encontrou JSON multilinha e prefixo do comando;
corrigiu-se apenas a leitura do relatório e repetiu-se a verificação com sucesso.
O programa não falhou ou foi executado como consequência desse erro do harness.

Para tesy-ssd confirmou-se um link da conta e o seu texto literal sob /mnt,
guardado só em JSON privado 0600. O destino não foi seguido, aberto, enumerado
ou executado. Finalidade, criador, consumidores, dados e recuperação funcional
não foram provados. Não se declara uma montagem, um programa ou um writer para
esse destino. Recuperar a referência exige o backup privado e revisão do destino
na máquina de chegada; não é reconstrução do workload.

As duas políticas em capture-policy.json não criam providers, desired ou gestão
HOME. Os recursos permanecem OBSERVED/manager=none. A vista antigravity-native
inclui programa/receitas e mantém .gemini/GEMINI.md no seletor google-cli anterior.
Nenhuma vista nova inclui alvos HOME. Retirar as decisões reabre exatamente estas
duas revisões; nós, relações, histórico e outros contratos conservam-se.

## Validação e entrega

A árvore 788f704d93a6227a26d0425290bb69f645061c51 passou:

- 66 testes existentes dirigidos, sem testes novos que apenas reproduzam dados.
  A expectativa antiga de Agy pendente foi atualizada; um nome sintético não
  selecionado e os controlos de retirada das decisões conservam a verificação
  negativa. Preservação não passa a prova de provider ou integridade.
- 1800 testes nativos em 203,709 s, sem dispensas; 1800 no Fedora isolado em
  145,824 s, com as mesmas 30 dispensas e 35 payloads system construídos.
- check.py, Ruff dos dois testes Python alterados, política/Gitleaks
  índice/histórico/Bandit/Actionlint/Zizmor/ShellCheck pelos gates existentes.
  Benchmark restore mediano 3,0366 s/diff 0,0637 s, dentro do contrato.
- CLI global em /tmp: consulta das duas vistas, preservação do alvo legado e
  preview/revisão real do candidato Antigravity. Não houve publicação de ficheiros.
- Comparação byte a byte de 168 fontes anteriores e verificação do diff completo:
  produção, payloads e files/system/packages/tooling/observações não mudaram.
  As provas VM existentes conservam os seus âmbitos; não se repetiram sem alteração
  do gestor ou payload nem se declarou um novo ensaio de autenticação/workloads.

São 2492 recursos/2257 relações, 253 referências/250 fontes e quinze preservações
manuais de entradas. A fila tem doze revisões brutas/onze sem Coucou: quatro nomes
e sete unidades. Do conjunto original, três têm decisão concluída no âmbito
documentado, duas exclusões atuais do utilizador e onze continuam pendentes.
A condição de commits/push ainda não se verifica; P1/P2 e entrega continuam abertos.

Só documentação de evidência foi atualizada depois da árvore testada. Relatórios
native-entry-preservation-*, antigravity-* e tesy-ssd-* ficam privados em local/.
HEAD permanece 9d9808c. Não houve alteração à configuração ativa, merge, commit
ou push; AI Local/Symbiont continuam ignorados e LinuxToys preservado.
