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
docs/ENVIRONMENTS.md e docs/FILE_DISCOVERY.md. Confirmar a release realmente
ativa e as capabilities; a versão do checkout não prova deployment. O estado
operacional é documentado no próprio repositório e nos recibos do owner.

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

## Aperfeiçoar o framework quando falta capacidade

Perante falha ou necessidade nova, identificar se pertence ao núcleo, conector,
SDK ou processor do domínio; reproduzir o comportamento com fixtures sintéticas
mínimas e corrigir o componente adequado. Criar/extender processor versionado
no projeto consumidor quando a semântica é desse domínio, publicando no registry
central; não acoplar o core PIF a um único consumidor. Seguir o ciclo oficial
init/test/build/publish/approve/deploy e preservar versões imutáveis.

Validar apenas os cenários afetados e reutilizar provas que ainda correspondem
aos mesmos bytes/contratos. Atualizar docs/contratos/runbooks e comunicar limites
reais. Não mascarar falta de capability com mocks, truncagem silenciosa, fallback
cloud/CPU não autorizado ou uma alegação de sucesso sem efeitos confirmados.
Se um bloqueio externo for real, reportar o ponto concreto e continuar as partes
independentes. Não instalar dependências durante jobs de produção.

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
