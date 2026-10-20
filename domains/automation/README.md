# Automação e contexto dos agentes

Este domínio contém apenas instruções e preferências revistas dos agentes globais
(Codex/Claude e a skill/perfil da estação). O manifesto HOME seleciona ficheiros,
não exporta diretórios de sessões, providers, MCP, tokens ou memória privada.
Os projetos continuam a gerir os seus ambientes e workloads.

Consultar `paths --domain automation`, `inspect codex-context` e `coverage`.
As regras de estação têm uma fonte no Git e deployment normal para os destinos
selecionados. Alterar essas origens, rever plan HOME e aplicar só o âmbito revisto;
novas sessões carregam instruções, sessões abertas podem precisar de as reler.

O piloto [Ansible](../../automation/ansible/README.md) é automação do repositório,
sem outro estado desejado: consulta doctor, não gere destinos em concorrência.
Timers observados não são adotados. Validação nos testes/gates e recuperação pelo
backup HOME; credenciais e hooks privados continuam sob gestão local separada.
