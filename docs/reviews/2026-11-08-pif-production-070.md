# Promoção PIF 0.7.0 — revisão de integração, 08-11-2026

Âmbito autorizado pelo proprietário: política de budgets/checkpoints, validação
integral do PDF83p e promoção central P1/P2/P3. Commits/tags/push dos projetos
continuam suspensos. O registo assinado em sysworkspace abrange apenas a
integração do anfitrião; não publica a PIF ou altera projetos consumidores.

## Plano e artefactos

Plano privado PIF `.pif/production/releases/core070/plan-recovery.json`:
SHA256 `5dd82ef1e0b4280eb3f3c3238040d527cf875f6e218673b7ec77ec2597dfb0b3`.
Preserva os planos anteriores, substituindo a alegação de primeira tentativa
física por recuperação manual explicitamente auditada após suspensão do host.

- Core0.7.0 wheel: `e0bbed9ac4dbeda2c1654946ac5efb23c8843ec433d15ef476c7dcd5575fa398`.
- Wheel0.3.4, inalterado (SHA256): `56ce4af7894726dc3c7279b6488a857b84946944a2452e15826bdba8c6ee5f1f`.
- Imagem: `88ad9d202df504e9a8ea07508989fde2ee6977bb17b5a8130a89d43b0f2274db`.
- Quadlet do serviço HTTP: `674ede42a3280bbe676a3dc39dd0a412e93f0eecb11d67cb7022e070d1d88379`.
- Worker Quadlet candidato: `9abf5cf5dcbe0216a6b030ef3c900a23414b1409199d16778607ae893bc9be6d`.

## Delta host delimitado

Trocar conjuntamente a imagem de pif-api/pif-worker pelas fontes Quadlet já
geridas pelo projeto. Worker recebe PIF_INFERENCE_LOCK_DIR=/run/pif-inference e
mount rw,z do diretório privado `.pif/inference-admission`, apenas locks/guardas.
Dev e produção conservam control, registry, datasets, roles e credenciais próprios.
Não alterar symlinks alheios, VPN, firewall, Tailscale Serve/grants, portas,
autenticação, globalOllama, GPU, configurações de energia ou serviços Knowledge.
PostgreSQL e tailnet não reiniciam. Schema7, sem DDL/migrações.

## Gates antes da troca

1. O mesmo run autorizado termina succeeded, auditoria oficial completa/selada,
   83p/144janelas e nove destinos confirmados pelo owner Knowledge. Registar a
   interrupção e preservação88/decisão de custo de um pedido incerto; o contador
   attempt1 recuperado não apaga o histórico físico.
2. Coordenar pausa do reconciler consumidor; usar lock/lease oficiais de
   manutenção, fechar admissão, drenar runs/SQL e parar somente API/worker.
3. Criar um checkpoint fresco com o runtime ativo0.6.0. Fornecer referência/hash
   para cifra/cópia pelo owner competente; exigir ACK antes da troca. Não ler a
   chave Knowledge, repetir backups históricos ou adotar um ACK antigo.
4. Verificar hashes anteriores do plano, runtime/imagem novos e este commit
   assinado. Guardar preimagens de fontes/metadata no projeto. Atualizar os
   metadados das quatro credenciais atuais preservando bearer, scopes e refs.
5. Desativar execução QA antiga central, conservando histórico/audit/dados; não
   promover dados QA. Configurações novas de provider exigem refs imutáveis
   distintas e handoff específico; a troca de imagem não muda refs existentes.

## Aplicação, verificação e recuperação

Manter a manutenção quiescida e o lock oficial durante substituição atómica das
fontes, atualização coerente de preview/deployment e daemon-reload. Retomar por
CLI oficial com o mesmo owner. Confirmar imagens realmente ativas, health,
HTTPS privado e scopes dos clientes existentes por operações readonly, sem
novo piloto sintético ou inferência. Produção só é declarada promovida após
estas verificações. Entregar hashes reais ao consumidor e atualizar a evidência.

Antes de admitir trabalho novo, falha permite repor preimagens e metadados,
daemon-reload e retoma da versão anterior, conservando o checkpoint. Depois de
admitir jobs0.7, não executar esse estado num worker0.6 nem fazer restore global
cego: fechar admissão, drenar e rever recuperação/destinos. Checkpoint não é
transação distribuída; efeitos consumidores conservam recibos/reconciliação.

## Provas reutilizadas e limites

Wheel instalado:19casos/8,11s, incluindo API/SDK, checkpoints, cancelamento e
restauro PostgreSQL descartável. Operador DEV:13casos/0,74s. Recuperador local:
5casos/0,23s. Packaging readonly/networknone e build context quatro ficheiros
passaram. Não repetir P2, modelos ou baterias históricas para esta revisão.

Scanner local:11CVEsHIGH distintos/47ocorrências,0CRITICAL,0PythonHIGH. Mantém
achados da candidata0.6.2; os dois SQLite adicionais não têm percurso no control
PostgreSQL sem uploadsSQLite/FTS/changesets. **Não é scan limpo.** API privada,
autenticação, containers rootless/readonly e limites permanecem. Não alegar
aceitação humana nova do risco nem bibliotecas corrigidas que não o estão.

Este documento é revisão condicionada pelos gates, não prova de promoção ou de
sucesso do PDF. A evidência efetiva fica nos recibos sanitizados do projeto.
