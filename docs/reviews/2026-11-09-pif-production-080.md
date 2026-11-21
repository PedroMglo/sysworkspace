# PIF 0.8.0 — integração de produção, 09-11-2026

Âmbito do proprietário: P1/P2/P3 até produção, intake da pasta Drive já atribuída
e UI privada. A+B+C Paperless receberam aprovação concreta «feito» após pergunta
explícita; o owner Knowledge aplicou apenas a sua política e entregou metadata.
Commits/tags/push PIF continuam suspensos. Este commit só regista a integração
host; não altera Coucou, workstation.py/network.py ou trabalho concorrente.

## Plano e artefactos

Plano privado PIF `.pif/production/releases/core080/plan.json`, SHA256
`e56de39893020affcd46eec118cfd379b69cca15b68bf3c62ecf1d6fde8fa367`.

| Artefacto | SHA-256 |
| --- | --- |
| Core0.8.0 wheel | 02c46dfeacd49f71725ac8093b18062f8c354d1edbbb51abbc2c7bf093d4a0c0 |
| SDK0.3.5 wheel | fedcf3ed481fc73400c76463607199bf4eb8321fd9fee016221c8d1c343a6b11 |
| Imagem | 00e622a7613fb3c8bf656a132d06111944f6087c503625c971f24a358d493f40 |
| Quadlet API | 3c5cc50444ebc8af45806713c02fc3bc90aae8a3a25a1f8e33e7dee2254afce0 |
| Quadlet worker | c3bfa2bb4586448cf2ceafe36601005a3e30c272f75e84232cfcf205f1056235 |
| Operador promote_production.py | 7f21d6cc3e2d227f528fd068671764dc7adc123917604cc3ca2987523a16b8c5 |
| Operador schema read-only | a51c1e6eac5474cb9c067ccf3601812560c2f32a0bedf7a1c202f088929df061 |
| Candidato issuer adicional/UI | d04356ea82d67bdf50ae0524271fd4008e32d1684c5068bd759eed4a839c4c5d |
| Unit issuer com runtime0.8 | 3d94f42280f38294198b60b62014a8a36feed42560361aee6f29c5d4c6ddc02f |
| Service intake Drive | 4e71e2b1684f6a6f7e8a82f9cede8a7629c414d9f3113f0477794fab6f425f42 |
| Timer intake Drive | f66b20e91fa61c06fe1a7bd94b5d56e4f49a4549c8f5dda66e058349b1c7ead2 |

## Delta host limitado

Trocar API+worker conjuntamente pela imagem exata. Mantêm UID10001/rootless,
caps removidas/NNP/read-only, limites existentes, controlo5432/mTLS e estado
próprios. Sem restart PostgreSQL, mudanças VPN/firewall/Tailscale Serve/grants,
Funnel, GPU/Ollama, portas ou serviços Knowledge.

API recebe config UI RO, quatro identidades UI próprias de home/personal e duas
archive por diretórios de role RO, mais diretório de intents UI RW. Password
separada só tem hash scrypt na config; valor claro não é montado. A autenticação
tailnet existente e scopes/Bearer mantêm-se. Credenciais nunca vão ao browser.
Worker recebe só diretório Google próprio RO e envfile do publisher mínimo;
não recebe tokens UI. Google/publisher não vão a Paperless/Knowledge/API.

O issuer suporta adicionar perfis sem reinscrever/apagar os quatro atuais e
namespaces UI próprios, mantendo scopes, sete dias, renovação dois dias antes e
grace900s. Instalar o candidato apenas sob lock/manutenção, preservando a fonte
anterior. Atualizar a própria unit para o runtime0.8 sem alterar o timer5min.
Nenhuma credencial atual é reemitida pela troca; novos UI/archive são separados.
Entregar novo SHA do issuer ao consumidor. Helpers backup/maintenance pinados
permanecem byte a byte iguais.

O novo timer Drive fica desativado até primeira recolha manual/auditoria aceite.
Depois verificar/instalar apenas dois symlinks próprios e ativar timer10min com
jitter30s. Timer e UI partilham o mesmo intent nativo/intervalo de chave60s,
impedindo produtores paralelos de acumularem runs. Um trabalho ativo é observado;
falha/UNKNOWN pausa e exige reconciliação, sem POST cego. Não há outro engine.

## Gates e sequência

1. DEV0.8 já ativo pela review a386822; Atlas dev adotado007 sob lock/checkpoint,
   role runtime mínima e sem acesso ao histórico Atlas. Public schema coincide
   byte a byte com referência b83f7223…a56e4. Não repetir modelos/PDF/P2.
2. Conferir o recibo Paperless real e quatro grants/IDs da produção, preservar
   originais e ausência de opt-in. Não copiar IDs QA nem conceder admin à PIF.
3. Owner Knowledge pausa apenas o reconciler e mantém o seu lock. Pelo hook
   oficial PIF fechar API, drenar sem matar SQL/GPU, parar worker, checkpoint
   fresco e referência/hash para cifra/offsite pelo owner competente. Exigir ACK
   novo do mesmo owner antes de substituir fontes; não aceitar capturas históricas.
4. Revalidar estrutura/recibos no controlo quiescido. Adotar007 por Atlas usando
   migrator apenas ingestion_control: cria o seu histórico, não repete DDL001–007,
   não altera tabelas curated/roles/bases externas. Runtime não recebe grants
   sobre histórico Atlas. Nenhum init/migração no arranque dos containers.
5. Guardar preimagens de fontes/descritores/issuer. Aplicar o plano por hash,
   rebind só metadata das quatro roles existentes, preservar bearers/scopes/refs;
   daemon-reload e retoma oficial do mesmo owner. Conferir ambas as imagens,
   HTTPS privado, negações e clientes existentes sem repetir inferência.
6. Registar conexões/pipeline archive revistos e identidades próprias mínimas;
   validar UI real e health de conexão. Entregar handoff ativo para o owner
   Knowledge conferir bindings e retomar só o seu controller original.
7. Fazer UMA recolha real da raiz já aprovada, com task/root/hash/ACL/recibos e
   auditoria completa; formatos MP4 ficam deferred explícitos, sem falsa alegação
   de OCR/Knowledge. Só ativar recorrência após confirmação do primeiro run.

## Recuperação e risco residual

Antes de admitir trabalho novo: quiesce, zero jobs/SQL, restaurar exclusivamente
preimagens/dados metadata deste plano e retomar0.7. Histórico Atlas pode permanecer,
sem grants runtime. Depois de efeitos archive0.8, não executar esse estado num
core antigo ou restaurar cegamente o controlo: preservar outbox/raízes Paperless,
fechar admissão, reconciliar tarefas UNKNOWN e usar core0.8/backup8. O checkpoint
pré-troca não é transação distribuída nem apaga efeitos no Paperless.

Scan final com base Trivy09-11 atualizada19:13UTC:11CVEsHIGH/47ocorrências,
0CRITICAL/0PythonHIGH; auditoria lock96dependências/0vulneráveis. Não é scan limpo
ou waiver global. Mantêm as condições util-linux/ACL/ncurses/SQLite/homed/Perl
documentadas no projeto SECURITY_REVIEW_0_8, sem percursos privilegiados expostos
e sem bibliotecas host substituídas. Não ocultar achados ou importar sid.

Provas:593offline e instalação limpa já passados, quatro testes do operador
de promoção, seis do issuer incluindo adição/UI/rotação e preservação de roles.
Quadlet generator dryrun exit0 nas fontes novas. Apenas checks do deployment/
mudanças; sem nova bateria histórica, inferência, source content no assistente ou
QA convertido em produção. Outros caminhos DDL/dlt ainda têm revisão própria;
esta promoção não anuncia a conversão global Atlas terminada.
