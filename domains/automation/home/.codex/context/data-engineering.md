# Engenharia de dados — arquitetura e âmbito

Preferência expressa do proprietário, revista em 13-12-2026. A antiga regra de
usar sempre a Personal Ingestion Framework (PIF) foi revogada. Esta política
substitui instruções anteriores em memórias, handoffs ou branches de projeto
que ainda imponham PIF. Não criar consumidores novos nem reativar a framework.

## Quando aplicar

Usar esta arquitetura para processos de engenharia de dados: pipelines de
ingestão/ETL/ELT, extrações recorrentes ou incrementais, carregamento e estado,
transformação/modelação analítica, qualidade, orquestração e lineage. Migrar os
processos existentes para os componentes aprovados, sem construir uma framework
própria substituta da PIF.

- Airflow 3: único scheduler/orquestrador dos processos de dados; TaskFlow,
  Assets, APIs públicas e providers oficiais antes de componentes próprios.
- dlt OSS: extração, ingestão/carregamento para raw e estado incremental oficial,
  como biblioteca nas tasks; sem daemon ou scheduler paralelo.
- dbt: transformações SQL de negócio, modelos, testes e documentação, com
  adapters/runtimes aprovados; não duplicar o seu motor.
- PostgreSQL: dados e SQL, com fronteiras de raw/modelos/metadados e identidades
  e privilégios explícitos por projeto.
- OpenLineage e Marquez: standard e backend central de lineage real, usando
  integrações oficiais; não criar catálogo ou framework de lineage próprios.
- Airflow-Management: contrato de projeto, autorização administrativa de
  recursos/Connections/Pools, runtimes, catálogo Git por SHA e CI/CD/deployment.

Plataforma em desenvolvimento: https://github.com/PedroMglo/Airflow-Management.
Coordenação da retirada: https://github.com/PedroMglo/Airflow-Management/issues/20.
Consultar o contrato e as capacidades efetivamente aprovadas antes de implementar
ou promover. Um manifesto não concede acessos e uma referência sintética não
prova paridade de produção. Usar apenas os componentes necessários ao projeto.

## Tarefas gerais e operações pontuais

Usar diretamente CLI, APIs, bibliotecas e ferramentas nativas adequadas para:

- criar, listar, comprimir ou extrair ZIP/tar e outros arquivos;
- copiar, mover, pesquisar, ler ou editar ficheiros;
- comandos Linux/shell, diagnóstico/manutenção do sistema e administração;
- builds, testes, programação, Git, documentação e automação pontual;
- conversão, consulta ou tratamento ad hoc de um ficheiro, sem processo de dados
  persistente que justifique orquestração e estado incremental.

Estas operações não exigem PIF nem instalar/acionar Airflow, dlt, dbt, PostgreSQL
ou lineage. Decidir pelo objetivo e ciclo de vida da tarefa, não por palavras
como "extrair", "transformar", "arquivo" ou "dados". Dentro de uma pipeline,
uma task pode chamar zip/unzip/tar ou outra ferramenta normal quando apropriado.

## Fronteiras e migração

Cada consumidor mantém código de negócio, DAGs, fontes dlt, modelos dbt,
requirements/locks, testes, ambientes e dados no seu repositório. O manager gere
a plataforma/deployment; sysworkspace gere apenas alterações do anfitrião.
Não criar cron/timers, filas ou runners de dados paralelos para contornar os
contratos da plataforma.

A retirada deve eliminar a estrutura PIF/legacy obsoleta no Git e localmente,
incluindo dependências de desenvolvimento, deployment, backup e recuperação.
Preservar dados, histórico, secrets e evidências durante a migração; inventário,
paridade, recuperação e decisão concreta antecedem eliminação/revogação. Ver
`@HOME@/.codex/context/pif.md` para coordenação e limites. Não declarar a limpeza
concluída só porque serviços foram parados.
