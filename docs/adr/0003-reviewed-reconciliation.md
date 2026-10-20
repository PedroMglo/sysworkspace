# ADR 0003 — Conciliar fontes revistas e preservar instalações manuais

Estado: aceite, versionado e testado; sem aplicação das fontes conciliadas à máquina.
20-10-2026.

## Contexto e decisão

A migração para domínios partiu de main. A branch local `revisao/desktop-recursos`
contém intervenções já revistas que também precisam de estar representadas na
plataforma. Reaplicar main apagaria algumas dessas preferências; copiar a árvore
antiga inteira perderia as correções novas de main e reintroduziria fontes duplicadas.

Conciliamos as fontes por destino e contrato, usando o ancestral comum
`2396f938`, a branch local `d5e1da6` e a plataforma `90d979c`. Os históricos originais
ficam preservados; esta operação não faz merge nem aplica configurações. Os
manifestos continuam autoritativos e as fontes conciliadas vivem nos domínios.
O registo verificável está em `tests/fixtures/source-reconciliation.json`.

São 16 contratos/conteúdos HOME alterados, 15 novos alvos HOME (13 fontes, porque
Copilot e Gemini partilham instruções globais) e dois ficheiros de sistema NVIDIA
num grupo opt-in. As quatro fontes alteradas dos dois lados foram conciliadas:
Card, OverviewWindow, shell e desktop-doctor. Conservam-se também os fixes de main
para seleção de workspace, ciclo de monitores e WezTerm. O desktop-doctor resolve
o checkout registado e carrega os módulos do gestor mesmo instalado fora dele;
um registo inválido fica desconhecido, sem reportar falsamente uma origem saudável.

## Propriedade e fonte única

As preferências selecionadas, wrappers, instruções globais e integração do host
pertencem a sysworkspace. Aplicações mantêm os seus campos dinâmicos/privados:
o subconjunto JSON de DMS conserva campos não declarados. Código, ambientes,
builds e dados dos projetos Coucou e ai-local continuam nesses projetos.
`docs/AUTOMATION-SERVICES.md` guarda apenas a referência e a fronteira do host.

As receitas selecionadas vivem em `domains/*/recipes/`; as aplicações apontam para
elas pelo campo `provenance`. O catálogo deriva nós MANUAL e relações para essas
fontes. Não são uma segunda configuração nem um mecanismo automático de build.
O backport HFP tem origem, licença, hashes dos patches e instalador com validação
de versão/hash e destino relativo; não substitui bibliotecas vendor silenciosamente.

`manual_packages` em packages.json define quais os pré-requisitos cuja instalação
pertence a uma receita manual. O primeiro caso é Coucou: o fork revisto não tem
um asset público equivalente ao oficial 0.5.0. O plano não instala/descarrega esse
pacote e acrescenta uma exclusão DNF. Apply verifica a presença antes de qualquer
download/escrita; com `--locked`, exige a versão capturada. Se falhar, termina sem
instalar. A receita guarda o fallback oficial só para recuperação manual.

Alternativas rejeitadas: instalar o oficial e exigir depois uma correção manual
permitiria substituir uma aplicação funcional; copiar o projeto/build para este
repositório violaria a propriedade; declarar o fork automaticamente reproduzível
sem artefacto/ensaio daria uma garantia falsa. Drift verifica presença e explica
que isso não comprova a proveniência do build. Não verifica byte a byte o RPM instalado.

## Validação e migração

A fixture original de migração permanece intacta. A fixture adicional regista
contratos/hash antes/depois e exceções intencionais, sem depender de Git completo
em CI. Os testes cobrem as preferências preservadas, novos atalhos, imports do
doctor fora do checkout, grupo NVIDIA opt-in e instalação HFP em diretório temporário.

O [ensaio Fedora](../../automation/testing/README.md) exporta apenas o índice Git
revisto para um contentor rootless, sem mounts/credenciais/rede no runtime. Valida
restauro portable, idempotência, launcher, rollback e construção de payloads de
sistema, sem aplicação privilegiada. Boot, hardware e autenticação efetivos ficam
fora deste ensaio e continuam no [contrato integral](../DELIVERY.md).

Preparar/rever um plano seletivo é obrigatório antes de aplicar estas fontes à
sessão. Os ficheiros ativos e os journals, locks e backups legados não mudaram.
Reverter esta conciliação no Git exige reverter fontes, contratos, receitas e
consumidores em conjunto; recuperação de uma aplicação futura continua pelo gestor
responsável e pelo backup dessa transação. Não usar apply global como teste de migração.
