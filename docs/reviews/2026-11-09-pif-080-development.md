# PIF 0.8.0 — integração DEV, 09-11-2026

Autorização do proprietário: implementação e promoção necessárias P1/P2/P3,
com separação dev/produção. Este registo é apenas integração do anfitrião:
commits/tags/push dos projetos continuam suspensos. Não alterar trabalho Coucou,
workstation.py/network.py, reviews alheias, rede/VPN/Serve/grants, GPU/Ollama ou
serviços Knowledge. Sem merge/push deste registo por inferência.

## Plano concreto

Plano privado do owner PIF `.pif/development/upgrades/0.8.0/plan.json`:
SHA256 `0b4c4593cdc434c3bd58864442774278592146798f01ecbb29d97960c45a9389`.

- Core0.8.0: `02c46dfeacd49f71725ac8093b18062f8c354d1edbbb51abbc2c7bf093d4a0c0`.
- SDK0.3.5: `fedcf3ed481fc73400c76463607199bf4eb8321fd9fee016221c8d1c343a6b11`.
- Imagem: `00e622a7613fb3c8bf656a132d06111944f6087c503625c971f24a358d493f40`.

Trocar conjuntamente apenas pif-dev-api e pif-dev-worker. Mantêm instância,
endpoint loopback8766, controlo55433, roles/credenciais/storage próprios, limites,
mounts e locks de admissão GPU. PostgreSQL dev e scratch não reiniciam; não
admitir jobs/IA como parte da troca. Produção0.7.0 permanece inalterada, sem
montar credenciais Google ou publisher de produção no dev.

Operador `scripts/upgrade_development.py apply` exige explicitamente este path
de review no commit assinado e o hash exato do plano. Não reescrever uma review
antiga para autorizar uma nova instalação. Guards recusam fontes/metadata
concorrentes, pendências e assinaturas inválidas. Fechar API e conferir de novo
antes de parar worker; preservar trabalho admitido e falhar fechado.

Guardar preimagens, substituir fontes próprias atomicamente, daemon-reload,
start da dupla e verificar readiness/imagens. Falha com zero pendências restaura
somente preimagens e descritores deste plano; nunca matar jobs para rollback.
Crash/estado incerto exige journal e recuperação explícita, sem apagar locks.

## Atlas, produção e segurança

A candidata usa Atlas como entrada do DDL do controlo. Nesta integração **não
aplicar DDL/adotar a base**, nem executar init no arranque. Verificação metadata
read-only do controlo dev e produção coincidiu com a referência limpa e não
encontrou funções/triggers/tipos/policies/rules adicionais. Adoção posterior
requer o gate próprio; outros caminhos DDL ainda não estão todos convertidos.

593testes offline, instalação limpa dos wheels/README/plugin/SDK, Ruff e mypy
passaram. Gate nativo publisher v2 no clone passou e a janela foi fechada com
workflow reposto; módulos do data plane idênticos no wheel final. Não repetir
P2/PDF83p/GPU/backups pela troca de versão. Nove testes dirigidos do operador/
review read-only passaram após eliminar o path de review antigo hardcoded.

Scan da imagem exata com base Trivy09-11 descarregada19:13UTC:
11CVEsHIGH distintos/47ocorrências,0CRITICAL/0PythonHIGH. Auditoria do lock:
96dependências/0vulneráveis. Não é scan limpo ou dispensa de risco de produção.
Mitigações rootless/UID10001/caps removidas/NNP/read-only e ausência dos percursos
privilegiados estão na revisão SECURITY_REVIEW_0_8 do projeto. Não substituir
bibliotecas Fedora ou ocultar findings.

Produção/UI/Atlas live e política Paperless não são aplicados por este commit.
O diff A+B+C Paperless aguarda decisão concreta do owner no projeto competente.
