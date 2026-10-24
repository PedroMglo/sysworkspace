# SSD opcional: autoridade manual na consulta da unidade — 24-10-2026

O componente optional-ssd já documentava administração manual e três templates,
mas inspect da unidade continuava sem autoridades de fonte/ativação. A relação
explícita unit-manual-preservation-authority, em manifests/catalog.json, resolve
essa lacuna. Reutiliza service_authorities, os contratos e os mapeamentos existentes;
não acrescenta um gestor ou parser udev. [Contrato e procedimentos](../../domains/storage/OPTIONAL-SSD.md#autoridade-manual-consultável--24-10-2026).

## Resultado

inspect service:system:sdisk-ssd-ext-attach.service identifica manual-native,
preserve-local, origem histórica desconhecida aceite, preparação de candidatos
privados e recuperação manual ainda não provada. configuration.base_fragment e
activation.policy_authority são autoridades administrativas; deployment_origin
continua not-declared, activation.declared vazio e activation_intent not-declared.
O recurso mantém manager=none, OBSERVED, declarative=false e ausência de desired.

paths da unidade mostra os três templates em reconstruction_sources, com
authority, procedimento, source/target, classificação MANUAL, deployment=false e
native_path_verified=false. resources e catalog.members não ganham destinos.
O componente conserva três referências sem duplicações; filtros usam o domínio
da fonte. A consulta não chama Ansible, systemd, udev, mount ou o helper.

A projeção requer decisão confirmada, scope/effective e política fechados,
componente externo com procedimento e mapeamento exato do fragmento. Recusa
autoridades duplicadas, writer de fragmento/máscara/ativação, autoridade
concorrente, provider RPM observado ou saída gerada. Relações inferidas não são
projetadas como autoridade. Retirar a relação conserva os templates e reabre a
revisão; templates isolados não bastam. Sem observação, a administração explícita
é consultável, com presença e runtime desconhecidos.

O catálogo tem 2471 recursos/2210 relações: uma relação administrativa nova,
sem novos recursos, fontes desejadas ou requisitos. Há 33 revisões reportadas/32
após excluir Coucou: dois pacotes, dez unidades e vinte nomes executáveis.
O contador manual_native_preservation distingue este caso da ativação declarada.
Isto não fecha configuração efetiva, parâmetros privados, efeitos dos eventos,
consumidores, dados ou recuperação nativa. P1/P2 e entrega continuam abertos.

## Leitura nativa e validação

Uma consulta de cinco propriedades systemd, sem corpo/ambiente/UUID ou ação de
serviço, reportou loaded, inactive, static, NeedDaemonReload=no e coincidência
do FragmentPath com o destino convencional. Não se recolheram corpos de configuração,
dispararam eventos ou operaram montagens; isso não prova bytes carregados, labels,
ownership, execução, política de eventos ou intenção desejada. Evidência privada:
local/ssd-manual-authority-native-metadata.json.

A árvore 6d1a38ef53ee24fa153b145ddfa35ea4b0b835a3 passou:

- 41 testes dirigidos: oito novos da autoridade manual, cinco da receita Ansible,
  oito de autoridades externas, treze de contratos e sete de paths. Incluem
  ausência de observações, validação pelo catálogo, conflitos, inferência,
  referências sem deployment, filtros, seleção e reabertura sem contrato.
- A fixture anterior de templates isolados retira agora explicitamente a nova
  decisão para manter o mesmo teste: referências não atribuem autoridade nem
  mudam a triagem por si próprias. Um novo teste exige erro quando a decisão
  permanece mas o fragmento referenciado desaparece; nenhum teste foi desativado.
- Suite nativa: 1702 testes em 165,473 s, sem dispensas. Fedora 44 isolado:
  1702 testes em 122,464 s, com as mesmas 30 dispensas; restauro HOME,
  idempotência, rollback e construção de 34 payloads sem aplicação system.
- check.py, Ruff, política, Gitleaks do índice/histórico, Bandit, Actionlint,
  Zizmor e ShellCheck pelos gates existentes. Benchmark: restauro mediano
  2,3794 s e diff mediano 0,0635 s, dentro do contrato.
- CLI global, chamada de /tmp com SYSWORKSPACE_REPO explícito: confirmou as três
  referências e a decisão, sem desired ou ativação declarada.

## Compatibilidade e recuperação

Os campos JSON são aditivos. O leitor da árvore anterior
ae0b7faedae88dd30c894df8063fef56bdac7d8f foi importado num diretório temporário,
contra os manifestos atuais e com subprocessos nativos proibidos: conservou a
relação no grafo sem atribuir autoridade, deixou a revisão aberta e preservou
seleção/declarações. Não certifica todos os leitores históricos. Não mudou o schema das
observações, os planos, payloads, journals, locks ou caminhos de recuperação.
Reverter código/metadados/documentação retira a consulta, sem ação nativa a
desfazer. A recuperação da integração real continua manual e exige o procedimento
storage, backups e parâmetros privados; um template não recupera dados ou mounts.

Depois da árvore testada acrescentaram-se apenas este relatório e a entrada de
validação. Os logs manual-service-authority-* permanecem em local/. Não houve
alterações persistentes no Fedora, commits ou publicação; HEAD permanece 9d9808c.
