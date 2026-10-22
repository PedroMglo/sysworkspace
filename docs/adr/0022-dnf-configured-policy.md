# ADR 0022 — Políticas DNF em packages e resolução pela libdnf5

Estado: aceite para consulta/verificação; sem mudança do destino nativo.

## Problema e alternativas

O override declarado 99-config_manager.repo estava fisicamente em networking,
mas cobre exclusões Proton/Terra e NVIDIA/CUDA. O hash do ficheiro não demonstra
qual valor resulta dos defaults, outros drop-ins ou overrides DNF. Reimplementar
a precedência em Python criaria um segundo resolvedor. Dump de configuração
completa também poderia expor URLs autenticados e credenciais.

Manter apenas um índice sobre networking preservaria uma localização enganadora.
Dividir já o destino Linux e remover secções do ficheiro gerado exigiria migração
nativa e recuperação específicas, sem benefício necessário para a consulta.
Adotar Ansible para o mesmo ficheiro acrescentaria um escritor concorrente.

## Decisão

Mover a única fonte, sem alterar bytes, para domains/packages/files/etc/dnf/
repos.override.d/99-config_manager.repo. Atualizar source/domain no manifesto;
manter path, modo, grupo network e todos os históricos. É uma reorganização física
Git por responsabilidade, com deployment Linux preservado, na arquitetura híbrida.
O grupo amplo mantém compatibilidade funcional; a documentação explica o seu
âmbito antes de qualquer aplicação. Não há migração ativa ou aplicação implícita.

Consultar os campos públicos selecionados pela API nativa libdnf5 em Bubblewrap
com sistema só de leitura/rede isolada. Não carregar metadata, plugins ou pacotes,
não chamar transações e não exportar dumps/erros livres. Derivar da fonte existente
os verificadores das duas opções excludepkgs; não duplicar os valores num catálogo.
ConfigParser só valida o subconjunto explícito do ficheiro Git, sem resolver
precedência ou procurar configurações nativas. A libdnf5 conserva essa função.
Listas podem acumular valores ou ser reiniciadas; verificar o subconjunto próprio
e bypass configurado, mantendo padrões adicionais como observação. Uma secção
de override não declara instalação: ausência do repositório exclui a verificação
condicional, enquanto a presença dos repositórios declarados tem recursos próprios.

system permanece o escritor declarativo do ficheiro completo. config-manager é
um editor administrativo alternativo a coordenar, não outro reconciliador. RPM/DNF
conserva os seus inputs vendor; não são copiados para requisitos desejados por
observação. Ausência de ferramentas/sonda e respostas inesperadas são unknown.

## Limites, validação e recuperação

A projeção é configuração sem plugins/ambiente/CLI de uma futura transação;
não é prova de instalação, disponibilidade, confiança GPG ou efeitos em drivers/VPN.
O parser desejado recusa campos/sintaxe não suportados. Os testes devem verificar
isolamento/seleção, privacidade, limites, ausência versus unavailable, derivação
sem duplicação e a precedência usando a biblioteca real com inputs temporários.

O contrato de migração mantém hashes, payloads, destinos e recuperação existentes.
As leituras não criam journals. Uma alteração futura da política usa o gestor
system e exige rever todo o plano network. Uma futura divisão de grupo/destino
deve preservar seleção, backups e journals através de plano de migração próprio.
[Operação](../../domains/packages/POLICY.md).
