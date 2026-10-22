# Artefactos RPM manuais revistos

Um RPM observado com from_repo=@commandline não identifica o ficheiro que o
instalou. Uma receita rpm-artifact-review regista um candidato público fixado por
URL, tamanho, SHA-256 e identidade RPM. Não é um requisito de instalação, prova
da origem histórica ou substituição do DNF. applications.json referencia a receita;
o catálogo deriva a relação manual-artifact-candidate sem alterar o gestor do pacote.

## Consultar e verificar

```sh
sysworkspace inspect app:dbeaver --json
sysworkspace inspect observed-package:dbeaver-ce --json
sysworkspace prepare dbeaver --rpm /caminho/absoluto/candidato.rpm --json
sysworkspace prepare dbeaver --rpm /caminho/absoluto/candidato.rpm
```

O preview JSON só mostra o comando, sem ler o RPM. A execução normal não tem
rede: exige o ficheiro explícito, recusa links/pais simbólicos, ficheiros especiais,
tamanho/hash ou identidade diferentes e nunca descarrega o artefacto. Copia apenas
esse ficheiro para um temporário privado e compara os mesmos bytes que o RPM lê.
Consulta o cabeçalho com /usr/bin/rpm, plugins desativados, rc/macros da distribuição,
HOME temporário e ambiente mínimo. O temporário é removido no fim, incluindo falhas.
Não extrai payloads, executa scriptlets, inicia aplicações ou abre perfis privados.
--write é recusado para este modo. --target-home só se aplica aos prefixos da conta.

O checksum publicado e o download HTTPS identificam o candidato revisto. O
verificador não autentica uma assinatura RPM, audita a fonte, testa segurança da
versão ou compara todos os ficheiros instalados. Uma validação concluída não fecha
automaticamente a revisão de intenção, origem histórica ou recuperação do pacote.

## Alterar, instalar e recuperar

Rever uma nova receita em Git, incluindo as fontes primárias e o procedimento da
aplicação; o gate valida o contrato. A receita não usa latest nem atualiza a versão
automaticamente. Obter o RPM pelo URL da receita fora desta CLI e verificar antes
de preparar qualquer transação DNF. Não executar instaladores remotos por pipe.

Uma instalação ou atualização é uma operação DNF separada, com plano revisto,
dependências, scriptlets, espaço e compatibilidade dos dados. Exige a autorização
correspondente e artefacto anterior recuperável. Dry-run/assumeno não prova efeitos
futuros e pode consultar ou escrever caches. Esta etapa não executa essa operação.

Repor uma receita em Git reverte a decisão documental, sem alterar o sistema.
Reverter uma transação RPM exige rever o DNF e conservar o artefacto anterior;
dnf history undo não garante disponibilidade de versões nem recupera dados da
aplicação. Backups e compatibilidade dos dados seguem o procedimento específico.
As receitas não pertencem aos journals HOME/system e não os substituem.
