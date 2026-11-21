# PIF — contexto permanente de extração e ingestão

## Intenção e fonte autoritativa

O proprietário definiu a Personal Ingestion Framework como framework para
extração de conteúdos/dados, ingestão, transformação e indexação nas tarefas
quotidianas. Usar o motor e contratos reais, não scripts de extração paralelos.
A leitura de código/instruções, desenvolvimento e testes de engenharia não é
por si uma ingestão documental: rg/cat e ferramentas normais de projeto mantêm
esse âmbito.

Repositório atual: @HOME@/_projects/personal-ingestion-framework-v0.2
(remoto PedroMglo/PIF). Começar por README.md, docs/DAILY_WORKFLOWS.md,
docs/RUNTIME_HANDOFF_CURRENT.md e docs/FILE_DISCOVERY.md. Confirmar a release realmente
ativa e as capabilities; a versão do checkout não prova deployment. O estado
operacional é documentado no próprio repositório e nos recibos do owner.

`main` é a árvore operacional: release aprovada, contratos, deploy/manutenção e
guias essenciais. Código de desenvolvimento, testes do framework, laboratórios
e histórico pertencem a `develop`, num worktree separado; não os acrescentar
a main. As tags ligam os artefactos ao fonte CI validado; o recibo de produção
identifica a projeção operacional efetivamente instalada.

## Reutilização e operação

Consultar pif inventory pelo principal/projeto correto antes de criar recursos.
Reutilizar conexões registadas, processors pinned namespace.name@SemVer e
pipelines genéricas por contrato/destino. Usar pipeline efémera para operação
pontual quando apropriado e registar só o que é recorrente/reutilizável. Não
criar uma pipeline por ficheiro ou um engine/registry/worker em cada consumidor.

CLI, SDK Python e API versionada são entradas do mesmo motor. Consumers mantêm
os seus schemas, constraints, migrações, regras de domínio e interfaces de
consulta. PIF não é IAM, OCR ou API RAG. A extração de um formato exige parser ou
processor compatível: poder ler os bytes não garante que o formato é suportado.
A deteção de pastas exige raiz/marcador/filtros/mount readonly explicitamente
configurados; não percorrer drives ou o HOME indiscriminadamente.

Credenciais são da identidade de serviço autorizada, por referência privada.
Não reutilizar tokens demo/QA noutra instância, ler cofre/control credentials
para um consumidor ou enviar DSNs, passwords, hosts arbitrários e código no
body de um run. API remota só usa conexões/plugins previamente aprovados.
Nenhum scope é herdado do operador. Não criar MCP SQL genérico.

## Falhas e necessidades: issues, sem desenvolvimento do framework pelos agentes

Agentes que consomem a PIF não desenvolvem/corrigem a própria framework. A
manutenção e implementação dessas funcionalidades ficam com o proprietário.
Não editar o repositório PIF/core/SDK/conectores/built-ins/registry/hooks/runtime,
não fazer forks/PRs de correção, publicar releases ou alterar o deployment para
contornar uma necessidade de extração. Um pedido para usar a PIF não é um pedido
para a desenvolver. Não instalar dependências durante jobs de produção.

Consultar documentação/contratos/release ativa e issues existentes. Se houver
falha, melhoria ou feature necessária, abrir issue em https://github.com/PedroMglo/PIF
usando o acesso GitHub autorizado. Se já existir, acrescentar a nova evidência
sanitizada em vez de duplicar. O objetivo é permitir ao proprietário reproduzir,
priorizar e desenvolver a solução, não aplicar uma correção automática pelo agente.

Incluir o máximo de detalhe útil, sem segredos ou dados pessoais:

- Título e classificação bug/feature, resumo, objetivo e impacto na tarefa.
- Versões/hashes realmente ativos: core, SDK, imagem, processors e interfaces
  relevantes. Ambiente dev/QA/prod, OS e dependências pertinentes, sem dump de env.
- Pré-condições, passos/comandos exatos com parâmetros sintéticos e exemplo mínimo
  de conexão/pipeline/schema, substituindo DSNs/tokens/hosts/paths privados por
  placeholders. Reutilizar provas existentes e não repetir baterias já aceites.
- Resultado esperado pelo contrato e resultado observado: estado, código de
  erro, contagens/métricas, frequência e sequência temporal sanitizada.
- Evidência sanitizada suficiente, origem da prova, testes feitos/NOT_RUN e limites
  do diagnóstico. Não atribuir ao core defeitos do consumer/qualidade semântica
  sem demonstrar essa fronteira; marcar suspeitas e inferências explicitamente.
- Critérios de aceitação verificáveis e, se útil, proposta conceitual, alternativas
  e riscos. Não implementar a proposta no framework como parte do reporte.

Nunca publicar documentos, OCR, prompts/model outputs privados, passwords,
DSNs reais, bearer tokens, chaves TLS, owner IDs ou logs/snapshots integrais.
Preferir fixtures sintéticas; manter detalhes sensíveis no canal privado aprovado.
Não executar novos testes/capturas de produção só para enriquecer a issue. Se não
for possível publicar por falta de acesso, guardar o rascunho sanitizado no
workspace consumidor e reportar o impedimento; não inventar URL/número de issue.

A utilização da plataforma continua permitida aos agentes: criar/versionar/
validar/registar/executar pipelines, inclusive efémeras, com conexões e capacidades
já aprovadas e os scopes necessários. Podem preparar processors do próprio projeto
pelos contratos existentes quando a tarefa o autoriza; publicação/aprovação/deploy
desses artefactos seguem a autoridade concedida. Usar o registry oficial não é
alterar o código ou as políticas do registry/framework.

Novas connections/conexões de origem/destino ou conectores novos devem constar
numa issue para o proprietário, mesmo quando a proposta de conexão usa um driver
existente. O agente pode descrever o contrato pretendido, com placeholders e
sem segredos; não registar/ativar a nova conexão ou montar uma nova drive como
parte de uma extração. Pode usar/testar/listar as conexões existentes autorizadas.
Não alargar scopes, mexer no core/SDK/built-ins/registry/hooks/runtime, limites ou
deployment da plataforma. Enquanto faltar essa capacidade/conexão, explicitar
o bloqueio e continuar as partes independentes, sem contorno ad hoc silencioso.

## Ambientes e autoridade

Dev/testes/experiências usam o ambiente PIF dev isolado, com control, registry,
workers, estado e credenciais próprios. Não usar o control central de produção
como laboratório nem adotar dados QA como reais. GPU/runtime externo continuam
do seu owner e podem precisar de coordenação, mesmo com workers separados.

Produção usa release/imagem por hash e plano de promoção/rollback revisto, com
admissão/drenagem/checkpoint/retoma pelos hooks oficiais. Respeitar autorizações
vigentes e scopes; esta preferência não autoriza por si DDL/GRANT, alterações
host/rede, dados privados, novos serviços pagos, publicação Git ou mudanças em
projetos terceiros. Mudanças persistentes do anfitrião/configuração global são
registadas em sysworkspace; código/ambiente PIF permanece no projeto.

## Persistência desta preferência

Fonte: domains/automation/home/.codex/{AGENTS.md,context/pif.md} e manifesto HOME
em @HOME@/sysworkspace. Não exportar .codex inteiro ou ficheiros autenticados.
O AGENTS.md global manda ler este contexto; sessões já abertas devem lê-lo
explicitamente, porque não recebem automaticamente os bytes novos.
