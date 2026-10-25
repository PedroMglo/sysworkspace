# ADR 0032 — Intenção de aplicações e seleção RPM exata

Estado: implementada parcialmente na continuação UX; não publicada/adotada.

## Problema

Descobrir um RPM instalado não demonstra que seja requisito permanente.
O seletor histórico de grupos acrescenta grupos por omissão e o inventário
`installed` não é uma declaração explícita de versão desejada. Usá-los diretamente
num botão para uma aplicação podia ampliar a operação ou promover observações.

## Decisão

Preservar o gestor `packages.py` e o comportamento dos comandos existentes.
Acrescentar seleção `--package NOME`, incompatível com grupos/`--todos`, que
seleciona apenas RPM declarados, sem grupos por omissão nem preparação de
repositórios/chaves. Exige origens já configuradas. Continua um preview de argv,
com resolução e confirmação finais pelo DNF; não é um plano avaliado da UI.

O objeto opcional `requirements` em `manifests/packages.json` guarda apenas
intenção autoritativa, indexada pelo mesmo nome RPM dos grupos:

```json
{"requirements": {"example": {
  "version_policy": "exact",
  "evra": "0:1.2-3.fc44.x86_64",
  "purpose": "Finalidade revista pelo utilizador"
}}}
```

`follow-repositories` não contém `evra`. Um requisito `exact` prevalece sobre
o snapshot observado mesmo em `--locked`. O comportamento histórico de
`--locked` mantém-se quando não há requisito exato. Captura não cria nem altera
esta intenção. O catálogo deriva o requisito deste manifesto; não há cópia em
Ansible, no inventário ou num segundo ficheiro de aplicações.

A API partilhada CLI/TUI exige uma intenção: experiência, projeto ou permanente.
As duas primeiras não criam requisitos nem sondam ambientes de projetos.
Para adoção permanente, cruzar consultas RPM e DNF cache-only, limitadas a um
nome exato. Origem DNF não prova o instalador histórico nem disponibilidade futura.
O grupo tem de existir; preservar receitas manuais e pré-requisitos da distribuição.
Não adotar manifesto com propostas locais/staged pendentes.

Mostrar patch integral, efeitos, exclusões, versão e recuperação antes de
publicar. Token inclui intenção, manifesto, referência, índice e observação.
Revalidar sob o lock de fontes/HOME existente e imediatamente antes da publicação
atómica. Não alterar instalação, índice ou outros manifestos. O estado é
“requisito no checkout; Git pendente”, até assinatura verificada.

O commit usa o executor e guard nativos da ADR 0031. A revisão aceita apenas
o delta de uma aplicação no manifesto; outros deltas exigem conciliação.
Preservar o índice alheio, hooks e assinatura. Sem push automático.

## Limites e continuação

Adoção e instalação são operações distintas. Ainda falta o percurso de
instalação guiada com origens/dependências avaliadas e revalidadas antes de
execução. Não raspar a saída humana do DNF nem chamar ao argv uma simulação.
`libdnf5` oferece resolução estruturada; a sonda exploratória desta estação,
isolada com filesystem de leitura e sem rede, não conseguiu carregar metadados
disponíveis em cache. Isso é “não verificado”, não ausência de candidatos.

Não há rollback universal de DNF ou remoções automáticas. Reverter um requisito
Git não desinstala software. Uma versão exata pode deixar de estar disponível.

Referências: [API oficial de resolução DNF5](https://dnf5.readthedocs.io/en/latest/tutorial/api-changes/transaction.html),
[versionamento focado](0031-focused-native-versioning.md).
