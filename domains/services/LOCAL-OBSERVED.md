# Auxiliares e unidades locais apenas observados

Em 24-10-2026, o utilizador decidiu preservar apenas como estado local observado
as sete entradas abaixo. A decisão vive em observation_preservations do catálogo;
não declara instalação, ficheiros, ativação, relações entre estas entradas ou
responsabilidade de um projeto. Os nomes não provam a finalidade do código.

| Entrada publicada | Tipo e conhecimento disponível |
| --- | --- |
| beszel-agent-start-when-docked | Nome executável observado; origem/finalidade específica não verificadas. |
| cloud-sftp | Nome executável observado; origem/finalidade específica não verificadas. |
| cloud-upload | Nome executável observado; origem/finalidade específica não verificadas. |
| cloud-upload-battery-guard | Nome executável observado; origem/finalidade específica não verificadas. |
| beszel-agent-when-docked.service | Unidade user observada; fragmento, configuração e intenção não adotados. |
| beszel-agent-when-docked.timer | Unidade user observada; calendário e ativação não adotados. |
| cloud-upload-mosaic.service | Unidade user observada; configuração, destinos e dados não adotados. |

## Consultar e interpretar

```sh
sysworkspace inspect binary:cloud-upload --json
sysworkspace paths binary:cloud-upload --json
sysworkspace inspect service:user:cloud-upload-mosaic.service --json
sysworkspace coverage --json
```

inspect mostra observation_preservation_review; coverage separa estas decisões
das exclusões AI Local/Symbiont. Mantêm-se os IDs, classe OBSERVED, observações
datadas e a ausência de gestor declarativo/desired. Os caminhos publicados são
consultáveis; não certificam presença atual. As consultas de leitura explícitas
continuam disponíveis. Nada é apagado, desativado, capturado ou instalado.
Se faltar a captura, os IDs continuam como referências simbólicas de consulta,
com presença desconhecida e sem proveniência publicada fabricada. Referência
explícita não é observação nem declaração de instalação.

Não foram lidos corpos de scripts/unidades, ambientes, credenciais ou destinos
de transferência para tomar esta decisão. Nenhum agente, upload, ligação SFTP ou
timer foi executado. A semelhança dos nomes não passa a dependência ou propriedade.
Os binários não ganham um provider e as unidades continuam com a revisão genérica
de fragmento/ativação incompleta; a decisão do utilizador fecha só a triagem sobre
adoção. Estado local preservado não significa origem conhecida ou backup provado.

## Alteração, validação e recuperação

Para adotar uma entrada no futuro, identificar o responsável e rever consumidores,
configuração publicável, dados/segredos e recuperação. Retirar a decisão dessa
entrada antes de declarar um writer; conflitos bloqueiam o catálogo. Não promover
scripts, configurações ou ambientes de um projeto a requisitos globais.

Retirar a decisão reabre a triagem e não muda a máquina. A validação é do contrato
de metadados, sem certificar o funcionamento das aplicações. Presença, código e
recuperação funcional mantêm-se desconhecidos. O Git não contém backups destas
entradas nem as reconstrói numa instalação limpa: isso exige os meios privados ou
fontes do respetivo responsável, se forem futuramente escolhidas para restauro.

Esta política não cria operações de apply/rollback, journals ou locks. Os gestores
existentes continuam responsáveis pelos recursos que já declaram; uma decisão de
observação não pode ocultar um writer, desired ou exclusão atual contraditórios.
